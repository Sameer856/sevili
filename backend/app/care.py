"""Deterministic care conversations. Observations are never medical diagnoses."""

import re
import unicodedata
from datetime import datetime, timezone


MESSAGES = {
    "en": {
        "confirm": "You said: {report}. Shall I save this care update? Say yes to save, no to cancel, or tell me a correction.",
        "saved": "Recorded. Your caregiver can see this update in the care timeline.",
        "cancel": "Okay, I have not saved that update. What would you like to record?",
        "help": "I have raised an assistance alert on your caregiver dashboard. If you need urgent help, contact local emergency services or someone nearby.",
        "cough": "I noticed repeated coughing sounds. How are you feeling, and when did the cough start?",
        "symptom": "I have recorded what you told me and raised a caregiver review alert.",
        "unclear": "I did not understand that clearly. You can tell me about medicine, a meal, water, a symptom, or ask for help.",
        "repeat": "Please say yes to save, no to cancel, or tell me the corrected update.",
    },
    "ta": {
        "confirm": "நீங்கள் சொன்னது: {report}. இந்தப் பதிவைச் சேமிக்கவா? ஆமாம், இல்லை அல்லது திருத்தத்தைச் சொல்லுங்கள்.",
        "saved": "பதிவு செய்துவிட்டேன். உங்கள் பராமரிப்பாளர் இதைப் பார்க்கலாம்.",
        "cancel": "சரி, சேமிக்கவில்லை. என்ன பதிவு செய்ய வேண்டும்?",
        "help": "உங்கள் பராமரிப்பாளர் திரையில் உதவிக்கான அறிவிப்பை உருவாக்கியுள்ளேன். அவசர உதவி தேவைப்பட்டால் அருகில் உள்ளவரை அல்லது உள்ளூர் அவசர சேவையைத் தொடர்புகொள்ளுங்கள்.",
        "cough": "தொடர்ந்து இருமல் சத்தம் கேட்டது. எப்படி உணர்கிறீர்கள்? இருமல் எப்போது தொடங்கியது?",
        "symptom": "நீங்கள் சொன்னதைப் பதிவு செய்து பராமரிப்பாளருக்கான அறிவிப்பை உருவாக்கியுள்ளேன்.",
        "unclear": "தெளிவாகப் புரியவில்லை. மருந்து, உணவு, தண்ணீர், உடல்நிலை அல்லது உதவி பற்றி சொல்லுங்கள்.",
        "repeat": "சேமிக்க ஆமாம், ரத்து செய்ய இல்லை, அல்லது திருத்தத்தைச் சொல்லுங்கள்.",
    },
    "hi": {
        "confirm": "आपने कहा: {report}। क्या मैं यह जानकारी दर्ज कर दूँ? हाँ, नहीं कहें या सुधार बताएं।",
        "saved": "दर्ज कर दिया। देखभाल करने वाला इसे देख सकता है।",
        "cancel": "ठीक है, दर्ज नहीं किया। आप क्या बताना चाहेंगे?",
        "help": "आपके देखभाल करने वाले के डैशबोर्ड पर सहायता अलर्ट बना दिया है। तुरंत मदद चाहिए तो पास के व्यक्ति या स्थानीय आपातकालीन सेवा से संपर्क करें।",
        "cough": "बार-बार खाँसने की आवाज़ सुनाई दी। आप कैसा महसूस कर रहे हैं और खाँसी कब शुरू हुई?",
        "symptom": "आपकी बात दर्ज कर दी और देखभाल करने वाले के लिए अलर्ट बनाया है।",
        "unclear": "स्पष्ट नहीं समझ पाया। दवा, खाना, पानी, लक्षण या मदद के बारे में बताएं।",
        "repeat": "दर्ज करने के लिए हाँ, रद्द करने के लिए नहीं कहें या सुधार बताएं।",
    },
}

WORDS = {
    "help": [
        "help",
        "emergency",
        "assistance",
        "dizzy",
        "breathless",
        "can't breathe",
        "cannot breathe",
        "chest pain",
        "உதவி",
        "மயக்கம்",
        "மயக்கமா",
        "மூச்சு",
        "மார்பு வலி",
        "மதத்",
        "मदद",
        "चक्कर",
        "सांस",
        "सीने में दर्द",
        "udhavi",
        "mayakkam",
        "bachao",
        "madad",
    ],
    "medication": [
        "medicine",
        "medication",
        "tablet",
        "pill",
        "மாத்திரை",
        "மருந்து",
        "mathirai",
        "maathirai",
        "marunthu",
        "दवा",
        "दवाई",
        "goli",
        "dawai",
    ],
    "meal": [
        "breakfast",
        "lunch",
        "dinner",
        "meal",
        "food",
        "ate",
        "eaten",
        "சாப்பிட்ட",
        "சாப்பாடு",
        "உணவு",
        "saapten",
        "sapten",
        "saapti",
        "खाना",
        "नाश्ता",
        "khana",
        "nashta",
    ],
    "hydration": [
        "water",
        "drank",
        "drink",
        "தண்ணீர்",
        "தண்ணி",
        "thanni",
        "thanneer",
        "पानी",
        "paani",
        "pani",
    ],
    "symptom": [
        "cough",
        "fever",
        "pain",
        "sick",
        "unwell",
        "tired",
        "இருமல்",
        "காய்ச்சல்",
        "வலி",
        "சோர்வு",
        "irumal",
        "kaichal",
        "खांसी",
        "खाँसी",
        "बुखार",
        "दर्द",
        "khansi",
        "bukhar",
    ],
}
YES = {
    "yes",
    "yeah",
    "yep",
    "okay",
    "ok",
    "confirm",
    "save",
    "ஆமா",
    "ஆமாம்",
    "ஆம்",
    "சரி",
    "aama",
    "ama",
    "seri",
    "हाँ",
    "हां",
    "जी",
    "haan",
    "han",
    "ha",
    "ji",
}
NO = {
    "no",
    "cancel",
    "nope",
    "இல்லை",
    "இல்ல",
    "வேண்டாம்",
    "illa",
    "illai",
    "नहीं",
    "नही",
    "nahi",
    "nahin",
}


def has(text, token):
    # Latin word boundaries avoid matching 'pill' inside 'spill'. Indic words need suffix matching.
    if token.isascii():
        return bool(re.search(r"(?<!\w)" + re.escape(token) + r"(?!\w)", text))
    return token in text


def intent(text):
    normalized = text.lower().strip()
    for category, words in WORDS.items():
        if any(has(normalized, word) for word in words):
            return category
    return None


class CareEngine:
    def __init__(self, store):
        self.store = store

    def respond(
        self, text, session_id, language="en", simulated=False, source="self_reported"
    ):
        msg = MESSAGES[language]
        # Keep Indic vowel signs and combining marks when stripping punctuation.
        clean = "".join(
            char
            for char in text.lower()
            if not unicodedata.category(char).startswith("P")
        ).strip()
        category = intent(text)
        pending = self.store.pending(session_id)
        # Urgent requests always take precedence over routine confirmation.
        if category == "help":
            event = self.store.event(
                "assistance",
                source,
                "Assistance requested",
                text,
                confirmed=True,
                simulated=simulated,
            )
            self.store.alert(event, "Assistance requested", text)
            self.store.pending(session_id, None)
            return dict(reply=msg["help"], event=event, action="alert")
        if pending and pending["kind"] == "confirmation":
            simulated = pending["simulated"]
            source = pending["source"]
        if pending and (pending["kind"] != "followup" or clean in NO):
            if clean in NO:
                self.store.pending(session_id, None)
                return dict(reply=msg["cancel"], action="cancelled")
            if clean in YES:
                event = self.store.event(
                    pending["category"],
                    pending["source"],
                    pending["title"],
                    pending["text"],
                    confirmed=True,
                    simulated=pending["simulated"],
                )
                self.store.pending(session_id, None)
                return dict(reply=msg["saved"], event=event, action="saved")
            if category is None:
                return dict(reply=msg["repeat"], action="clarify", pending=pending)
        if pending and pending["kind"] == "followup":
            # A bare yes does not explain a symptom. Ask for context rather than inventing it.
            if clean in YES:
                return dict(reply=msg["cough"], action="followup")
            event = self.store.event(
                "symptom",
                source,
                "Cough check-in response",
                text,
                confirmed=True,
                simulated=pending["simulated"],
                metadata={"related_event_id": pending["event_id"]},
            )
            self.store.alert(event, "Cough check-in needs review", text, "review")
            self.store.pending(session_id, None)
            return dict(reply=msg["symptom"], event=event, action="alert")
        if category == "symptom":
            event = self.store.event(
                "symptom",
                source,
                "Symptom reported",
                text,
                confirmed=True,
                simulated=simulated,
            )
            self.store.alert(event, "Symptom reported", text, "review")
            self.store.pending(session_id, None)
            return dict(reply=msg["symptom"], event=event, action="alert")
        if category in ("medication", "meal", "hydration"):
            # Store the exact report, including negation. Never infer that medication was taken.
            title = {
                "medication": "Medication update",
                "meal": "Meal update",
                "hydration": "Hydration update",
            }[category]
            pending = dict(
                kind="confirmation",
                category=category,
                text=text,
                title=title,
                source=source,
                simulated=simulated,
            )
            self.store.pending(session_id, pending)
            english_activity = {
                "medication": "gave a medication update",
                "meal": "gave a meal update",
                "hydration": "gave a hydration update",
            }[category]
            return dict(
                reply=msg["confirm"].format(activity=english_activity, report=text),
                action="confirm",
                pending=pending,
            )
        return dict(reply=msg["unclear"], action="clarify")

    def acoustic(
        self, label, score, session_id, simulated=False, source="audio_detected"
    ):
        event = self.store.event(
            label,
            source,
            label.capitalize() + " sound detected",
            "Acoustic observation; not a confirmed symptom or incident.",
            simulated=simulated,
            confidence=score,
        )
        result = dict(event=event, action="observed")
        if label == "cough":
            recent = [
                e
                for e in self.store.events()
                if e["category"] == "cough"
                and e["simulated"] == simulated
                and (
                    datetime.now(timezone.utc) - datetime.fromisoformat(e["created_at"])
                ).total_seconds()
                < 300
            ]
            # Cooldown prevents one prompt per audio window. Simulations are isolated from real counts.
            followups = [
                e
                for e in self.store.events()
                if e["category"] == "pattern"
                and e["simulated"] == simulated
                and (
                    datetime.now(timezone.utc) - datetime.fromisoformat(e["created_at"])
                ).total_seconds()
                < 300
            ]
            if (
                len(recent) >= self.store.settings()["cough_threshold"]
                and not followups
            ):
                pattern = self.store.event(
                    "pattern",
                    "inferred",
                    "Repeated coughing sounds",
                    f"{len(recent)} audio windows contained a cough in the last 5 minutes. A voice check-in is suggested.",
                    simulated=simulated,
                    metadata={"observation_ids": [e["id"] for e in recent]},
                )
                self.store.pending(
                    session_id,
                    dict(kind="followup", event_id=pattern["id"], simulated=simulated),
                )
                self.store.alert(
                    pattern,
                    "Cough check-in requested",
                    "Review if the person does not respond; silence does not confirm safety.",
                    "review",
                )
                result.update(action="followup", pattern=pattern)
        elif label in ("scream", "cry", "groan", "impact"):
            self.store.alert(
                event,
                "Sound needs a caregiver check",
                "Unconfirmed " + label + " sound. Please check on the person.",
                "review",
            )
        return result
