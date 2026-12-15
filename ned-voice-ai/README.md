# NED Voice AI

Personal voice-cloning and Indonesian narration studio, designed to be operated from an Android phone.

## Current status

**Phase 0 — foundation / prototype only.** The mobile web interface is a visual scaffold. Voice generation is not connected yet; do not treat this as a working voice-cloning service.

## Device constraints

The target device is Android with 4 GB RAM. It will only run the browser interface and upload/download audio. Model inference must run on a separate compute environment; running a multi-gigabyte voice model directly on this phone is not a realistic first target.

## Zero-cost strategy

- Keep source code and version history on GitHub.
- Build a lightweight, mobile-first web interface.
- Evaluate a free CPU cloud runtime first, using short test clips and strict resource limits.
- Treat free GPU access as optional and non-guaranteed. Do not depend on paid APIs, paid Spaces hardware, or a permanent free GPU.
- If a free runtime cannot run the Indonesian model reliably, report that limitation rather than silently routing audio to a paid service.

## Candidate model

Initial candidate: [Chatterbox TTS Indonesian](https://github.com/Muzhaka/Chatterbox-TTS-Indonesian), which describes Indonesian TTS and zero-shot voice cloning. Its model checkpoint is approximately 5.3 GB, so the runtime must be validated before integration. The upstream Chatterbox project is archived/retired; compatibility and maintenance risks must be tested.

## Planned capabilities

1. Upload a clean voice reference recording owned by the user.
2. Create and manage a private voice profile.
3. Enter Indonesian narration text.
4. Generate speech from the reference voice.
5. Preview and download WAV; MP3 export can be added after the audio pipeline is verified.
6. Delete the uploaded reference and generated files.

## Privacy and consent

Only clone a voice the user owns or has explicit permission to use. Reference recordings and generated audio must not be committed to GitHub. Do not store voice samples in public repositories, logs, or public demo assets.

## Repository layout

- `web/` — mobile-first prototype interface.
- `docs/ARCHITECTURE.md` — architecture, constraints, and acceptance criteria.

## Important

This project is currently being developed on a separate branch inside the existing `ned-clip-ai` repository so that the `main` branch and the NED Clip AI application remain unchanged. A dedicated `ned-voice-ai` repository should be created before production deployment.
