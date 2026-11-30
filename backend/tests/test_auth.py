"""Authentication integration tests run with the real authorization middleware."""

import os
os.environ["DISABLE_MODELS"] = "1"
import secrets
import pytest
from fastapi.testclient import TestClient
from app import main
from app.auth import Accounts, register_auth, digest
from app.care import CareEngine
from app.store import Store

PASSWORD = "test-only-strong-password"


@pytest.fixture
def secure(tmp_path, monkeypatch):
    monkeypatch.setattr(main.accounts, "demo_mode", False)
    store = Store(str(tmp_path / "secure.db"))
    accounts = Accounts(store)
    # register_auth closes over the original object, so switch its store safely for this test.
    monkeypatch.setattr(main.accounts, "store", store)
    monkeypatch.setattr(main.accounts, "setup_path", accounts.setup_path)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "engine", CareEngine(store))
    with TestClient(main.app) as client:
        client.headers.update({"X-Sevili-Request": "1", "X-Sevili-Role": "caregiver"})
        yield client, accounts


def create_owner(client, accounts):
    body = {
        "username": "owner",
        "password": PASSWORD,
        "role": "caregiver",
        "code": accounts.setup_path.read_text(),
    }
    assert client.post("/api/auth/setup", json=body).status_code == 200
    assert client.post("/api/auth/login", json=body).status_code == 200
    return body


def join(client, role, name):
    client.headers["X-Sevili-Role"] = "caregiver"
    invitation = client.post("/api/auth/invites", json={"role": role}).json()["code"]
    client.headers["X-Sevili-Role"] = role
    body = {"username": name, "password": PASSWORD, "role": role, "code": invitation}
    assert client.post("/api/auth/join", json=body).status_code == 200
    assert client.post("/api/auth/login", json=body).status_code == 200
    return body


def test_setup_requires_local_code_and_cannot_repeat(secure):
    client, accounts = secure
    assert client.get("/api/state").status_code == 401
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/auth/status").json() == {"configured": False, "user": None}
    assert (
        client.post(
            "/api/auth/setup",
            json={"username": "owner", "password": PASSWORD, "code": "wrong"},
        ).status_code
        == 403
    )
    body = create_owner(client, accounts)
    assert client.post("/api/auth/setup", json=body).status_code == 409
    assert not accounts.setup_path.exists()
    assert client.get("/api/state").headers["cache-control"] == "no-store"
    with accounts.store.connect() as db:
        assert PASSWORD not in db.execute("SELECT password FROM accounts").fetchone()[0]
        assert (
            client.cookies.get("sevili_caregiver")
            != db.execute("SELECT token FROM login_sessions").fetchone()[0]
        )


def test_login_logout_and_role_cookie_isolation(secure):
    client, accounts = secure
    create_owner(client, accounts)
    assert (
        "HttpOnly"
        in client.post(
            "/api/auth/login",
            json={"username": "owner", "password": PASSWORD, "role": "caregiver"},
        ).headers["set-cookie"]
    )
    client.headers["X-Sevili-Role"] = "elderly"
    assert client.get("/api/state").status_code == 401
    client.headers["X-Sevili-Role"] = "caregiver"
    assert (
        client.post(
            "/api/auth/login", json={"username": "owner", "password": "incorrect"}
        ).status_code
        == 401
    )
    assert client.post("/api/auth/logout", json={}).status_code == 200
    assert client.get("/api/state").status_code == 401


def test_invitation_is_bound_single_use_and_expiring(secure):
    client, accounts = secure
    create_owner(client, accounts)
    body = join(client, "elderly", "companion")
    assert client.post("/api/auth/join", json=body).status_code == 403
    assert client.post("/api/auth/invites", json={"role": "family"}).status_code == 403
    assert client.put("/api/settings", json={}).status_code == 403
    assert client.get("/api/export").status_code == 403
    client.headers["X-Sevili-Role"] = "caregiver"
    code = client.post("/api/auth/invites", json={"role": "family"}).json()["code"]
    assert (
        client.post(
            "/api/auth/join", json={**body, "username": "different", "code": code}
        ).status_code
        == 403
    )
    with accounts.store.connect() as db:
        db.execute("UPDATE invites SET expires=0")
    assert (
        client.post(
            "/api/auth/join",
            json={**body, "role": "family", "username": "different", "code": code},
        ).status_code
        == 403
    )


def test_role_spoofing_and_conversation_ownership(secure):
    client, accounts = secure
    create_owner(client, accounts)
    join(client, "elderly", "elder1")
    assert (
        client.post(
            "/api/report", json={"text": "I took medicine", "session_id": "shared"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/notes", json={"role": "caregiver", "text": "spoof"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/presence", json={"role": "caregiver", "session_id": "other"}
        ).status_code
        == 403
    )
    join(client, "elderly", "elder2")
    assert client.get("/api/sessions/shared/pending").status_code == 403
    assert (
        client.post(
            "/api/report", json={"text": "yes", "session_id": "shared"}
        ).status_code
        == 403
    )
    join(client, "family", "family1")
    assert (
        client.post("/api/report", json={"text": "help", "session_id": "f"}).status_code
        == 403
    )
    assert (
        client.post(
            "/api/receipts", json={"role": "caregiver", "alert_ids": []}
        ).status_code
        == 403
    )


def test_csrf_password_change_revocation_and_rate_limit(secure):
    client, accounts = secure
    create_owner(client, accounts)
    assert (
        client.post(
            "/api/checkins", json={}, headers={"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    client.headers.pop("X-Sevili-Request")
    assert client.post("/api/checkins", json={}).status_code == 403
    client.headers["X-Sevili-Request"] = "1"
    member = join(client, "family", "relative")
    user = client.get("/api/auth/status").json()["user"]
    token = client.cookies.get("sevili_family")
    client.headers["X-Sevili-Role"] = "caregiver"
    assert client.delete("/api/auth/accounts/" + user["id"]).status_code == 200
    assert accounts.resolve(token) is None
    assert (
        client.post(
            "/api/auth/password",
            json={
                "current_password": PASSWORD,
                "new_password": "new-test-password-strong",
            },
        ).status_code
        == 200
    )
    assert client.get("/api/state").status_code == 401
    for _ in range(8):
        assert (
            client.post(
                "/api/auth/login", json={"username": "absent", "password": "wrong"}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/auth/login", json={"username": "absent", "password": "wrong"}
        ).status_code
        == 429
    )


def test_websocket_requires_authenticated_cookie_and_origin(secure):
    from starlette.websockets import WebSocketDisconnect

    client, accounts = secure
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws?role=caregiver"):
            pass
    create_owner(client, accounts)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/api/ws?role=caregiver", headers={"origin": "https://evil.example"}
        ):
            pass
    with client.websocket_connect("/api/ws?role=caregiver") as ws:
        assert (
            client.post(
                "/api/checkins", json={"role": "caregiver", "practice": True}
            ).status_code
            == 200
        )
        assert ws.receive_json()["type"] == "refresh"


def test_long_session_cannot_alias_another_accounts_pending(secure):
    client, accounts = secure
    create_owner(client, accounts)
    join(client, "elderly", "first")
    session = "a" * 100
    assert client.post("/api/report", json={"text":"I took medicine","session_id":session}).status_code == 200
    join(client, "elderly", "second")
    assert client.get("/api/sessions/"+session+"suffix/pending").status_code == 422
    assert client.get("/api/sessions/"+session+"/pending").status_code == 403
    assert client.post("/api/report",json={"text":"yes","session_id":"b","request_id":"x"*101}).status_code == 422
