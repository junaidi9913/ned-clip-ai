# Persistent media job queue — personal edition

The render queue is intended for one owner on one server.

## API
- `POST /api/jobs/analyze`: upload an authorized source file and queue audio extraction plus Whisper transcription.\n- `POST /api/jobs/render`: upload an authorized source file and queue a vertical MP4 render.
- `GET /api/jobs/{id}`: read state and FFmpeg progress.
- `POST /api/jobs/{id}/cancel`: request cancellation.
- `GET /api/jobs/{id}/download`: download a completed MP4.

## Persistence
- SQLite database defaults to `data/ned-jobs.sqlite3`.
- Job media defaults to `data/jobs/`.
- Docker declares `/app/data` as a volume; mount persistent writable storage there.
- Back up the data directory before upgrading or moving the server.
- SQLite is suitable for this single-server personal setup. Do not run multiple independent app servers against separate local databases.

## Recovery and cleanup
- Running jobs use heartbeat timestamps.
- Stale running jobs are recovered when the application starts or the worker checks the queue.
- Graceful shutdown requeues an active job unless cancellation was requested.
- Completed/failed/cancelled job artifacts are pruned after the configured retention period (24 hours by default).
- Abrupt termination with a real mounted volume still needs a manual deployment-level test.

## Current limitations
- Analysis jobs store transcript segments and candidate timestamps in `analysis.json`; successful job status responses include that result.\n- Render jobs can burn transcript segment subtitles into the selected vertical MP4.
- Progress is based on FFmpeg output time, not detailed workflow stages.
- Job IDs are private capability tokens. Do not share them or expose the API on a public network.
- Queue capacity is bounded, but concurrent upload buffering still depends on the server/proxy ingress limits and available disk space.
