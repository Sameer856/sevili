import os
import tempfile

os.environ["DISABLE_MODELS"] = "1"
os.environ["DATABASE_PATH"] = tempfile.mktemp(suffix=".db")

import pytest
from fastapi.testclient import TestClient
from app import main
from app.audio import AudioError
from app.care import CareEngine
from app.store import Store


@pytest.fixture
def client(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "engine", CareEngine(store))

    async def allow_test_request(request):
        return None

    monkeypatch.setattr(main.accounts, "authorize", allow_test_request)
    monkeypatch.setattr(
        main.accounts,
        "resolve",
        lambda token: {"id": "test", "role": "caregiver", "admin": 1},
    )
    main.monitoring_sessions.clear()
    with TestClient(main.app) as client:
        yield client


def report(client, text, session="test"):
    return client.post("/api/report", json={"text": text, "session_id": session})


def test_keyless_startup_and_validation(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/state").json()["events"] == []
    assert report(client, "   ").status_code == 422
    assert report(client, "a" * 2001).status_code == 422
    assert (
        client.post(
            "/api/report", json={"text": "hello", "session_id": "a", "language": "xx"}
        ).status_code
        == 422
    )


def test_complete_help_workflow_and_websocket(client):
    with client.websocket_connect("/api/ws") as ws:
        assert report(client, "I need help").status_code == 200
        assert ws.receive_json()["type"] == "refresh"
        state = client.get("/api/state").json()
        alert = state["alerts"][0]
        assert alert["status"] == "pending"
        assert client.post(f"/api/alerts/{alert['id']}/acknowledge").status_code == 200
        assert ws.receive_json()["type"] == "refresh"
    assert client.get("/api/state").json()["alerts"][0]["status"] == "acknowledged"
    assert client.post("/api/alerts/missing/acknowledge").status_code == 404


def test_demo_and_real_counts_are_separate(client):
    response = client.post(
        "/api/demo", json={"scenario": "medication", "session_id": "a"}
    ).json()
    assert response["action"] == "confirm"
    report(client, "yes", response["session_id"])
    state = client.get("/api/state").json()
    assert state["events"][0]["simulated"]
    assert state["summary"]["care_updates_today"] == 0
    result = client.post(
        "/api/demo", json={"scenario": "cough", "session_id": "a"}
    ).json()
    assert result["action"] == "followup"
    report(client, "It started yesterday", result["session_id"])
    assert all(e["simulated"] for e in client.get("/api/state").json()["events"])
    client.delete("/api/demo")
    assert not client.get("/api/state").json()["events"]


def test_audio_consent_and_unavailable_models(client):
    for endpoint in ("classify", "transcribe"):
        assert (
            client.post(
                f"/api/audio/{endpoint}",
                data={"session_id": "a"},
                files={"file": ("test.wav", b"abc")},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/audio/{endpoint}",
                data={"session_id": "a", "consent": "true"},
                files={"file": ("test.wav", b"abc")},
            ).status_code
            == 503
        )


def test_audio_pipeline_contract(client, monkeypatch):
    monkeypatch.setattr(main.models, "status", {"acoustic": "ready", "speech": "ready"})
    monkeypatch.setattr(
        main.models,
        "classify",
        lambda data: {"label": "cough", "score": 0.9, "top_classes": []},
    )
    monkeypatch.setattr(
        main.models,
        "transcribe",
        lambda data, language: {"text": "I took medicine", "detected_language": "en"},
    )
    data = {"session_id": "a", "consent": "true", "language": "en"}
    for _ in range(3):
        result = client.post(
            "/api/audio/classify", data=data, files={"file": ("test.wav", b"fixture")}
        )
    assert result.json()["action"] == "followup"
    assert result.json()["reply"]
    transcription = client.post(
        "/api/audio/transcribe", data=data, files={"file": ("test.wav", b"fixture")}
    )
    assert transcription.json()["text"] == "I took medicine"
    # Transcription alone does not save a care report.
    assert not any(e["category"] == "medication" for e in main.store.events())


def test_audio_size_and_decode_failures(client, monkeypatch):
    monkeypatch.setattr(main.models, "status", {"acoustic": "ready", "speech": "ready"})
    monkeypatch.setattr(main, "MAX_AUDIO_BYTES", 10)
    assert (
        client.post(
            "/api/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("large.wav", b"x" * 11)},
        ).status_code
        == 413
    )

    def invalid(*args):
        raise AudioError("Invalid audio")

    monkeypatch.setattr(main.models, "transcribe", invalid)
    assert (
        client.post(
            "/api/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("bad.wav", b"bad")},
        ).status_code
        == 422
    )


def test_settings_monitoring_export(client):
    settings = client.get("/api/state").json()["settings"]
    settings["patient_name"] = "Paati"
    assert client.put("/api/settings", json=settings).status_code == 200
    settings["cough_threshold"] = 0
    assert client.put("/api/settings", json=settings).status_code == 422
    assert (
        client.post(
            "/api/monitoring", json={"session_id": "a", "active": True}
        ).status_code
        == 200
    )
    assert client.get("/api/state").json()["monitoring"]["active"]
    client.post("/api/monitoring", json={"session_id": "a", "active": False})
    assert not client.get("/api/state").json()["monitoring"]["active"]
    assert "exported_at" in client.get("/api/export").json()


def test_recognized_voice_assistance_is_immediate(client, monkeypatch):
    monkeypatch.setattr(main.models, "status", {"acoustic": "ready", "speech": "ready"})
    monkeypatch.setattr(
        main.models,
        "transcribe",
        lambda data, language: {
            "text": "I feel dizzy, help",
            "detected_language": "en",
        },
    )
    result = client.post(
        "/api/audio/transcribe",
        data={"consent": "true", "session_id": "a"},
        files={"file": ("voice.wav", b"fixture")},
    )
    assert result.json()["care_response"]["action"] == "alert"
    assert len(main.store.alerts()) == 1
    assert main.store.events()[0]["category"] == "assistance"
