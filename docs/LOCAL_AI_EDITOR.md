# Local AI Auto Editor (Beta)

## What this branch adds
- A standalone browser editor at `web/local-editor.html`.
- A PWA manifest and minimal app-shell service worker.
- A link from the existing app to the local editor.
- Local file processing: video is read in the browser, audio is extracted with FFmpeg.wasm, speech is transcribed with Transformers.js / Whisper, a transcript heuristic selects one segment, and FFmpeg.wasm renders a vertical MP4 with burned-in subtitles.

## Important boundaries
- No NED backend server is used by the local editor.
- The browser still needs internet access the first time to download JavaScript packages, FFmpeg WebAssembly core, and the Whisper model. Browser cache may retain assets, but reliable fully-offline first-run is not promised.
- Video bytes are processed in browser memory and are not uploaded to the NED API by this page.
- Current AI selection uses transcript heuristics, not visual scene understanding. It cannot reliably identify facial expressions, visual jokes, action, or scene context.
- Current output is one selected clip, original audio, vertical crop, and phrase-level subtitles. It does not yet automatically add context-aware sound effects, licensed music, multi-shot visual zoom decisions, or a full multi-clip montage.
- Mobile browser memory is limited. The beta caps source files at 180 MB; even smaller files can fail on lower-memory phones. Keep test clips short.
- The first model load may take a while and use substantial storage/network data.
- This is a prototype and must be tested on the target Android phone before claiming production readiness.

## Run / host
Serve the `web` folder from any static HTTPS host, or run a local static web server on the device/network. Open `local-editor.html` in a modern Chromium-based browser. Install to home screen when offered. PWA installation requires HTTPS (localhost is an exception).

## Manual test checklist
1. Open the editor in current Chrome on Android.
2. Choose a short MP4 with clear speech and confirm rights.
3. Select each editing preset in separate runs.
4. Confirm transcript, automatic selected timestamps, subtitle rendering, and MP4 download.
5. Test a silent clip, unsupported codec, large file, and low-memory failure path.
6. Verify that no request is sent to the NED FastAPI endpoints from this page.
