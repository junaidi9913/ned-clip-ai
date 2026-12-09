# NED Clip AI — implementation notes

## Architecture
- One frontend source: `web/index.html`.
- One FastAPI backend: `app.py`.
- `youtube_utils.py` validates YouTube links and `clip_ai.py` ranks transcript windows.
- FFmpeg renders the selected clip; faster-whisper transcribes the uploaded authorized file.
- Cloudflare Pages may host only the static frontend. The FastAPI backend must run on a separate host that supports FFmpeg and long-running requests.

## Current flow
1. User pastes a YouTube URL; the app reads public metadata via oEmbed only.
2. User uploads the original video file that they own or are authorized to edit.
3. The backend extracts audio and transcribes it with faster-whisper.
4. Transcript heuristics suggest candidate time windows. The user selects one.
5. FFmpeg renders a vertical MP4 and burns synchronized transcript subtitles.
6. The browser exposes the MP4 for download.

## Not implemented
- Downloading video media from a YouTube URL.
- Visual/multimodal scene understanding or guaranteed viral prediction.
- Animated word-level subtitles, multi-clip batch export, background job queue, and persistent progress tracking.
- Google Drive integration.

## Reliability and security
- Never accept arbitrary user-supplied URLs for server-side fetching; the metadata endpoint constructs a fixed YouTube oEmbed URL after strict URL validation.
- Keep secrets out of frontend code and Git.
- Free hosts may sleep or enforce upload, memory, CPU, disk, and request-duration limits.
- The app requires explicit user confirmation of editing rights before processing.
