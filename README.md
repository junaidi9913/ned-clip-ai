# NED Clip AI

Mobile-first AI clip discovery project for Android.

## Current milestone
This branch provides YouTube public-metadata inspection, speech transcription, heuristic clip suggestions, and authorized-file vertical MP4 rendering.

### Available in the FastAPI backend
- Validates HTTPS YouTube watch, Shorts, embed, and youtu.be links.
- Reads public title, channel name, and thumbnail through YouTube oEmbed.
- Accepts a user-supplied video file (MP4, MOV, M4V, WEBM, MKV) after an explicit rights confirmation.
- Transcribes authorized uploads with faster-whisper and suggests timestamp windows using transcript heuristics.
- Burns synchronized subtitles from the transcript into the selected clip.
- Cuts a selected time range (maximum 180 seconds) and renders a vertical 9:16 MP4 using FFmpeg.
- The browser exposes an MP4 download link for saving to an Android device.

### Not implemented yet
- It does not fetch video bytes from a YouTube URL; the creator-provided/original video file must be uploaded.
- Candidate ranking is a lightweight transcript heuristic, not multimodal understanding or a prediction/guarantee of virality.
- The user must choose one suggested timestamp window before rendering.

## Authorized source policy
Only process source files that the user owns or is authorized to process. The user must have permission for editing/derivative clips and commercial use where relevant. A creator's permission to make clips does not automatically grant rights to third-party music or footage embedded in the video. This app does not bypass YouTube download restrictions; use an original file supplied by the creator or another permitted file source.

## Runtime requirements
The video-rendering endpoint requires a server with FFmpeg installed. The Dockerfile installs FFmpeg. Cloudflare Workers are only used for lightweight metadata APIs and cannot run this FFmpeg rendering pipeline. The static Pages site alone cannot render uploaded video.

## Local run
Use Python 3.11 and install dependencies:
```bash
pip install -r requirements.txt  # includes faster-whisper; first model run downloads the tiny model
uvicorn app:app --host 0.0.0.0 --port 10000
```
Open `http://localhost:10000`.

## Docker
```bash
docker build -t ned-clip-ai .
docker run --rm -p 10000:10000 ned-clip-ai
```

## Cloudflare
- Static frontend can be hosted on Cloudflare Pages.
- Cloudflare Worker can inspect public YouTube metadata.
- The FFmpeg upload/render API needs a separate compute host that supports FFmpeg, uploads, and long-running requests. Cloudflare Worker/Pages are not that renderer.
- The GitHub Actions Worker deployment workflow requires `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` repository secrets.

## Limits
- Upload max: 500 MB.
- Clip duration max: 180 seconds.
- A free hosting tier may not support large uploads or FFmpeg execution. These limits must be checked before choosing a public host.
- This is an early MVP, not a finished autonomous clipper. Real-world performance depends on the compute host, video size, audio quality, and first-time Whisper model download.
