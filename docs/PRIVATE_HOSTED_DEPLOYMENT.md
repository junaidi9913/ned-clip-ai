# Private hosted deployment (single owner)

This is a single-owner deployment guide, not a public multi-user service.

## Required protection

Set these environment variables on the hosted service before exposing its URL:

- `NED_REQUIRE_AUTH=true`
- `NED_APP_USERNAME`: choose a private username.
- `NED_APP_PASSWORD`: choose a long, unique password (at least 20 random characters).
- `CORS_ORIGINS`: leave unset/empty when the UI and API are served from this same origin.

The application uses HTTP Basic authentication for the UI, API, uploads, job status, cancellation, and downloads. The `/health` endpoint is intentionally public only for the platform health probe. If authentication is enabled but either credential is missing, protected routes fail closed with HTTP 503. The browser will prompt for credentials over HTTPS.

Do not put the username/password in Git, source files, screenshots, or chat. Enter them directly in the hosting provider's Environment page. Use HTTPS only; never expose the service over plain HTTP on an untrusted network.

## Storage and compute

The app stores its SQLite queue, uploaded videos, job results, and MP4 files under `NED_JOB_ROOT` and its SQLite database at `NED_JOB_DB`. Mount persistent storage at `/app/data` and set:

- `NED_JOB_ROOT=/app/data/jobs`
- `NED_JOB_DB=/app/data/ned-jobs.sqlite3`
- `HF_HOME=/models/huggingface` (prefer a persistent model cache if the selected platform supports it).

Keep this service to one instance: the current queue and concurrency limits are process-local, and SQLite is intended for this private single-owner deployment. Do not scale horizontally.

A persistent disk is required to retain queued jobs, source uploads, and generated MP4s across deploys/restarts. A free ephemeral filesystem is not suitable. Confirm the current service and disk charges in the provider dashboard before applying infrastructure.

## Verification checklist

1. Confirm the environment variables are present without revealing their values.
2. Open the service URL in a private/incognito browser; it must prompt for credentials.
3. Confirm wrong credentials are rejected and correct credentials open the app.
4. Confirm `/health` returns HTTP 200 for the platform probe.
5. Upload a video you own or are authorized to edit, run analysis, render a clip, and download the MP4 on Android.
6. Restart/redeploy the service and verify the SQLite job record and retained output still exist.
