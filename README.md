# Sevili — Every Sound Matters

[GitHub repository](https://github.com/Sameer856/sevili) · [Verification](https://github.com/Sameer856/sevili/actions/workflows/ci.yml) · [Mobile build artifacts](https://github.com/Sameer856/sevili/actions/workflows/mobile.yml)

A voice-first elderly care prototype that connects **passive acoustic observations**, **active voice check-ins**, and a **caregiver timeline**. Built from scratch for the Healthcare track.

## Three separate experiences

- **Sevili Companion:** [elderly mobile app](http://localhost:3000/elderly/) with large voice controls, care logging, check-ins and Help.
- **Sevili Caregiver:** [caregiver dashboard](http://localhost:3000/caregiver/) with timelines, alerts, handover notes, grounded care queries and settings; responsive on mobile.
- **Sevili Family:** [family mobile app](http://localhost:3000/family/) with daily updates, family check-ins and secondary response to escalated alerts.

Each has a separate launch URL, scoped web-app manifest and home-screen identity. They are installable Progressive Web Apps connected to the same care circle. See [role-app setup, workflows and limits](docs/ROLE_APPS.md).

![Sevili app chooser](docs/role-apps-preview.jpg)

## Start with Docker

Install Docker Desktop (or Docker Engine with the Compose plugin), start Docker, then run from this repository’s root:

```sh
docker compose up --build
```

Open **http://localhost:3000**. No `.env` file, paid API account or external API key is required to start. Create your local household account during first-run setup. The exposed port serves the application, and `/api/health` reports service and model status. SQLite persists in the `care-data` Docker volume.

Once built, start the existing images in the background with `docker compose up -d`. The full Docker build, health checks, real audio inference and care workflows were verified on Apple Silicon on November 30, 2026; see [validation notes](docs/VALIDATION.md).

The first build downloads public **YAMNet** and **multilingual Whisper base** weights automatically. Internet access to package registries, TensorFlow Hub and Hugging Face is needed during the first build. Downloads and TensorFlow make this a substantial image: allow several GB of disk space, about 6 GB of available Docker memory, and several minutes on a typical connection. These are planning estimates, not benchmark results. Subsequent starts reuse the image and model cache. The application screen starts while model loading completes; audio controls become available when the corresponding model is ready.

```sh
docker compose ps
docker compose logs -f backend
# Smoke checks require dedicated test accounts; see docs/ACCOUNTS.md.
# CI creates them only in its disposable database.
docker compose down
```

`down` keeps care records. `docker compose down --volumes` deletes the database. To change the port or Whisper model, copy `.env.example` to `.env`, edit the values, then rebuild. `WHISPER_MODEL=small` may improve regional-language recognition at a higher resource cost. Use a multilingual model, never an `.en` variant for Tamil/Hindi.

## Sign in and connect mobile apps

All care data now requires a role-assigned account. On first start, run `docker compose exec backend cat /data/setup-code`, then create your own caregiver password at [the caregiver app](http://localhost:3000/caregiver/). Use **Account** to invite the elderly and family accounts. There are no default credentials. Existing records stay in the Docker volume.

See [account setup and recovery](docs/ACCOUNTS.md), [native iOS/Android projects and build instructions](mobile/README.md), and [the separate role-app guide](docs/ROLE_APPS.md). Phones need the server's trusted HTTPS URL. The GitHub mobile workflow produces testing APKs and unsigned iOS build artifacts.

## Try the three care journeys

The caregiver dashboard’s **Practice journeys** button creates explicitly marked demo observations. The same care engine processes demos and real interactions, but demo events are excluded from real statistics and acoustic baselines.

1. **Everyday care logging:** Open Voice companion, choose a language, agree to audio processing, and tap to speak. Finish the recording, review the transcript, then send it. For “I took my morning medicine,” Sevili asks for confirmation before creating a self-reported medication update. You can correct or cancel it. Recognized assistance requests raise an alert immediately without waiting for transcript review.
2. **Passive observation and context:** Turn on passive listening. Four-second audio windows are classified by YAMNet. Three cough-containing windows within five minutes (configurable) trigger a spoken check-in. Reply with context; the response and related observations become a care record and review alert. A demo can exercise this workflow without recording actual audio.
3. **Assistance:** Say or type “I need help,” Tamil “உதவி வேண்டும்,” or Hindi “मुझे मदद चाहिए.” The care engine immediately creates an in-app alert. Open Care alerts in a second browser window and acknowledge it. Unacknowledged alerts change to “escalated” after the configured delay.

**Notification scope:** delivery is to the open caregiver dashboard over WebSockets, with polling recovery. No SMS, email, push notification, phone call, or emergency dispatch is connected. Alert states are `pending`, `escalated`, and `acknowledged`; the app never claims an external notification was delivered.

## What works and what needs validation

- React + TypeScript: separate elderly, caregiver and family apps, role launcher, timeline, alerts, settings, export, responsive layouts and installable web-app shells.
- Shared care loop: app-delivery receipts, caregiver acknowledgement feedback, family check-ins and linked replies, care notes, secondary acknowledgement after escalation, and grounded record queries.
- Opt-in pending text updates use IndexedDB with retry deduplication. The service worker caches application code, not care API data or raw audio. See the role-app guide for offline limitations.
- FastAPI + SQLite: persistent events, confirmation/correction, symptom reports, follow-up linkage, timed in-app escalation, retention, WebSockets.
- Real audio paths: browser microphone → local server Whisper transcription; microphone or uploaded audio → server YAMNet classification.
- Tamil, Hindi and English responses and rule-based intents, plus a bounded set of Tanglish/Hinglish phrases. This is not open-ended multilingual reasoning. Recognition quality and accent robustness require recordings from real speakers; no accuracy claim is made.
- Browser text-to-speech uses installed system voices. Missing Tamil/Hindi voices are shown explicitly; install the relevant OS voice for spoken output. The response text always remains visible.
- Personal cough baseline appears after at least three historical UTC days with records; it is an average over recorded days, not a validated health metric. Displayed counts represent audio **windows**, not individual coughs.
- Fall-like impact, distress, and other acoustic labels are uncertain observations. No fall confirmation, diagnosis, medication verification, or treatment recommendation is made.

See [validation notes](docs/VALIDATION.md) for the checks actually performed and their limits. Submission assets are tracked in [the submission checklist](docs/SUBMISSION.md).

## Microphone and privacy

Microphones require **localhost or HTTPS**. A remote plain-HTTP URL may display the app but cannot use a microphone. Upload WAV, MP3, M4A, OGG or WebM audio as a real-inference fallback (12 MB maximum; first 30 seconds processed).

Monitoring is foreground-only and stops when the tab is hidden, the stream ends, audio is interrupted, or classification/heartbeat requests fail. The shared monitoring state expires after 15 seconds without a heartbeat. Starting a voice conversation pauses passive listening to avoid recording spoken replies; restart listening after the conversation.

Audio is decoded in memory and discarded after processing. Only event metadata, exact confirmed reports, alerts, and preferences are stored. Unconfirmed conversations expire after ten minutes. Choose retention in Care settings; records are pruned on startup, on retention changes, and hourly. The timeline displays the latest 1,000 events; event exports and statistics use all retained events. In Docker, inference stays inside your server. If you host the server remotely, audio travels to that server, so use HTTPS and obtain consent.

This is a **single-household prototype with password-based accounts and server-enforced roles**. Complete first-run owner setup before use. Use a trusted HTTPS endpoint for remote phones and synthetic records for public demonstrations. Production security review, MFA and multi-household isolation remain outside this build. Sevili supports human care; it is not a medical or emergency service.

## Local development

Use Node.js 22+ and **Python 3.11**. Docker supplies these versions automatically. Python 3.14 is not supported by the pinned inference dependencies. Install `ffmpeg` locally if you want real audio processing outside Docker.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.lock
cd frontend
npm ci
npm run dev
```

In a second terminal, from the repository root:

```sh
cd backend
DISABLE_MODELS=1 ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

This light development mode runs care workflows and labelled demos but **disables real audio inference**; model status says disabled. To enable local inference:

```sh
.venv/bin/python -m pip install -r backend/requirements-inference.lock
cd backend
MODEL_DIR=../models ../.venv/bin/python prepare_models.py
MODEL_DIR=../models ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Windows: use `.venv\Scripts\python` and PowerShell environment syntax (`$env:DISABLE_MODELS='1'`), or use the platform-independent Docker command above.

## Checks

```sh
cd backend
../.venv/bin/python -m pytest -q
cd ../frontend
npm run build
```

GitHub Actions runs backend tests, the frontend production build, and a complete Docker build/start smoke check with real model readiness and YAMNet inference. Backend unit tests use controlled model doubles to test application behavior; they do not establish model accuracy. The Docker job exercises actual model loading and generated silence classification; it does not establish speech accuracy either.

## Repository layout

```text
sevili/
├── backend/             FastAPI, local models, care engine, SQLite, tests
├── frontend/            React UI, audio capture, Nginx, production Dockerfile
├── scripts/smoke.py     HTTP workflows and optional real-model smoke test
├── models/              Ignored local model cache
├── demo/                Reproducible voice scenarios
├── docs/                Architecture, validation and submission notes
├── .github/workflows/   Automated checks
├── docker-compose.yml   Single-command startup, exposed port 3000
├── .env.example         Optional defaults; no secrets
└── LICENSE              MIT for original application code
```

The entire repository is self-contained in this folder. Direct dependency inputs are in `requirements*.txt`; resolved transitive versions are pinned in `requirements*.lock` and used by Docker/CI. Frontend dependencies are pinned in `package-lock.json`. Runtime dependencies are downloaded from public registries; generated model weights, databases, environment secrets, and dependencies are ignored by Git.

## GitHub handoff

A local Git repository is initialized. Create an empty GitHub repository and use its URL:

```sh
git add .
git commit -m "Build Sevili voice-first care prototype"
git remote add origin https://github.com/YOUR-ACCOUNT/sevili.git
git push -u origin main
```

Keep the hackathon repository public during evaluation. No remote repository is created or published by this local setup.

## Model sources and licenses

- [YAMNet documentation](https://www.tensorflow.org/hub/tutorials/yamnet) and [model](https://tfhub.dev/google/yamnet/1): Google/TensorFlow, Apache 2.0 model license; AudioSet classes are acoustic labels, not clinical labels.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper): MIT implementation using [OpenAI Whisper](https://github.com/openai/whisper), MIT; public converted weights are downloaded by the library.
- [React](https://github.com/facebook/react), [FastAPI](https://github.com/fastapi/fastapi), and [Lucide](https://lucide.dev/license) retain their respective upstream licenses. Original Sevili application code is MIT.

No competitor code or proprietary company implementation is included.

## Vercel deployment

Full-stack hosting uses two Vercel container services and durable PostgreSQL. See [the Vercel deployment guide](docs/VERCEL.md). Local Docker startup remains available without external API keys.
