# NED Voice AI

NED Voice AI is a personal Indonesian voice-cloning and narration project. The goal is to create speech from a voice reference owned by the user, with a private API and a simple Android interface.

## Current project direction

The current preferred development path is **private server inference using Laras / Indonesian Pocket TTS**, with the Android phone acting as the client. This avoids trying to run a large neural speech model inside the OPPO Reno11 F 5G.

The repository also retains two separate experiments:
- `backend/` — Chatterbox Indonesian Gradio prototype and an authenticated REST API prototype. These are not yet integrated with the Android app.
- `android/` — native Pocket TTS ONNX proof of concept. It is not yet proven to generate intelligible Indonesian speech on the target phone.

Do not treat these paths as interchangeable or assume that a passing build proves voice quality.

## Status at a glance

| Component | Purpose | Status |
|---|---|---|
| `laras/` | Private CPU-first server wrapper around Laras TTS | Source and validation tests exist; real deployment and inference still need verification |
| `backend/api.py` | Authenticated voice-profile and WAV generation REST API using Chatterbox Indonesian | API source checks pass; model inference and quality are unverified |
| `backend/app.py` | Experimental Gradio interface for Chatterbox | Source prototype; hosting and inference are unverified |
| `android/` | Native Android Pocket TTS ONNX prototype | Android CI build passed on the latest recorded build; physical-device synthesis is unverified |

## Recommended reading

1. [Server deployment guide](laras/README.md) — preferred server path, private access, setup and operations.
2. [REST API guide](backend/API_README.md) — endpoints, authentication, and API usage.
3. [Android architecture](android/ARCHITECTURE.md) — native engine design and release acceptance tests.
4. [Model integration gate](android/MODEL_INTEGRATION_GATE.md) — requirements before enabling on-device generation.
5. [Project architecture](docs/ARCHITECTURE.md) — how the server and Android experiments relate.

## Important limitations

- No path has yet passed a real end-to-end voice-cloning quality test using the user's voice.
- Model weights may be free to download, but compute, hosting, storage, and network access are not guaranteed to be free.
- The Chatterbox REST API currently does not implement full ElevenLabs-style emotion, prosody, or SSML controls.
- The native Android engine has not yet passed physical-device model loading, intelligibility, similarity, memory, thermal, or offline tests.
- A successful CI build or unit test validates only the checks that actually ran.

## Privacy and safety

- Use only your own voice or a voice for which you have explicit permission.
- Keep reference recordings and generated audio out of GitHub.
- Store API tokens and passwords in environment variables or a secret manager, never in source code or APK assets.
- Keep personal endpoints private and authenticated. Review host retention policies before uploading voice recordings.
