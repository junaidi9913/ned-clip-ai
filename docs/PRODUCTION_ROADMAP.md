# NED Clip AI — Production Roadmap

## Product objective

Build a mobile-first clipping studio that turns a user-provided, lawfully accessible source video into reviewed vertical short-form edits. The target workflow is:

1. Accept a YouTube URL for metadata and source identification.
2. Obtain media only through an authorized upload or an explicitly supported, rights-compliant source integration.
3. Transcribe speech and retain reliable time ranges.
4. rank candidate moments using transcript, audio, and sampled visual evidence.
5. Render vertical clips with configurable captions and safe framing.
6. Generate suggested hooks, titles, descriptions, and thumbnail concepts.
7. Export real MP4 files and supporting metadata.

Virality is a probabilistic quality estimate, never a guarantee.

## Architecture decision

Upgrade the existing repository; do not perform a wholesale rewrite.

Preserve and harden:
- FastAPI service for server-side orchestration.
- FFmpeg as the deterministic media/rendering engine.
- faster-whisper for server-side transcription.
- The mobile web frontend.
- The local browser editor as an optional low-cost path, not as the only production path.

Integrate experimental work only after its dependencies, memory profile, browser compatibility, and tests are verified. In particular, visual frame classification must not be described as full scene understanding.

## Non-negotiable engineering rules

- Keep `main` deployable; all work happens on a dedicated branch and enters main through review.
- Never download or process YouTube media through an unsupported or unauthorized mechanism. URL metadata is not media access.
- Enforce upload size, duration, MIME/container validation, timeouts, and cleanup of temporary files.
- Treat user-supplied media and text as untrusted input.
- Do not expose API keys or secrets in frontend code, logs, or repository files.
- Long-running tasks must report progress and fail with actionable errors.
- A completed job must produce a playable MP4 that can be downloaded; UI state alone is not success.
- Distinguish true word alignment from estimated phrase timing in the UI and documentation.
- Prefer local/open models where practical, but document device, memory, bandwidth, and model-download limits. Do not promise unlimited free compute.

## Delivery phases and acceptance criteria

### Phase 0 — Stabilize the baseline
- Fix the local Whisper timestamp failure using timestamped chunks supported by the selected ONNX model.
- Validate empty/malformed transcription results and release model/audio resources on both success and failure.
- Keep a regression check for the selected timestamp mode.
- Verify the local editor can render a short synthetic clip with burned-in captions.

### Phase 1 — Reliable source and job lifecycle
- Support authorized local upload and a clearly separated YouTube metadata-only URL flow.
- Add a job state model: queued, validating, extracting, transcribing, analyzing, rendering, completed, failed, cancelled.
- Add progress, bounded retries, cancellation where safe, and cleanup.
- Add explicit limits and useful error messages for mobile users.

### Phase 2 — Moment intelligence
- Build candidate windows from transcript structure, pauses, speaker turns, and duration constraints.
- Score candidates on hook clarity, context completeness, payoff, emotional/humor/information value, and ending quality.
- Add sampled visual evidence as a separate score, not as a substitute for contextual understanding.
- Return an explanation and confidence/uncertainty for every candidate.
- Keep human selection available until measured quality supports safe automation.

### Phase 3 — Editing and rendering
- Add vertical 9:16 framing with face/speaker-aware crop when supported and safe center-crop fallback.
- Add caption themes with readable safe margins, phrase timing, keyword emphasis, and configurable typography.
- Render using deterministic FFmpeg commands and validate output dimensions, duration, audio stream, and playability.
- Never label estimated phrase timing as word-level synchronization.

### Phase 4 — Packaging and publishing assets
- Generate multiple hook/title/description/hashtag suggestions grounded in the clip content.
- Generate thumbnail image assets only when an image-generation backend is configured; otherwise provide a thumbnail frame and design brief.
- Keep music and sound effects optional and rights-aware.
- Export MP4 plus a metadata file.

### Phase 5 — Device and production validation
- Test on real Android Chrome devices at low, medium, and high memory budgets.
- Test short and long media, no-speech audio, noisy audio, portrait/landscape input, corrupt uploads, and interrupted jobs.
- Measure processing time, peak memory, output quality, and failure rate.
- Document hosting limits and a local-only operating mode.

## Resource controls added in the current branch

The API now has conservative, process-local admission controls:
- At most two media requests are admitted at once by default.
- At most one server render runs at once by default.
- Capacity wait is bounded to 30 seconds; requests that cannot enter receive HTTP 503 with a Retry-After hint.
- Uploads retain the 500 MB cap and check available temporary-disk space before accepting a job and while writing chunks.
- A configurable 1 GiB free-space reserve is maintained by default.
- Limits can be tuned with `NED_MAX_CONCURRENT_MEDIA_JOBS`, `NED_MAX_CONCURRENT_RENDER_JOBS`, `NED_CAPACITY_WAIT_SECONDS`, and `NED_MIN_FREE_DISK_BYTES`.

These controls are intentionally per process. They are not a durable queue and do not coordinate multiple Uvicorn workers or multiple containers. Do not scale the API horizontally until a shared job broker and shared resource accounting are implemented.

## Job lifecycle implementation plan

The durable job lifecycle remains outstanding and is the next architectural milestone:
1. Introduce a persistent job record with a generated ID, owner/session access token, state, progress, timestamps, attempt count, and safe error code.
2. Use a shared queue (Redis-backed worker queue or equivalent managed queue) rather than in-memory tasks for production.
3. Split upload acceptance from execution: persist authorized source media, enqueue, and return the job ID immediately.
4. Expose authenticated status/progress polling and cancellation. Cancellation must terminate the actual FFmpeg process; do not merely cancel the HTTP coroutine while a native subprocess continues.
5. Make retries bounded and idempotent, with cleanup/retention policies for source, intermediate, and output files.
6. Recover queued/running jobs after worker restart and mark unrecoverable jobs failed with an actionable reason.
7. Add integration tests for queue saturation, duplicate requests, cancellation, worker restart, disk pressure, and output retention.

A lightweight in-memory queue may be used only for local development and must be labeled non-durable. The production API must not claim crash recovery until the shared queue and restart tests exist.

## Current known limitations

- The server path currently requires the source video file separately; a YouTube URL alone supplies metadata, not video bytes.
- Moment selection in the baseline is heuristic and does not reliably understand jokes, story arcs, or visual context.
- The local browser editor is experimental and resource-intensive on phones.
- The timestamp fix in this branch returns timestamped Whisper chunks; phrase timing is estimated within those chunks and is not true word alignment.
- AI-generated hooks and thumbnails are not yet implemented as a complete production pipeline.

## Release gate

Do not call the application production-ready until:
1. automated checks pass;
2. a real short test video transcribes and renders end-to-end;
3. the resulting MP4 is verified playable and downloadable;
4. the workflow is tested on an Android phone;
5. known limits and failure modes are visible to the user.
