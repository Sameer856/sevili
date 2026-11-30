"""Check the three independent app shells and their shared care loop."""

import argparse
import json
import urllib.request
import uuid
from http_client import CareClient

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://localhost:3000")
parser.add_argument(
    "--setup-code-stdin",
    action="store_true",
    help="Create dedicated test accounts in a disposable database",
)
args = parser.parse_args()
care = CareClient(args.url)
if args.setup_code_stdin:
    care.bootstrap()
else:
    care.login()


def get(path):
    req = urllib.request.Request(
        args.url + path, headers={"X-Sevili-Role": "caregiver"}
    )
    with care.opener.open(req, timeout=20) as response:
        return response.read()


def post(path, body):
    role = body.get("role") or (
        "elderly" if path in {"/report", "/checkins/respond"} else "caregiver"
    )
    return care.request("/api" + path, body, role=role)


def state():
    return json.loads(get("/api/state"))


ids = set()
for role, name in [
    ("elderly", "Sevili Companion"),
    ("caregiver", "Sevili Caregiver"),
    ("family", "Sevili Family"),
]:
    page = get("/" + role + "/").decode()
    assert f"<title>{name}</title>" in page
    assert "/" + role + "/manifest.webmanifest" in page
    manifest = json.loads(get("/" + role + "/manifest.webmanifest"))
    assert (
        manifest["scope"] == "/" + role + "/"
        and manifest["start_url"] == "/" + role + "/"
    )
    assert manifest["display"] == "standalone"
    ids.add(manifest["id"])
    for icon in manifest["icons"]:
        assert get(icon["src"]).startswith(b"\x89PNG\r\n\x1a\n")
assert len(ids) == 3
assert b"/api/" in get("/sw.js") and b"Care data" in get("/sw.js")
for asset in json.loads(get("/app-assets.json")):
    assert get(asset)

session = "role-smoke-" + str(uuid.uuid4())
payload = {
    "text": "I took my morning medicine",
    "session_id": session,
    "request_id": str(uuid.uuid4()),
    "practice": True,
}
confirmation = post("/report", payload)
assert confirmation["action"] == "confirm"
assert post("/report", payload) == confirmation
assert payload["text"] in confirmation["reply"]
saved = post(
    "/report",
    {
        "text": "yes",
        "session_id": session,
        "practice": True,
        "request_id": str(uuid.uuid4()),
    },
)
assert saved["event"]["simulated"]
assert any(event["id"] == saved["event"]["id"] for event in state()["events"])

checkin = post("/checkins", {"role": "family", "practice": True})
reply = post(
    "/checkins/respond", {"checkin_id": checkin["id"], "text": "I am feeling okay"}
)
assert reply["metadata"]["checkin_id"] == checkin["id"] and reply["simulated"]
note = post(
    "/notes",
    {
        "role": "caregiver",
        "text": "Practice handover: a check-in was completed.",
        "practice": True,
    },
)
assert note["source"] == "caregiver"

help_response = post(
    "/report",
    {
        "text": "I need help",
        "session_id": session,
        "practice": True,
        "request_id": str(uuid.uuid4()),
    },
)
alert = next(
    a for a in state()["alerts"] if a["event_id"] == help_response["event"]["id"]
)
post("/receipts", {"role": "caregiver", "alert_ids": [alert["id"]]})
assert next(a for a in state()["alerts"] if a["id"] == alert["id"])["deliveries"][
    "caregiver"
]
post(f"/alerts/{alert['id']}/acknowledge", {"role": "caregiver"})
updated = state()
assert (
    next(a for a in updated["alerts"] if a["id"] == alert["id"])["status"]
    == "acknowledged"
)
assert any(
    e["category"] == "care_response" and e["metadata"].get("alert_id") == alert["id"]
    for e in updated["events"]
)
print(
    "PASS: three unique installable app shells, icons, offline-shell assets, confirmation, retry deduplication, family check-in, caregiver note, delivery receipt and acknowledgement feedback."
)
