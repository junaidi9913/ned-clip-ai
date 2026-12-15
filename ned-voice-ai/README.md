# NED Voice AI

Personal Indonesian voice-cloning and narration studio, designed for use from an Android phone.

## Current status

**Source implementation is in place; deployment and real inference are not yet verified.** The Gradio backend is implemented, but it has not yet been run against the full model or a hosted Space. Do not treat it as production-ready.

## Device and cost design

- Android phone (4 GB RAM): browser interface only.
- GitHub: source code and version history only; it does not run the AI model.
- Hugging Face Spaces: optional host only if the account has eligible Gradio compute (for example, an applicable PRO plan or compute grant). CPU Basic Gradio Spaces are not generally free to create/run for accounts without that eligibility.
- No paid API or paid hardware is configured by this project. Hosting eligibility is a separate account requirement.
- Free CPU capacity, cold-start time, and uptime are not guaranteed. If the free host cannot load or run the model, the application must report that honestly rather than silently using a paid service.

## Model

Candidate: [grandhigh/Chatterbox-TTS-Indonesian](https://huggingface.co/grandhigh/Chatterbox-TTS-Indonesian). Its model card documents Indonesian TTS and voice cloning from a reference audio prompt and lists Apache-2.0 for the fine-tuned model. The checkpoint files are multi-gigabyte. The model card recommends Python 3.11+ and GPU for best performance; CPU-only operation is an experiment, not a guarantee.

The upstream Chatterbox codebase is now archived/retired, so dependency and security maintenance are risks. Review the model and upstream licenses before redistribution.

## Implemented source

- `backend/app.py` — Gradio UI, consent gate, lazy model loading, voice-cloning generation, WAV output.
- `backend/audio_utils.py` — validated audio normalization for browser uploads and microphone recordings.
- `backend/test_audio_utils.py` — unit tests for PCM scaling, stereo conversion, invalid duration, invalid samples, and channel limits.
- `backend/requirements.txt` — Python dependencies for a CPU-first experiment.
- `backend/README.md` — Hugging Face Spaces deployment instructions.
- `docs/ARCHITECTURE.md` — design and acceptance criteria.
- `.gitignore` — excludes voice samples, model weights, and local artifacts.

## Deploying the backend

See [backend/README.md](backend/README.md). The GitHub deployment workflow can create a **private** Gradio Space and upload the backend, but Hugging Face currently requires eligible compute access for Gradio Spaces; do not assume CPU Basic is available on a free account. Never make a personal voice-cloning endpoint public without authentication and abuse controls.

## Current limitations

- The model has not yet been loaded or tested on a free CPU Space.
- A 4 GB Android phone cannot run this model locally.
- CPU inference may be too slow or exceed memory limits.
- Output is WAV only; MP3 export is not implemented.
- Persistent voice profiles are not implemented; no user recording should be committed to GitHub.
- App authentication, automatic deletion verification, and production abuse controls are not yet implemented.
- The actual application UI is the Gradio interface served by the backend; there is no separate frontend to configure.

## Privacy and consent

Only clone a voice you own or have explicit permission to use. Do not upload private voice samples to this GitHub repository. Hosting providers may temporarily process uploaded audio; review their privacy and retention policies before testing. Use a private Space and avoid sensitive recordings.

## Development branch

This work is isolated on `feature/ned-voice-ai-bootstrap` inside `junaidi9913/ned-clip-ai`. The NED Clip AI `main` branch has not been changed. A dedicated repository can be created later if the GitHub connection supports repository creation.
