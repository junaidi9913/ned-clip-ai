# Local AI Auto Editor (Beta)

## What this branch adds
- Standalone browser editor at `web/local-editor.html`.
- PWA manifest and app-shell service worker with a versioned cache so installed users receive updated editor files.
- Link from the existing app to the local editor.
- Local file processing: FFmpeg WebAssembly extracts audio; Transformers.js / Whisper transcribes speech; a transcript heuristic estimates word timing from the returned text and selects one segment; browser Canvas creates styled transparent subtitle cards; FFmpeg.wasm overlays those cards and renders a vertical MP4.
- Whisper is disposed immediately after transcription, before video rendering, to reduce overlapping model/encoder memory use on phones.
- Four subtitle looks: Viral Fast Cut, Cinematic, Funny Meme, and Knowledge.

## Important boundaries
- No NED backend server is used by the local editor.
- The browser needs internet access on first use to download JavaScript packages, FFmpeg WebAssembly core, and the Whisper model. Browser cache may retain assets; fully offline first-run is not promised.
- Video bytes are processed in browser memory and are not uploaded to the NED API by this page. Third-party package/model assets are downloaded from their respective CDNs/model host.
- Optional Visual Director uses Transformers.js CLIP zero-shot image classification on sampled frames and combines visual frame scores with transcript-window scores. It is still frame-level classification, not temporal video understanding; it cannot reliably infer story context, humor, motion, facial emotion, or viral potential. With the current Whisper browser model, transcript text is returned without exact word timestamps, so subtitle timing is estimated across the clip and is not word-accurate.
- Current output is one selected clip with original audio, vertical crop, and phrase-level graphic subtitles with highlighted final words. Context-aware sound effects, licensed music selection, scene-driven zoom, silence removal, and multi-clip montage are not implemented yet.
- Beta caps source files at 100 MB and duration at 10 minutes. Even smaller files can fail on low-memory phones.
- FFmpeg.wasm is slower than native FFmpeg; actual export time and stability depend heavily on the Android device and clip complexity. See the upstream [performance notes](https://github.com/ffmpegwasm/ffmpeg.wasm/blob/main/apps/website/docs/performance.md).
- Model load and transcription can be slow. Keep test clips short and use a modern Android Chromium browser.
- This is a prototype; do not claim production readiness until tested on target Android hardware.

## Run / host
Serve the `web` folder from a static HTTPS host. Open `local-editor.html` in a modern Chromium browser. PWA installation requires HTTPS (localhost is an exception).

## Manual test checklist
1. Open the editor in current Chrome on Android.
2. Choose a short MP4 with clear speech and confirm rights.
3. Test all four subtitle looks.
4. Confirm transcript generation, approximate subtitle timing, automatic selected range, subtitle overlay, and MP4 download. Word-level timestamps are not currently provided by the browser Whisper model.
5. Test a silent clip, unsupported codec, large file, and low-memory failure path.
6. Verify that no request is sent to the NED FastAPI endpoints from this page.


## FFmpeg worker loading

- The FFmpeg 0.12.10 wrapper's module worker is served from `web/vendor/ffmpeg-worker.js` on the same origin as the editor. This avoids trying to construct a browser Worker directly from a cross-origin CDN URL.
- The local worker imports its small protocol constants and error modules from the same directory. The FFmpeg core JavaScript and WebAssembly binary remain pinned to `@ffmpeg/core@0.12.6` and are fetched from unpkg as Blob URLs.
- CI serves the repository root so the browser smoke test can load the same-origin worker from `web/vendor/`.

The locally hosted worker is adapted from `@ffmpeg/ffmpeg` v0.12.10 and distributed under its MIT license; see `web/vendor/FFMPEG-WASM-LICENSE.txt`.
