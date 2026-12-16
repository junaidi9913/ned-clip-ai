# NED Clip AI & NED Voice AI

This repository contains two related but separate personal projects.

- **NED Clip AI** — video analysis, transcription, clipping, and rendering.
- **NED Voice AI** — Indonesian voice-reference TTS experiments, a private server path, and an Android offline proof of concept.

Both projects are under active development. A passing source-code or CI check does not prove deployment or successful real-world audio/video generation.

## Start here

| Project | Purpose | Main guide |
|---|---|---|
| NED Clip AI | Video clipping and processing | [Root setup and status](#ned-clip-ai) |
| NED Voice AI | Voice cloning and narration | [NED Voice AI overview](ned-voice-ai/README.md) |
| NED Voice API | Private REST API prototype | [API guide](ned-voice-ai/backend/API_README.md) |
| NED Voice server | CPU-first Laras/Pocket TTS deployment | [Laras deployment guide](ned-voice-ai/laras/README.md) |
| NED Voice Android | Native offline Android prototype | [Android architecture](ned-voice-ai/android/ARCHITECTURE.md) |
| Documentation | Plans, deployment, architecture | [Docs index](docs/README.md) |

## NED Clip AI

The single-owner video workflow supports:
- Public YouTube metadata inspection (not downloading YouTube videos).
- Uploading a separate video file that the owner is authorized to edit.
- Server-side speech transcription with faster-whisper.
- Transcript-based candidate timestamp suggestions.
- Persistent background jobs for analysis and vertical MP4 rendering.
- Progress monitoring, cancellation, and completed-file download.
- Experimental browser-based editing with FFmpeg WebAssembly.

### Run with Docker Compose

Requires Docker Engine and the Docker Compose plugin.

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f ned-clip-ai
```

By default, the service binds to `127.0.0.1:10000`. For access from a separate phone, use a private VPN or a firewall-restricted private route. Do not expose it directly to the public internet without authentication and access controls.

See [Private deployment](docs/PRIVATE_DEPLOYMENT.md).

### Persistent storage

Docker Compose creates:
- `ned_data` — database, uploads, analysis outputs, and rendered media.
- `ned_models` — cached model files.

Back up persistent volumes before upgrades. Do not run `docker compose down -v` unless you intentionally want to erase them.

### Known limitations

- A YouTube URL provides public metadata only; it does not provide the video file.
- Subtitle timing follows Whisper segments, not word-level alignment.
- Moment suggestions use transcript heuristics; visual scene understanding and reliable viral prediction are not implemented.
- The browser-only editor is experimental and may exceed Android memory limits.
- No physical Android end-to-end test or abrupt-restart test on a mounted persistent volume has been completed.

## Repository layout

```text
.
├── app.py, clip_ai.py, job_*.py, youtube_utils.py
├── web/                         # Browser UI and local editor
├── tests/                       # NED Clip AI tests
├── docs/                        # NED Clip AI documentation
├── ned-voice-ai/
│   ├── android/                  # Native Android offline prototype
│   ├── backend/                  # Gradio experiment and REST API prototype
│   ├── laras/                    # CPU-first private server wrapper
│   └── docs/                     # Voice project architecture
└── .github/workflows/            # CI and manual deployment workflows
```

## Security and privacy

- The repository source is public; do not commit secrets, access tokens, private recordings, generated media, databases, or model weights.
- Keep personal endpoints on localhost or a private network/VPN.
- Only process media you own or are authorized to use.
- Permission to edit a video does not automatically grant rights to third-party music or footage inside it.
- See the ignore rules in `.gitignore` and `.dockerignore`; these are safeguards, not a substitute for reviewing staged files before committing.

## Project documentation

See [docs/README.md](docs/README.md) for the document index and [ned-voice-ai/README.md](ned-voice-ai/README.md) for voice-engine status.
