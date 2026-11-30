"""Run against an isolated PostgreSQL database with SEVILI_TEST_DATABASE_URL."""
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.auth import Accounts
from app.care import CareEngine
from app.store import Store

pytestmark = pytest.mark.skipif(not os.getenv("SEVILI_TEST_DATABASE_URL"), reason="PostgreSQL integration database not configured")


@pytest.fixture
def hosted(tmp_path, monkeypatch):
    import psycopg
    from psycopg import sql
    url = os.environ["SEVILI_TEST_DATABASE_URL"]
    schema = "test_" + uuid4().hex
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATABASE_SCHEMA", schema)
    monkeypatch.setenv("SEVILI_SETUP_CODE", "disposable-hosted-setup-code")
    store = Store(tmp_path / "unused.db")
    yield store
    with psycopg.connect(url) as connection:
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_confirm_and_restart(hosted):
    engine = CareEngine(hosted)
    assert engine.respond("I took my medicine", "phone")["action"] == "confirm"
    reopened = Store(hosted.path)
    assert CareEngine(reopened).respond("yes", "phone")["action"] == "saved"
    assert reopened.events()[0]["confirmed"]
    assert reopened.events()[0]["category"] == "medication"


def test_alert_receipt_escalation_and_acknowledgement(hosted):
    CareEngine(hosted).respond("help", "phone")
    alert = hosted.alerts()[0]
    assert hosted.delivered("caregiver", [alert["id"]]) == 1
    assert hosted.delivered("caregiver", [alert["id"]]) == 0
    old = (datetime.now(timezone.utc) - timedelta(minutes=3)).isoformat()
    with hosted.connect() as db:
        db.execute("UPDATE alerts SET created_at=?", (old,))
    assert hosted.escalate() == [alert["id"]]
    assert hosted.delivered("family", [alert["id"]]) == 1
    assert hosted.acknowledge(alert["id"])
    assert not hosted.acknowledge(alert["id"])
    assert set(hosted.alerts()[0]["deliveries"]) == {"family", "caregiver"}


def test_demo_cleanup_and_retention(hosted):
    engine = CareEngine(hosted)
    response = engine.respond("help", "demo-phone", simulated=True, source="demo")
    hosted.save_request("demo-request", "hash", response)
    hosted.pending("demo-pending", {"simulated": True})
    engine.respond("I drank water", "real")
    engine.respond("yes", "real")
    hosted.clear_demo()
    assert hosted.cached_request("demo-request", "hash") is None
    assert not hosted.pending("demo-pending")
    assert len(hosted.events()) == 1
    assert not hosted.events()[0]["simulated"]
    ancient = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
    with hosted.connect() as db:
        db.execute("UPDATE events SET created_at=?", (ancient,))
    hosted.prune()
    assert not hosted.events()


def test_auth_survives_restart_and_checks_expiration(hosted):
    accounts = Accounts(hosted)
    accounts.create("owner", "disposable-strong-password", "caregiver", accounts.setup_path.read_text(), setup=True)
    token, user = accounts.login("owner", "disposable-strong-password", "caregiver")
    reopened = Accounts(Store(hosted.path))
    assert reopened.resolve(token)["id"] == user["id"]
    accounts.throttle("test-key")
    accounts.throttle("test-key")
    with hosted.connect() as db:
        assert db.execute("SELECT count FROM auth_attempts").fetchone()[0] == 2
        db.execute("UPDATE login_sessions SET expires=0")
    assert reopened.resolve(token) is None
    accounts.own("phone", user["id"])
    with pytest.raises(Exception) as error:
        reopened.own("phone", "another-account")
    assert error.value.status_code == 403


def test_presence_shared_across_instances(hosted):
    hosted.heartbeat("presence", "phone", "elderly", True)
    reopened = Store(hosted.path)
    assert reopened.active_heartbeats("presence", 25)[0]["role"] == "elderly"
    reopened.heartbeat("presence", "phone", "elderly", False)
    assert not hosted.active_heartbeats("presence", 25)
    hosted.heartbeat("monitoring", "phone", "elderly", True)
    with hosted.connect() as db:
        db.execute("UPDATE heartbeats SET seen_at='2000-01-01T00:00:00+00:00'")
    assert not reopened.active_heartbeats("monitoring", 15)


@pytest.mark.parametrize("scenario", [
    "test_setup_requires_local_code_and_cannot_repeat",
    "test_login_logout_and_role_cookie_isolation",
    "test_invitation_is_bound_single_use_and_expiring",
])
def test_hosted_http_authentication(hosted, tmp_path, monkeypatch, scenario):
    import test_auth
    fixture = test_auth.secure.__wrapped__(tmp_path, monkeypatch)
    secure = next(fixture)
    try:
        getattr(test_auth, scenario)(secure)
    finally:
        try:
            next(fixture)
        except StopIteration:
            pass
