# NED Clip AI — Personal Edition

NED Clip AI is a single-owner tool intended to be operated from an Android phone through a private web interface.

## What works in the current foundation
- Inspect public YouTube metadata (title, channel, thumbnail) from a link.
- Upload a separate video file that you own or have permission to edit.
- Transcribe speech with faster-whisper on the server.
- Suggest candidate timestamps using transcript-based heuristics.
- Queue audio extraction/transcription and vertical MP4 rendering in a persistent SQLite-backed worker queue.
- Monitor progress, request cancellation, recover job state after page reload, and download completed MP4 files.
- Burn timestamped Whisper transcript segments into the rendered MP4 when analysis is run first.
- Experiment with a browser-only editor using Whisper/FFmpeg WebAssembly.

## Important limitations
- A YouTube URL provides public metadata only. It does not provide the video file.
- Analysis and rendering both use the persistent queue. Results and media remain available until retention cleanup. A completed analysis can be reused for rendering without uploading the source a second time.
- Subtitle timing follows Whisper segment timestamps, not word-level alignment.
- Moment suggestions are transcript heuristics. Visual scene understanding, reliable joke detection, and viral prediction are not implemented.
- Automatic hook/title/description/thumbnail/hashtag generation is not yet a complete pipeline.
- The browser-only editor is experimental and may exceed Android memory limits.
- No physical Android end-to-end test or real abrupt-restart test on a mounted persistent volume has been completed.
- CI passing does not mean the app is deployed or proven on a physical phone.
- The private Docker Compose profile enables a single-owner password gate by default. Bare Python runs leave the gate disabled unless `NED_REQUIRE_AUTH=true` is configured with strong credentials.

## Run with Docker Compose
Requires Docker Engine and the Docker Compose plugin.

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f ned-clip-ai
```

The service binds to `127.0.0.1:10000` by default, so it is reachable only from the same host. This safe default does not automatically make the app accessible from a separate Android phone. For phone access, use a private VPN or a firewall-restricted private route; do not expose the API directly to the public internet without access protection.

See [Private deployment guide](docs/PRIVATE_DEPLOYMENT.md). Docker Compose requires a single-owner password and signing secret by default; unauthenticated public access is not the intended deployment mode.

## Storage
Docker Compose creates persistent named volumes:
- `ned_data`: SQLite job database, uploads, analysis outputs, and rendered MP4 files.
- `ned_models`: cached Hugging Face models.

Back up both volumes before upgrades or migration. Do not run `docker compose down -v` unless you intentionally want to erase these data and model volumes.

For a non-Docker Python run, the default database and job files are under `data/`; keep that directory on persistent storage.

## Resource limits
- Maximum source upload: 500 MB (the hosting/server ingress may impose a lower limit).
- Maximum source duration: 10 minutes.
- Maximum selected clip duration: 180 seconds.
- Queue capacity defaults to 5 active/pending media jobs.
- Free hosting does not guarantee always-on service or unlimited CPU, memory, or storage.

## Privacy and rights
This is designed for one owner, not as a public multi-user service. The GitHub repository is currently **public**, so its source code is visible; change repository visibility in GitHub settings if private source code is required. Keep the running API on localhost or a trusted private network/VPN. Only process video and audio you own or are authorized to edit and reuse; permission for a video does not automatically cover third-party music or footage inside it.
