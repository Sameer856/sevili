# Full-stack Vercel hosting

Live production: https://sevili.vercel.app

Verified on November 30, 2026: the three role shells, PostgreSQL-backed sign-in and care workflows, YAMNet inference, and both model readiness states. Production runs on Vercel Hobby with a Neon Free database. The existing Vercel project is connected to `Sameer856/sevili` through the official Vercel GitHub app, restricted to this repository. Pushes to the production branch `main` trigger production deployments automatically; the stable URL remains the same.

The root `vercel.json` defines two container services. The frontend serves the three role apps; `/api/*` routes to FastAPI. Both services listen on port 8080. Deploy from the repository root, without a framework or output-directory override.

## Persistent data

Create a fresh PostgreSQL database through Vercel Storage (for example, Neon). Set these project environment variables for the deployment environment:

- `DATABASE_URL`: PostgreSQL connection URL with the provider's required TLS options; store as sensitive.
- `SEVILI_SETUP_CODE`: a randomly generated, private first-owner setup code; store as sensitive.
- `PORT`: `8080`.

Never commit database URLs, setup codes, account credentials, or existing household data. A Vercel deployment without `DATABASE_URL` refuses to start, rather than silently using ephemeral SQLite. Local `docker compose up --build` continues to use its persistent SQLite volume without external service credentials.

Open `/caregiver/` and create the first caregiver with the private setup code. Use its account settings to issue single-use elderly and family invitations. Account setup, confirmations, events, alerts, receipts, settings and presence are stored in PostgreSQL. New deployments share this database. Use a separate database or schema for previews if previews must be isolated from production.

## Models and verification

The backend image includes FFmpeg, TensorFlow/YAMNet and multilingual Whisper base weights. Downloads occur at build time from their public sources. The first build can take several minutes. Allow the cold-start models to load, then check `/api/health`: both `acoustic` and `speech` must be `ready` before claiming voice inference is available.

Check `/elderly/`, `/caregiver/` and `/family/`. Test a practice medication confirmation, practice help request, caregiver acknowledgement and family escalation. Verify an account can still sign in after a new deployment. Avoid using real personal care information for the public hackathon demo.

Vercel scales idle functions to zero. Escalations are evaluated while the backend is active and on the next state request; this prototype does not provide guaranteed background emergency dispatch. Notifications remain in-app. WebSocket refreshes are instance-local; the existing polling path refreshes state across instances. Public production access must be checked in a signed-out browser so judges do not encounter Vercel authentication. App role authentication stays enabled.

## Integration tests

Use a disposable PostgreSQL database only:

```sh
SEVILI_TEST_DATABASE_URL=postgresql://USER:PASSWORD@HOST/DATABASE \
  .venv/bin/python -m pytest -q backend/tests/test_postgres.py
```

Tests create uniquely named schemas and remove those schemas afterward. GitHub Actions runs these checks against its own disposable PostgreSQL service. Never point test variables at a household database.

## Automatic deployment verification

After pushing to `main`, check the Vercel deployment’s Git commit against `git rev-parse HEAD`, wait for `READY`, then verify the public URL and `/api/health`. The GitHub Actions workflow separately runs backend, frontend, PostgreSQL and Docker checks. This setup uses Vercel’s Git integration and does not require a Vercel token in GitHub Actions. Never add database credentials or private demo sign-ins to the repository.
