# NED Clip AI — Personal Edition completion plan

This project is for one private owner using an Android phone. It is not a public SaaS product. Avoid multi-user and multi-host infrastructure unless the scope changes.

## Existing foundation
- FastAPI backend and mobile web interface.
- YouTube URL validation and public metadata lookup.
- faster-whisper transcription and transcript-based candidate ranking.
- Synchronous FFmpeg render path with basic subtitles.
- SQLite persistent media queue for analysis and rendering, with progress, cancellation, download, and stale-job recovery.
- Browser-local Whisper/FFmpeg WebAssembly prototype.

## Priority 1 — make the core workflow reliable
1. Verify analysis cancellation, process recovery, and result retrieval on a mounted persistent volume.
2. Add a worker-supervision test: simulated crash, restart, and cancellation behavior.
3. Verify queue cancellation does not leave partial MP4 files or stuck job records.
4. Add cleanup for abandoned temporary upload directories after interrupted uploads.
5. Keep disk and upload limits conservative for the actual host.
6. Verify a short real authorized video from upload through playable MP4 download.

## Priority 2 — improve clip selection
1. [x] Improve transcript window scoring with opening hooks/questions, reaction signals, sentence completion, word variety, and filler penalties.
2. [x] Evaluate nearby setup context when a window begins around a reaction or punchline.
3. [x] Suppress near-duplicate overlapping candidate suggestions.
4. [ ] Verify candidate quality against a manually reviewed set of real Indonesian conversations and comedy clips.
5. [ ] Add owner preview and adjustable start/end times before rendering.
6. Clearly label heuristic scores as suggestions, not predictions of virality.

## Priority 3 — Android usability
1. Test the full flow on a physical Android phone.
2. Show clear upload, transcription, queue, render, and download states.
3. Make cancel/retry behavior understandable.
4. Test a realistic video size against available phone/server memory and storage.
5. Keep the browser-local editor optional until its memory behavior is dependable.

## Not required for this personal project
- Public user registration or multi-tenant ownership.
- Multi-host queue infrastructure.
- Enterprise monitoring or scaling.
- Public API access.
- Guaranteed unlimited free cloud compute.

## Release checklist
- [ ] Automated CI passes on the exact branch head.
- [ ] Worker crash/restart and cancellation tests pass.
- [x] Queued render includes subtitles and produces a valid MP4.
- [x] Transcription runs in the persistent analysis queue with stored results and cancellation.
- [ ] Real authorized video completes end-to-end.
- [ ] Output plays and downloads on physical Android.
- [ ] Persistent storage survives a server restart.
- [ ] Server remains private or protected by a trusted private network.
