# Sevili architecture

The browser has two audio paths. Passive capture uses an AudioWorklet to gather mono PCM, downsample it to 16 kHz WAV, and classify independent four-second windows. Busy windows are discarded instead of creating an unbounded inference queue. Active recording uses MediaRecorder for up to 20 seconds; its transcript is reviewed before entering the care conversation.

Nginx serves the built React application on port 3000 and proxies `/api` and WebSockets to FastAPI. Only the frontend port is exposed. The backend runs one worker so its live WebSocket clients, model instances, and monitoring heartbeats share one process.

YAMNet predicts acoustic classes. A configurable score threshold admits an observation; it does not mean a calibrated probability. Repeated cough windows cause a contextual check-in and an unresolved review alert. The review alert remains visible until a human acknowledges it, even if there is no spoken response. Silence never confirms safety.

Whisper handles transcription. The care engine uses explicit multilingual phrase rules. Assistance takes precedence over pending confirmations. Routine reports remain pending per browser session until confirmed; corrections replace the pending text. The exact text is stored, preserving negation rather than asserting medication was taken. Symptom reports are saved as self-reported information and produce review alerts.

Events include `id`, UTC `created_at`, `category`, `source`, `title`, `detail`, `confirmed`, `simulated`, model `confidence` score, and contextual `metadata`. Sources distinguish `audio_detected`, `self_reported`, `inferred`, and `demo`. Symptom responses link to their preceding inferred pattern. Demo data is excluded from real counts and baseline calculation.

SQLite uses WAL and transactions with a new connection per operation. A named Compose volume retains the database across restarts. Records expire under the user’s retention setting. Raw audio is never written to the database.

API contract:

- `GET /api/health`: server liveness and separate model readiness/errors.
- `GET /api/state`: events, alerts, settings, statistics and expiring monitoring state.
- `POST /api/report`: `{text, session_id, language}` → reply, action, optional event or pending confirmation.
- `POST /api/audio/transcribe`: multipart audio, consent, language → transcript for review; a recognized assistance request immediately creates an alert and returns its care response.
- `POST /api/audio/classify`: multipart audio, consent, session, language → scores, observation and optional follow-up.
- `POST /api/monitoring`: expiring foreground capture heartbeat.
- `POST /api/alerts/{id}/acknowledge`: human acknowledgement.
- `PUT /api/settings`: validated household preferences.
- `POST /api/demo`, `DELETE /api/demo`: explicitly simulated journeys and cleanup.
- `DELETE /api/sessions/{id}/pending`: cancel the current pending conversation.
- `GET /api/export`: JSON event and alert export.
- `WS /api/ws`: refresh notices; clients fetch the latest state, with five-second polling as recovery.

Local Docker startup requires no keys. Public weights are cached inside the image at build time. The application reports model failures separately from service health and does not silently substitute a simulated result for real inference.

Password accounts, role permissions and protected WebSockets are now implemented. Remaining production work includes transport protection for remote deployment, calibrated detection and false-alert measurement, larger multilingual models, notification-provider delivery receipts, and native background audio. Production monitoring and clinical reliability are outside this prototype.

## Separate role clients

Three React entry paths share the FastAPI/SQLite care service: elderly companion, primary caregiver dashboard, and family/secondary contact. Each role has a scoped PWA manifest and app shell. WebSocket refresh plus polling keeps the clients aligned; short-lived presence represents an open app, not human availability. Alert delivery receipts are separate from human acknowledgements. Family acknowledgement is allowed after escalation. Linked check-in replies and care-response events feed the shared timeline.

The service worker caches static app assets only; it excludes care API responses and audio. Explicitly consented offline text reports use IndexedDB with a 25-item limit and 24-hour expiry. Reconnection retries use request identifiers; routine reports still require confirmation. Raw audio is not queued. Grounded history answers use retained non-demo records. Account middleware enforces roles, invitation-based enrollment, session expiry and conversation ownership; see [ACCOUNTS.md](ACCOUNTS.md).
