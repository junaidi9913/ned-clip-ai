# NED Clip AI

A mobile-first web app for finding candidate moments in an authorized video file, adding subtitles, and exporting a vertical MP4.

## Current features
- Inspect public YouTube metadata (title, channel, thumbnail) from a video link.
- Upload an original video file supplied by its owner or otherwise authorized for editing.
- Transcribe speech with faster-whisper.
- Suggest timestamp windows using simple transcript heuristics.
- Select a suggestion or enter timestamps manually.
- Render a 9:16 MP4 with subtitles and download it to an Android device.

## Important limitations
- A YouTube link is used for metadata inspection only. The app does not download video bytes from YouTube.
- The original/authorized video file must be uploaded separately.
- Moment suggestions are transcript heuristics. The app does not yet understand the visual scene, identify jokes from images, or predict virality.
- Subtitle rendering is basic synchronized text, not animated word-by-word karaoke captions.
- The user must select the suggested moment; fully automatic multi-clip batch export is not implemented.

## Optional Gemini video analysis

Gemini multimodal analysis is optional and runs on the FastAPI server. It can inspect visual/audio context and return timestamped clip candidates alongside the existing Whisper transcript workflow. The API key must never be placed in frontend JavaScript or committed to the repository.

Configure these server environment variables:
- `GEMINI_API_KEY`: API key created in [Google AI Studio](https://aistudio.google.com/apikey).
- `GEMINI_MODEL`: optional model override; default is `gemini-2.5-flash`.

After setting the key and redeploying the backend, users can upload an authorized source video and choose **ANALISIS VISUAL + KONTEKS (GEMINI)**. Gemini analysis uses provider quota and may incur charges depending on the account and model. It is not an unlimited-free service. Uploaded video is sent to Google for analysis; users should only submit media they are authorized to share with that provider. The backend attempts to delete the temporary Gemini file after processing.

The YouTube URL field remains metadata-only; Gemini integration does not bypass YouTube access or media rights restrictions.

## Run locally
Requires Python 3.11 and FFmpeg.
```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 10000
```
Open `http://localhost:10000`. The first transcription may download the Whisper model, so it can take longer.

## Docker deployment
The Dockerfile installs FFmpeg and Python dependencies. Deploy the Docker service using `render.yaml` or another host that supports long-running Python processes, FFmpeg, file uploads, and sufficient memory/disk.

## Cloudflare Pages
The single frontend source is `web/index.html`. It can be deployed as a static Cloudflare Pages site with:
- Build command: leave empty
- Build output directory: `web`

Set the app's **Alamat API server** to the HTTPS URL of the deployed FastAPI backend. The static Pages site alone cannot transcribe or render videos.

## Limits and rights
- Maximum upload size: 500 MB (the selected hosting provider may impose a lower limit).
- Maximum clip duration: 180 seconds.
- Only process video you own or have permission to edit and reuse. Permission for the video does not automatically cover third-party music or footage inside it.
- Free hosting may sleep, limit memory, or reject large uploads. No unlimited free compute is promised.

### Automated rendering check

The GitHub Actions validation workflow installs FFmpeg and creates a short synthetic video to verify vertical MP4 rendering with burned-in subtitles through the API.

## Local AI Auto Editor (beta)

A no-backend browser prototype is available at [web/local-editor.html](web/local-editor.html). It uses FFmpeg.wasm for local media processing and Transformers.js with Whisper for local speech transcription, then automatically chooses one transcript-based segment, creates styled phrase subtitle overlays in the browser, and exports a vertical MP4. Open the static site over HTTPS in a modern Chromium browser on Android.

The editor disposes the Whisper model after transcription to reduce memory pressure during rendering. Its service worker uses a versioned cache so a new deployment does not keep serving an older editor file.

This is an early prototype, not the production-ready editor yet. Initial package/model downloads require internet; large models and video processing may exceed mobile memory. Moment selection is transcript-based (not visual understanding), and context-aware SFX/music, scene-driven zoom, silence removal, and multi-clip montage are not implemented. See [docs/LOCAL_AI_EDITOR.md](docs/LOCAL_AI_EDITOR.md).
