from datetime import datetime, timedelta, timezone

import pytest

from app.care import CareEngine, intent
from app.store import Store


@pytest.fixture
def care(tmp_path):
    store = Store(str(tmp_path / "care.db"))
    return CareEngine(store), store


@pytest.mark.parametrize(
    "text,category",
    [
        ("I took my medicine", "medication"),
        ("காலை மாத்திரை சாப்பிட்டாச்சு", "medication"),
        ("kaalai mathirai saapten", "medication"),
        ("मैंने दवा ली", "medication"),
        ("dawai li", "medication"),
        ("I had lunch", "meal"),
        ("தண்ணீர் குடித்தேன்", "hydration"),
        ("paani piya", "hydration"),
        ("I feel dizzy, help", "help"),
        ("எனக்கு மயக்கமா இருக்கு", "help"),
        ("मुझे मदद चाहिए", "help"),
        ("I spilled something", None),
        ("Hello there", None),
    ],
)
def test_multilingual_intents(text, category):
    assert intent(text) == category


@pytest.mark.parametrize("language,yes", [("en", "yes"), ("ta", "ஆமாம்"), ("hi", "हाँ")])
def test_confirm_before_saving(care, language, yes):
    engine, store = care
    response = engine.respond("I took my medicine", "a", language)
    assert response["action"] == "confirm"
    assert store.events() == []
    assert engine.respond(yes, "a", language)["action"] == "saved"
    event = store.events()[0]
    assert event["confirmed"]
    assert event["source"] == "self_reported"
    # Repeated confirmation cannot create a duplicate record.
    engine.respond(yes, "a", language)
    assert len(store.events()) == 1


def test_correct_cancel_and_session_isolation(care):
    engine, store = care
    engine.respond("I took my medicine", "a")
    engine.respond("yes", "b")
    assert not store.events()
    engine.respond("I did not take my medicine", "a")
    engine.respond("yes", "a")
    assert store.events()[0]["detail"] == "I did not take my medicine"
    engine.respond("I ate lunch", "a")
    engine.respond("no", "a")
    assert len(store.events()) == 1


def test_help_interrupts_confirmation(care):
    engine, store = care
    engine.respond("I ate lunch", "a")
    result = engine.respond("help me", "a")
    assert result["action"] == "alert"
    assert len(store.alerts()) == 1
    assert store.pending("a") is None
    assert len(store.events()) == 1
    assert store.events()[0]["category"] == "assistance"


def test_cough_followup_and_cooldown(care):
    engine, store = care
    for _ in range(2):
        assert engine.acoustic("cough", 0.8, "a")["action"] == "observed"
    assert engine.acoustic("cough", 0.8, "a")["action"] == "followup"
    assert engine.acoustic("cough", 0.8, "a")["action"] == "observed"
    assert engine.respond("yes", "a")["action"] == "followup"
    result = engine.respond("It started yesterday", "a")
    assert result["event"]["metadata"]["related_event_id"]
    assert len(store.alerts()) == 2
    assert store.pending("a") is None


def test_simulations_do_not_trigger_real_threshold(care):
    engine, store = care
    for _ in range(3):
        engine.acoustic("cough", 0.9, "demo-a", simulated=True)
    assert engine.acoustic("cough", 0.9, "a")["action"] == "observed"
    engine.respond("I ate lunch", "demo-b", simulated=True, source="demo")
    engine.respond("yes", "demo-b")
    assert all(e["simulated"] for e in store.events() if e["category"] == "meal")
    store.clear_demo()
    assert len(store.events()) == 1
    assert not store.alerts()
    assert store.pending("demo-a") is None


def test_escalation_acknowledgement_and_retention(care):
    engine, store = care
    engine.respond("help", "a")
    alert = store.alerts()[0]
    old = (datetime.now(timezone.utc) - timedelta(seconds=180)).isoformat()
    with store.connect() as db:
        db.execute("UPDATE alerts SET created_at=?", (old,))
    assert store.escalate() == [alert["id"]]
    assert store.alerts()[0]["status"] == "escalated"
    assert store.acknowledge(alert["id"])
    assert not store.acknowledge(alert["id"])
    assert not store.escalate()
    ancient = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
    with store.connect() as db:
        db.execute("UPDATE alerts SET created_at=?", (ancient,))
        db.execute("UPDATE events SET created_at=?", (ancient,))
    store.prune()
    assert not store.events()
    assert not store.alerts()


def test_persistence_after_reopen(care):
    engine, store = care
    engine.respond("help", "a")
    reopened = Store(store.path)
    assert reopened.events()[0]["category"] == "assistance"
    assert len(reopened.alerts()) == 1


@pytest.mark.parametrize(
    "word,language", [("ஆமாம்!", "ta"), ("हाँ।", "hi"), ("yes!", "en")]
)
def test_confirmation_preserves_indic_combining_marks(care, word, language):
    engine, store = care
    engine.respond("I took medicine", "a", language)
    assert engine.respond(word, "a", language)["action"] == "saved"


def test_demo_correction_remains_simulated(care):
    engine, store = care
    engine.respond("I took medicine", "demo-a", simulated=True, source="demo")
    engine.respond("I did not take medicine", "demo-a")
    engine.respond("yes", "demo-a")
    assert store.events()[0]["simulated"]
    assert store.events()[0]["source"] == "demo"


def test_expired_confirmation_cannot_be_saved(care):
    import json

    engine, store = care
    engine.respond("I took medicine", "a")
    pending = store.pending("a")
    pending["_created_at"] = (
        datetime.now(timezone.utc) - timedelta(minutes=11)
    ).isoformat()
    with store.connect() as db:
        db.execute("UPDATE sessions SET pending=? WHERE id='a'", (json.dumps(pending),))
    assert engine.respond("yes", "a")["action"] == "clarify"
    assert not store.events()
