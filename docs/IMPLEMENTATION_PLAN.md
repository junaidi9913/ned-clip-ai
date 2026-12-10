# NED Clip AI — current implementation

## Personal architecture
- One mobile-first frontend: `web/index.html`.
- One optional browser-local prototype: `web/local-editor.html`.
- One FastAPI backend: `app.py`.
- `youtube_utils.py` validates YouTube links and reads public oEmbed metadata only.
- `clip_ai.py` ranks transcript windows with explainable heuristic signals, nearby setup context, opening hooks/questions, reactions, sentence endings, and duplicate-overlap suppression.
- faster-whisper transcribes an uploaded, authorized source file.
- FFmpeg renders MP4 output.
- `job_store.py` persists both analysis and render jobs in SQLite for one server and persistent local storage.
- `docker-compose.yml` provides a local-only-by-default deployment with persistent job and model volumes.

## Current workflows
1. Paste a YouTube URL to inspect public metadata.
2. Supply the actual source video file separately; the URL itself is not downloaded.
3. Queue audio extraction and transcription.
4. Review transcript-based candidate moments, their reason labels, and select a time range.
5. Queue vertical crop/encode with optional transcript subtitle burn-in.
6. Monitor progress, cancel if needed, and download the MP4.
7. Verify the downloaded MP4 on a physical Android phone.

## Known gaps
- Candidate ranking is still transcript-only heuristics. It does not understand visual scenes, speaker identity, joke timing, story arcs, emotion, or guaranteed virality.
- The candidate score is an explainable suggestion signal, not a probability of going viral.
- Subtitle timing follows Whisper segment timestamps; word-level alignment and animated caption styling are not implemented.
- Automatic hook/title/description/thumbnail/hashtag generation is not a complete pipeline.
- The worker processes one media job at a time. Physical process-kill recovery with a mounted persistent volume still needs deployment validation.
- Whisper cancellation may be delayed until native inference returns.
- The browser-local editor may exceed mobile memory limits.
- Physical Android end-to-end validation and a real abrupt process-restart test on persistent storage remain outstanding.

## Private-use operating rules
- Keep the server on localhost or a trusted private network/VPN.
- Do not expose the API publicly until access protection is implemented.
- Keep job and model data on persistent storage and back them up.
- Do not add multi-user accounts, multi-host infrastructure, or public SaaS complexity unless the owner changes the product scope.
- Keep secrets out of frontend code and Git.
- Only process video/audio the owner is authorized to edit.
