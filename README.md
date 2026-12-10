# NED Clip AI — Personal Edition

NED Clip AI is a private, single-owner tool intended for use by its owner from an Android phone.

## What works in the current foundation
- Inspect public YouTube metadata (title, channel, thumbnail) from a link.
- Upload a separate video file that you own or have permission to edit.
- Transcribe speech with faster-whisper on the server.
- Suggest candidate timestamps using transcript-based heuristics.
- Render a selected segment as a vertical MP4 with basic subtitles through the synchronous editor.
- Queue audio extraction and faster-whisper transcription with persistent progress, cancellation, and restart recovery.\n- Queue a vertical MP4 render, monitor progress, cancel it, and download the result.
- Experiment with a browser-only editor using Whisper/FFmpeg WebAssembly.

## Important limitations
- A YouTube URL provides metadata only. It does not provide the video file.
- Both analysis and rendering use the persistent SQLite-backed worker queue. Analysis results remain available from the job status endpoint until retention cleanup.\n- The persistent render queue can burn timestamped Whisper transcript segments into the vertical MP4 when analysis is run before rendering. Timing follows Whisper segment timestamps, not word-level alignment.
- Moment suggestions are transcript heuristics. Visual scene understanding, reliable joke detection, and viral prediction are not implemented.
- The browser-only editor is experimental and may exceed Android memory limits.
- No physical Android end-to-end test has been completed yet.
- Do not treat the current repository as a deployed app. A server must be started and persistent storage configured.

## Run on a private server
Requires Python 3.11 and FFmpeg.

```bash
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 10000
```

Open `http://127.0.0.1:10000` from the same device. For access from an Android phone on a private network, bind to the server's private interface and restrict access with a trusted private network/VPN. Do not expose the API directly to the public internet without adding access protection.

## Storage
The default database and job files are stored under `data/`. Keep this directory on persistent storage and back it up before upgrades. Docker deployments must mount a persistent writable volume at `/app/data`.

## Resource limits
- Maximum source upload: 500 MB (the hosting/server ingress may impose a lower limit).
- Maximum source duration: 10 minutes.
- Maximum selected clip duration: 180 seconds.
- Render queue default: up to 5 pending/active jobs.
- Free hosting does not guarantee always-on service or unlimited CPU, memory, or storage.

## Privacy and rights
This is designed for one private owner, not as a public multi-user service. Keep the repository and server private. Only process video and audio you own or are authorized to edit and reuse; permission for a video does not automatically cover third-party music or footage inside it.
