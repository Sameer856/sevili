from datetime import datetime, timedelta, timezone

from test_api import client  # Shared isolated database and API fixture.
from app import main


def test_delivery_escalation_and_secondary_ack(client):
    result = client.post(
        "/api/report",
        json={"text": "I need help", "session_id": "elder", "practice": True},
    ).json()
    alert = main.store.alerts()[0]
    assert alert["event_id"] == result["event"]["id"]
    assert (
        client.post(
            "/api/receipts", json={"role": "caregiver", "alert_ids": [alert["id"]]}
        ).json()["recorded"]
        == 1
    )
    assert (
        client.post(
            "/api/receipts", json={"role": "caregiver", "alert_ids": [alert["id"]]}
        ).json()["recorded"]
        == 0
    )
    assert (
        client.post(
            "/api/receipts", json={"role": "family", "alert_ids": [alert["id"]]}
        ).json()["recorded"]
        == 0
    )
    assert (
        client.post(
            f"/api/alerts/{alert['id']}/acknowledge", json={"role": "family"}
        ).status_code
        == 409
    )
    old = (datetime.now(timezone.utc) - timedelta(minutes=3)).isoformat()
    with main.store.connect() as db:
        db.execute("UPDATE alerts SET created_at=? WHERE id=?", (old, alert["id"]))
    main.store.escalate()
    assert (
        client.post(
            "/api/receipts", json={"role": "family", "alert_ids": [alert["id"]]}
        ).json()["recorded"]
        == 1
    )
    assert (
        client.post(
            f"/api/alerts/{alert['id']}/acknowledge", json={"role": "family"}
        ).status_code
        == 200
    )
    assert set(main.store.alerts()[0]["deliveries"]) == {"caregiver", "family"}
    action = next(e for e in main.store.events() if e["category"] == "care_response")
    assert action["source"] == "family" and action["simulated"]
    assert action["metadata"]["alert_id"] == alert["id"]


def test_family_checkin_and_response(client):
    checkin = client.post(
        "/api/checkins", json={"role": "family", "practice": True}
    ).json()
    reply = client.post(
        "/api/checkins/respond",
        json={"checkin_id": checkin["id"], "text": "I am feeling okay"},
    ).json()
    assert (
        reply["category"] == "wellbeing"
        and reply["metadata"]["checkin_id"] == checkin["id"]
    )
    assert reply["simulated"] and not main.store.alerts()
    assert (
        client.post(
            "/api/checkins/respond", json={"checkin_id": checkin["id"], "text": "again"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/checkins/respond", json={"checkin_id": "missing", "text": "hello"}
        ).status_code
        == 404
    )


def test_distress_during_checkin(client):
    checkin = client.post(
        "/api/checkins", json={"role": "caregiver", "practice": True}
    ).json()
    client.post(
        "/api/checkins/respond",
        json={"checkin_id": checkin["id"], "text": "I need help"},
    )
    assert main.store.alerts()[0]["simulated"]
    assert "check-in" in main.store.alerts()[0]["title"]


def test_notes_and_allowed_roles(client):
    note = client.post(
        "/api/notes",
        json={"role": "caregiver", "text": "Checked in after lunch", "practice": True},
    ).json()
    assert note["source"] == "caregiver" and note["category"] == "care_note"
    assert (
        client.post(
            "/api/notes", json={"role": "elderly", "text": "invalid"}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/notes", json={"role": "family", "text": "   "}).status_code
        == 422
    )


def test_offline_retry_idempotency(client):
    payload = {
        "text": "I took medicine",
        "session_id": "offline",
        "request_id": "offline-record-001",
        "practice": True,
    }
    first = client.post("/api/report", json=payload).json()
    assert first["action"] == "confirm"
    assert client.post("/api/report", json=payload).json() == first
    saved = {
        "text": "yes",
        "session_id": "offline",
        "request_id": "offline-confirm-001",
        "practice": True,
    }
    response = client.post("/api/report", json=saved).json()
    assert response["action"] == "saved"
    assert client.post("/api/report", json=saved).json() == response
    assert len(main.store.events()) == 1
    assert (
        client.post("/api/report", json={**payload, "text": "different"}).status_code
        == 409
    )


def test_pending_report_can_be_restored(client):
    response = client.post(
        "/api/report",
        json={"text": "I did not take my medicine", "session_id": "persistent"},
    ).json()
    assert "I did not take my medicine" in response["reply"]
    assert (
        client.get("/api/sessions/persistent/pending").json()["pending"]["text"]
        == "I did not take my medicine"
    )


def test_grounded_queries_exclude_simulations(client):
    for _ in range(3):
        main.engine.acoustic("cough", 0.9, "practice-query", simulated=True)
    main.engine.acoustic("cough", 0.9, "real-query")
    result = client.post(
        "/api/query", json={"text": "How many cough observations today?"}
    ).json()
    assert "1 audio windows" in result["answer"] and len(result["event_ids"]) == 1


def test_voice_question_does_not_raise_help_alert(client, monkeypatch):
    monkeypatch.setattr(main.models, "status", {"acoustic": "ready", "speech": "ready"})
    monkeypatch.setattr(
        main.models,
        "transcribe",
        lambda data, language: {
            "text": "How many help requests today?",
            "detected_language": "en",
        },
    )
    result = client.post(
        "/api/audio/transcribe",
        data={"consent": "true", "purpose": "query"},
        files={"file": ("question.wav", b"fixture")},
    ).json()
    assert "care_response" not in result and not main.store.alerts()


def test_role_presence(client):
    for role in ("elderly", "caregiver", "family"):
        client.post("/api/presence", json={"role": role, "session_id": role})
    assert all(client.get("/api/state").json()["presence"].values())
    client.post(
        "/api/presence",
        json={"role": "elderly", "session_id": "elderly", "active": False},
    )
    assert not client.get("/api/state").json()["presence"]["elderly"]
