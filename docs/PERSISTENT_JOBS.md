# Persistent render jobs

NED Clip AI now accepts render jobs through `POST /api/jobs/render`. The API stores the
uploaded source and job state before returning a job ID. The mobile page polls
`GET /api/jobs/{id}`, can request cancellation with
`POST /api/jobs/{id}/cancel`, and downloads completed output from
`GET /api/jobs/{id}/download`.

## State lifecycle

`queued -> running -> succeeded | failed | cancelled`

- SQLite uses WAL mode, full synchronous commits, and atomic write transactions.
- Only one render is claimed at a time, including when multiple API processes share
  the same SQLite file.
- FFmpeg emits progress records; the API persists progress and worker heartbeats.
- A graceful server shutdown terminates the active FFmpeg process and returns its
  job to the queue.
- After an unclean process death, a new worker requeues a running job after its
  heartbeat has been stale for 30 seconds. A missing source file is marked
  `INPUT_MISSING`.
- Job IDs are random capability tokens. Treat them as private; anyone who obtains
  an ID can inspect, cancel, or download that job.

## Persistent disk is mandatory

The default paths are under `/app/data` in the container:

- `NED_JOB_DB=/app/data/ned-jobs.sqlite3`
- `NED_JOB_ROOT=/app/data/jobs`

Mount a persistent writable disk at `/app/data` in production. Without a persistent
volume, container replacement can delete the database and uploaded media, so
restart recovery cannot be guaranteed. Keep the database and job files on the
same persistent local volume; do not place SQLite on an unreliable network
filesystem.

For example, with Docker:

```sh
docker volume create ned-clip-data
docker run -p 10000:10000 -v ned-clip-data:/app/data \
  -e NED_JOB_DB=/app/data/ned-jobs.sqlite3 \
  -e NED_JOB_ROOT=/app/data/jobs ned-clip-ai:latest
```

SQLite is a single-host persistent queue, not a distributed queue across multiple
machines. Horizontal multi-host production should migrate the queue/leases to
PostgreSQL or Redis-backed infrastructure with shared object storage and
authentication.

## Current limitations

- The queued render API currently performs vertical crop and MP4 encoding; subtitle
  burn-in remains available on the legacy synchronous endpoint and is not yet
  exposed as a render-job option.
- Queue progress is FFmpeg output-time progress, not a detailed stage-by-stage
  upload/transcription/render estimate.
- Terminal job records and media are automatically pruned after 24 hours by default;
  configure `NED_JOB_RETENTION_SECONDS` (minimum one hour). Monitor the persistent
  volume and keep backups.
- The queue API currently uses unguessable job IDs as capability tokens; it does
  not yet provide user accounts or per-user access control.
- Android device testing is still required. Browser automation on Chromium is not
  equivalent to validation on a real Android phone.
