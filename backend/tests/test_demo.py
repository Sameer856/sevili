"""Demo requests need no credentials."""
import os
os.environ["DISABLE_MODELS"] = "1"
from fastapi.testclient import TestClient
from app import main
from app.care import CareEngine
from app.store import Store


def test_demo_without_credentials(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "demo.db"))
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "engine", CareEngine(store))
    monkeypatch.setattr(main.accounts, "store", store)
    with TestClient(main.app) as client:
        for role in ("caregiver", "elderly", "family"):
            client.headers.update({"X-Sevili-Role": role, "X-Sevili-Request": "1"})
            assert client.get("/api/state").status_code == 200
            with client.websocket_connect("/api/ws?role=" + role):
                pass
        client.headers["X-Sevili-Role"] = "elderly"
        assert client.post("/api/report", json={
            "text": "I need help", "session_id": "demo-test", "role": "elderly"
        }).status_code == 200
        client.headers["X-Sevili-Role"] = "caregiver"
        alert = client.get("/api/state").json()["alerts"][0]
        assert client.post(f"/api/alerts/{alert['id']}/acknowledge").status_code == 200
        assert client.post("/api/auth/login", json={}).status_code == 404
        assert not client.cookies
