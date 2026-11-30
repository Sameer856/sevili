"""End-to-end HTTP checks against a running Compose stack. Uses only stdlib."""

import argparse
import io
import json
import time
import urllib.error
import urllib.request
import uuid
import wave
from http_client import CareClient

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://localhost:3000")
parser.add_argument(
    "--models",
    action="store_true",
    help="Require real model readiness and classify generated silence",
)
args = parser.parse_args()
care = CareClient(args.url)
care.login()


def request(path, body=None, method=None):
    return care.request(path, body, method)


with urllib.request.urlopen(args.url, timeout=15) as page:
    assert b"Sevili" in page.read(), "Main screen is not served"
assert request("/api/health")["status"] == "ok"
session = "smoke-" + str(uuid.uuid4())
for scenario in ("medication", "cough", "help"):
    result = request("/api/demo", {"scenario": scenario, "session_id": session})
    if scenario == "medication":
        assert result["action"] == "confirm"
        saved = request(
            "/api/report", {"text": "yes", "session_id": result["session_id"]}
        )
        assert saved["action"] == "saved"
        assert saved["event"]["simulated"]
    if scenario == "cough" and result["action"] == "followup":
        followup = request(
            "/api/report",
            {"text": "It started yesterday", "session_id": result["session_id"]},
        )
        assert followup["action"] == "alert"
    if scenario == "help":
        assert result["action"] == "alert"
state = request("/api/state")
for alert in state["alerts"]:
    if alert["simulated"] and alert["status"] != "acknowledged":
        assert request(f"/api/alerts/{alert['id']}/acknowledge", {}, "POST")[
            "acknowledged"
        ]

if args.models:
    for _ in range(60):
        health = request("/api/health")
        if all(value == "ready" for value in health["models"].values()):
            break
        if any(
            value in ("unavailable", "disabled") for value in health["models"].values()
        ):
            raise AssertionError(f"Models not ready: {health}")
        time.sleep(2)
    assert all(value == "ready" for value in health["models"].values()), health
    audio = io.BytesIO()
    with wave.open(audio, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes(b"\0\0" * 16000 * 4)
    boundary = "sevili" + uuid.uuid4().hex
    fields = {"session_id": session + "-audio", "consent": "true", "language": "en"}
    chunks = []
    for name, value in fields.items():
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    chunks.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="silence.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
    )
    chunks.extend([audio.getvalue(), f"\r\n--{boundary}--\r\n".encode()])
    req = urllib.request.Request(
        args.url + "/api/audio/classify",
        data=b"".join(chunks),
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "X-Sevili-Request": "1",
            "X-Sevili-Role": "elderly",
        },
    )
    with care.opener.open(req, timeout=180) as response:
        classification = json.load(response)
    assert classification["top_classes"], (
        "Real YAMNet inference did not return class scores"
    )
    print("Real model load and YAMNet audio inference passed.")

# This script intentionally creates only marked demo records. Keep them for visual inspection.
print(
    "PASS: main page, keyless API, care confirmation, cough follow-up, assistance, acknowledgement."
)
