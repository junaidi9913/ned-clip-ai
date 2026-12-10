# NED Clip AI — current implementation

## Personal architecture
- One mobile-first frontend: `web/index.html`.
- One optional browser-local prototype: `web/local-editor.html`.
- One FastAPI backend: `app.py`.
- `youtube_utils.py` validates YouTube links and reads public oEmbed metadata only.
- `clip_ai.py` ranks transcript windows using lightweight text heuristics.
- faster-whisper transcribes an uploaded, authorized source file.
- FFmpeg renders MP4 output.
- `job_store.py` persists render jobs in SQLite for a single server and persistent local storage.

## Current workflows
1. Paste a YouTube URL to inspect public metadata.
2. Supply the actual source video file separately; the URL itself is not downloaded.
3. Transcribe the source and inspect heuristic clip suggestions.
4. Select a time range.
5. Use the persistent queue for vertical crop/encode, optional transcript subtitle burn-in, progress, cancellation, and download.
6. Download and verify the MP4 on Android.

## Known gaps
- Subtitle timing follows Whisper segment timestamps; word-level alignment and animated caption styling are not implemented.
- The AI does not understand visual scenes, joke timing, story arcs, or guaranteed virality.
- Automatic hook/title/description/thumbnail/hashtag generation is not a complete pipeline.
- Analysis and rendering now share the persistent queue; the worker processes one media job at a time. Physical process-kill recovery with a mounted persistent volume still needs deployment validation.
- The browser-local editor may exceed mobile memory limits.
- Physical Android end-to-end validation and a real abrupt process-restart test on persistent storage remain outstanding.

## Private-use operating rules
- Keep the server on localhost or a trusted private network/VPN.
- Do not expose the API publicly until access protection is implemented.
- Keep `data/` on persistent storage and back it up.
- Do not add multi-user accounts, multi-host infrastructure, or public SaaS complexity unless the owner changes the product scope.
- Keep secrets out of frontend code and Git.
- Only process video/audio the owner is authorized to edit.
