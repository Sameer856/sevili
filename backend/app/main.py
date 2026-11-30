import asyncio
import contextlib
import logging
import os
import hashlib
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import (
    FastAPI,
    Request,
    File,
    Form,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, Field

from .audio import AudioError, Models
from .care import CareEngine, MESSAGES, intent
from .store import Store
from .auth import Accounts, register_auth

logging.basicConfig(level=logging.INFO)
store = Store(os.getenv("DATABASE_PATH", "data/sevili.db"))
engine = CareEngine(store)
models = Models()
clients = set()
monitoring_sessions = {}
presence_sessions = {}
inference_gate = asyncio.Semaphore(1)
MAX_AUDIO_BYTES = 12 * 1024 * 1024


async def broadcast():
    for client in list(clients):
        try:
            await asyncio.wait_for(client.send_json({"type": "refresh"}), timeout=2)
        except Exception:
            clients.discard(client)


async def maintenance():
    tick = 0
    while True:
        await asyncio.sleep(2)
        if store.escalate():
            await broadcast()
        tick += 1
        if tick % 1800 == 0:
            store.prune()


@asynccontextmanager
async def lifespan(app):
    store.prune()
    task = asyncio.create_task(asyncio.to_thread(models.load))
    maint = asyncio.create_task(maintenance())
    yield
    maint.cancel()
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await maint


app = FastAPI(title="Sevili", version="0.3.0", lifespan=lifespan)
accounts = Accounts(store)
register_auth(app, accounts)


class Report(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(min_length=1, max_length=100)
    language: Literal["en", "ta", "hi"] = "en"
    role: Literal["elderly", "caregiver", "family"] = "elderly"
    request_id: str | None = Field(default=None, min_length=8, max_length=100)
    practice: bool = False


class CareNote(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    role: Literal["caregiver", "family"] = "caregiver"
    practice: bool = False


class Acknowledgement(BaseModel):
    role: Literal["caregiver", "family"] = "caregiver"


class CheckIn(BaseModel):
    role: Literal["caregiver", "family"] = "family"
    practice: bool = False


class Receipt(BaseModel):
    role: Literal["caregiver", "family"]
    alert_ids: list[str] = Field(max_length=100)


class Presence(BaseModel):
    role: Literal["elderly", "caregiver", "family"]
    session_id: str = Field(min_length=1, max_length=100)
    active: bool = True


class CheckInResponse(BaseModel):
    checkin_id: str
    text: str = Field(min_length=1, max_length=2000)


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Settings(BaseModel):
    patient_name: str = Field(min_length=1, max_length=60)
    caregiver_name: str = Field(min_length=1, max_length=60)
    language: Literal["en", "ta", "hi"] = "en"
    cough_threshold: int = Field(ge=2, le=20)
    escalation_seconds: int = Field(ge=10, le=3600)
    secondary_contact: str = Field(min_length=1, max_length=80)
    retention_days: int = Field(ge=1, le=365)


class Demo(BaseModel):
    scenario: Literal["cough", "medication", "help"]
    session_id: str = Field(min_length=1, max_length=100)
    language: Literal["en", "ta", "hi"] = "en"


class Monitoring(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    active: bool


@app.post("/api/monitoring")
async def monitoring(body: Monitoring):
    if body.active:
        monitoring_sessions[body.session_id] = datetime.now(timezone.utc)
    else:
        monitoring_sessions.pop(body.session_id, None)
    await broadcast()
    return {"active": body.active}


def monitoring_status():
    expired = [
        key
        for key, timestamp in monitoring_sessions.items()
        if (datetime.now(timezone.utc) - timestamp).total_seconds() > 15
    ]
    for key in expired:
        monitoring_sessions.pop(key, None)
    return {"active": bool(monitoring_sessions), "sessions": len(monitoring_sessions)}


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "models": models.status,
        "model_errors": models.errors,
        "whisper_model": os.getenv("WHISPER_MODEL", "base"),
        "notifications": "in_app_only",
        "version": "0.3.0",
    }


def summary(events):
    today = datetime.now(timezone.utc).date()
    real = [e for e in events if not e["simulated"]]
    current = [
        e for e in real if datetime.fromisoformat(e["created_at"]).date() == today
    ]
    # Compare complete historical UTC days only. Do not invent a baseline for a new user.
    daily = {}
    for event in real:
        day = datetime.fromisoformat(event["created_at"]).date()
        if today - timedelta(days=7) <= day < today:
            daily.setdefault(day, 0)
            if event["category"] == "cough":
                daily[day] += 1
    return {
        "cough_windows_today": sum(e["category"] == "cough" for e in current),
        "care_updates_today": sum(
            e["category"] in ("medication", "meal", "hydration") for e in current
        ),
        "baseline": round(sum(daily.values()) / len(daily), 1)
        if len(daily) >= 3
        else None,
        "baseline_days": len(daily),
        "day_boundary": "UTC",
    }


@app.get("/api/state")
def state():
    events = store.events()
    return {
        "events": events,
        "alerts": store.alerts(),
        "settings": store.settings(),
        "summary": summary(store.events(limit=None)),
        "health": health(),
        "monitoring": monitoring_status(),
        "presence": {
            role: any(
                item["role"] == role
                and (datetime.now(timezone.utc) - item["time"]).total_seconds() < 25
                for item in presence_sessions.values()
            )
            for role in ("elderly", "caregiver", "family")
        },
    }


@app.post("/api/presence")
def presence(body: Presence):
    expired = [
        key
        for key, item in presence_sessions.items()
        if (datetime.now(timezone.utc) - item["time"]).total_seconds() > 25
    ]
    for key in expired:
        presence_sessions.pop(key, None)
    if body.active:
        presence_sessions[body.session_id] = {
            "role": body.role,
            "time": datetime.now(timezone.utc),
        }
    else:
        presence_sessions.pop(body.session_id, None)
    return {"recorded": True}


@app.post("/api/receipts")
async def receipts(body: Receipt):
    count = store.delivered(body.role, body.alert_ids)
    if count:
        await broadcast()
    return {"recorded": count}


@app.post("/api/report")
async def report(body: Report, request: Request):
    if hasattr(request.state, "user") and request.state.user["role"] != "elderly":
        pending = store.pending(body.session_id)
        if (
            not body.session_id.startswith("demo-")
            or not pending
            or not pending.get("simulated")
        ):
            raise HTTPException(
                403, "Caregiver reports can only confirm an active practice journey."
            )
    if not body.text.strip():
        raise HTTPException(422, "Please enter a care update.")
    digest = hashlib.sha256(
        json.dumps(body.model_dump(exclude={"request_id"}), sort_keys=True).encode()
    ).hexdigest()
    try:
        cached = store.cached_request(body.request_id, digest)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if cached is not None:
        return cached
    source = "self_reported" if body.role == "elderly" else body.role
    result = engine.respond(
        body.text.strip(),
        body.session_id,
        body.language,
        source=source,
        simulated=body.practice,
    )
    store.save_request(body.request_id, digest, result)
    await broadcast()
    return result


@app.delete("/api/sessions/{session_id}/pending")
def cancel_pending(session_id: str):
    store.pending(session_id[:100], None)
    return {"cancelled": True}


@app.get("/api/sessions/{session_id}/pending")
def pending_conversation(session_id: str):
    return {"pending": store.pending(session_id[:100])}


@app.post("/api/alerts/{alert_id}/acknowledge")
async def acknowledge(alert_id: str, body: Acknowledgement | None = None):
    actor = body.role if body else "caregiver"
    alert = next((item for item in store.alerts() if item["id"] == alert_id), None)
    if alert and actor == "family" and alert["status"] == "pending":
        raise HTTPException(
            409,
            "The caregiver is the primary responder. Family can acknowledge after escalation.",
        )
    if not alert or not store.acknowledge(alert_id):
        raise HTTPException(404, "Alert not found or already acknowledged.")
    label = store.settings()[
        "caregiver_name" if actor == "caregiver" else "secondary_contact"
    ]
    store.event(
        "care_response",
        actor,
        f"{label} acknowledged the alert",
        "Acknowledged in the app. This is not a confirmation that assistance has arrived.",
        confirmed=True,
        simulated=alert["simulated"],
        metadata={"alert_id": alert_id, "actor": label},
    )
    await broadcast()
    return {"acknowledged": True}


@app.post("/api/notes")
async def care_note(body: CareNote):
    if not body.text.strip():
        raise HTTPException(422, "Please write a care note.")
    event = store.event(
        "care_note",
        body.role,
        "Caregiver note" if body.role == "caregiver" else "Family update",
        body.text.strip(),
        confirmed=True,
        simulated=body.practice,
    )
    await broadcast()
    return event


@app.post("/api/checkins")
async def request_checkin(body: CheckIn):
    label = store.settings()[
        "caregiver_name" if body.role == "caregiver" else "secondary_contact"
    ]
    event = store.event(
        "checkin",
        body.role,
        "A check-in was requested",
        f"{label} would like to know how you are feeling.",
        confirmed=True,
        simulated=body.practice,
    )
    await broadcast()
    return event


@app.post("/api/checkins/respond")
async def respond_checkin(body: CheckInResponse):
    checkin = next(
        (
            event
            for event in store.events()
            if event["id"] == body.checkin_id and event["category"] == "checkin"
        ),
        None,
    )
    if not checkin:
        raise HTTPException(404, "Check-in not found.")
    if any(
        event["category"] == "wellbeing"
        and event["metadata"].get("checkin_id") == body.checkin_id
        for event in store.events()
    ):
        raise HTTPException(409, "This check-in already has a response.")
    event = store.event(
        "wellbeing",
        "self_reported",
        "Check-in response",
        body.text,
        confirmed=True,
        simulated=checkin["simulated"],
        metadata={"checkin_id": body.checkin_id},
    )
    if intent(body.text) == "help":
        store.alert(event, "Assistance requested during a check-in", body.text)
    await broadcast()
    return event


@app.post("/api/query")
def query(body: Query):
    text = body.text.lower()
    today = datetime.now(timezone.utc).date()
    events = [
        event
        for event in store.events(limit=None)
        if not event["simulated"]
        and datetime.fromisoformat(event["created_at"]).date() == today
    ]
    category = (
        "cough"
        if any(
            word in text
            for word in ("cough", "இருமல்", "खांसी", "खाँसी", "irumal", "khansi")
        )
        else "medication"
        if any(
            word in text
            for word in (
                "medicine",
                "medication",
                "tablet",
                "மாத்திரை",
                "மருந்து",
                "दवा",
                "mathirai",
            )
        )
        else "meal"
        if any(word in text for word in ("meal", "food", "lunch", "உணவு", "खाना"))
        else None
    )
    if category:
        matching = [event for event in events if event["category"] == category]
        noun = {
            "cough": "audio windows containing cough sounds",
            "medication": "confirmed medication reports (self-reported, not verified intake)",
            "meal": "confirmed meal reports",
        }[category]
        answer = f"Today (UTC), there are {len(matching)} {noun}."
        if matching:
            answer += " Latest: " + matching[0]["detail"]
        return {
            "answer": answer,
            "event_ids": [event["id"] for event in matching],
            "day_boundary": "UTC",
        }
    alerts = [
        alert
        for alert in store.alerts()
        if not alert["simulated"] and alert["status"] != "acknowledged"
    ]
    return {
        "answer": f"Today (UTC), {len(events)} real care events are recorded. There are {len(alerts)} open alerts. You can ask about today's cough observations, medicine reports or meals.",
        "event_ids": [event["id"] for event in events],
        "day_boundary": "UTC",
    }


@app.put("/api/settings")
async def settings(body: Settings):
    store.settings(body.model_dump())
    store.prune()
    await broadcast()
    return body


async def audio_bytes(file):
    data = await file.read(MAX_AUDIO_BYTES + 1)
    await file.close()
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio must be 12 MB or smaller.")
    if not data:
        raise HTTPException(422, "The audio recording is empty.")
    return data


def require_model(kind):
    if models.status[kind] != "ready":
        raise HTTPException(
            503,
            f"{kind.capitalize()} model is {models.status[kind]}. Check model status and try again.",
        )


@app.post("/api/audio/classify")
async def classify(
    request: Request,
    file: UploadFile = File(...),
    session_id: str = Form(..., max_length=100),
    language: Literal["en", "ta", "hi"] = Form("en"),
    consent: bool = Form(False),
    practice: bool = Form(False),
):
    if hasattr(request.state, "user"):
        accounts.own(session_id, request.state.user["id"])
    if not consent:
        raise HTTPException(403, "Microphone/audio processing consent is required.")
    require_model("acoustic")
    data = await audio_bytes(file)
    try:
        async with inference_gate:
            result = await asyncio.to_thread(models.classify, data)
    except AudioError as exc:
        raise HTTPException(422, str(exc)) from exc
    if result["label"]:
        result.update(
            engine.acoustic(
                result["label"], result["score"], session_id, simulated=practice
            )
        )
        if result["action"] == "followup":
            result["reply"] = MESSAGES[language]["cough"]
        await broadcast()
    return result


@app.post("/api/audio/transcribe")
async def transcribe(
    request: Request,
    file: UploadFile = File(...),
    language: Literal["en", "ta", "hi", "auto"] = Form("auto"),
    consent: bool = Form(False),
    session_id: str = Form("voice", min_length=1, max_length=100),
    purpose: Literal["report", "query"] = Form("report"),
    practice: bool = Form(False),
):
    if hasattr(request.state, "user"):
        accounts.own(session_id, request.state.user["id"])
    if not consent:
        raise HTTPException(403, "Microphone/audio processing consent is required.")
    require_model("speech")
    data = await audio_bytes(file)
    try:
        async with inference_gate:
            result = await asyncio.to_thread(models.transcribe, data, language)
    except AudioError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not result["text"]:
        raise HTTPException(
            422,
            "No clear speech detected. Please move closer to the microphone and try again.",
        )
    if (
        hasattr(request.state, "user")
        and request.state.user["role"] == "caregiver"
        and purpose != "query"
    ):
        raise HTTPException(403, "Caregiver voice input is for history questions only.")
    # A recognized assistance request must not wait behind transcript review or routine confirmation.
    if purpose == "report" and intent(result["text"]) == "help":
        reply_language = (
            language if language in MESSAGES else result.get("detected_language", "en")
        )
        if reply_language not in MESSAGES:
            reply_language = "en"
        result["care_response"] = engine.respond(
            result["text"], session_id, reply_language, simulated=practice
        )
        await broadcast()
    return result


@app.post("/api/demo")
async def demo(body: Demo):
    # Demo uses the same care engine but every generated record is marked simulated.
    if body.scenario == "cough":
        # Do not let demo prompts overwrite a pending real conversation.
        session = "demo-" + body.session_id
        result = {}
        for _ in range(store.settings()["cough_threshold"]):
            observed = engine.acoustic(
                "cough", 0.91, session, simulated=True, source="demo"
            )
            if observed["action"] == "followup" or not result:
                result = observed
        if result.get("action") == "followup":
            result["reply"] = MESSAGES[body.language]["cough"]
        else:
            result["reply"] = (
                "Simulated cough observations added. A check-in was already generated in the last five minutes."
            )
        result["session_id"] = session
    else:
        phrases = {
            "medication": {
                "en": "I took my morning medicine",
                "ta": "காலை மாத்திரை சாப்பிட்டாச்சு",
                "hi": "मैंने सुबह की दवा ली",
            },
            "help": {
                "en": "I feel dizzy, please help",
                "ta": "எனக்கு மயக்கமா இருக்கு, help பண்ணுங்க",
                "hi": "मुझे चक्कर आ रहा है, मदद करें",
            },
        }
        session = "demo-" + body.session_id
        result = engine.respond(
            phrases[body.scenario][body.language],
            session,
            body.language,
            simulated=True,
            source="demo",
        )
        result["session_id"] = session
    await broadcast()
    return result


@app.delete("/api/demo")
async def clear_demo():
    store.clear_demo()
    await broadcast()
    return {"cleared": True}


@app.get("/api/export")
def export():
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "events": store.events(limit=None),
        "alerts": store.alerts(),
    }


@app.websocket("/api/ws")
async def websocket(ws: WebSocket):
    role = ws.query_params.get("role", "caregiver")
    token = ws.cookies.get("sevili_" + role)
    user = accounts.resolve(token)
    origin = ws.headers.get("origin")
    expected = (
        ("https" if ws.url.scheme == "wss" else "http")
        + "://"
        + ws.headers.get("host", "")
    )
    allowed_origins = {
        "http://" + ws.headers.get("host", ""),
        "https://" + ws.headers.get("host", ""),
    }
    if not user or user["role"] != role or (origin and origin not in allowed_origins):
        await ws.close(code=4401)
        return
    await ws.accept()
    clients.add(ws)
    try:
        while True:
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=30)
            except asyncio.TimeoutError:
                pass
            if not accounts.resolve(token):
                await ws.close(code=4401)
                break
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
