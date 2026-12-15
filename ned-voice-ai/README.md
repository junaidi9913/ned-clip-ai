# NED Voice AI

Personal Indonesian voice-cloning and narration studio, designed for use from an Android phone.

## Current status

**The recommended engine has changed to Laras (CPU-first Indonesian voice cloning).** A private mobile web wrapper, Docker Compose stack, setup scripts, and validation tests have been added. The previous Chatterbox backend remains as an experimental/legacy path. The new Laras stack has not yet been deployed to a real VM or tested end-to-end with your voice; do not treat it as production-ready yet.

## Device and cost design

- Android phone (4 GB RAM): browser interface only.
- GitHub: source code and version history only; it does not run the AI model.
- Recommended host: Oracle Cloud Always Free Ampere A1 (2 OCPU / 12 GB total account quota; actual VM allocation and region capacity vary). The app guide recommends 2 OCPU / 4 GB RAM. Card verification and idle reclamation caveats apply.
- No paid API or paid hardware is configured by this project. Hosting eligibility is a separate account requirement.
- Free CPU capacity, cold-start time, and uptime are not guaranteed. If the free host cannot load or run the model, the application must report that honestly rather than silently using a paid service.

## Model

Legacy candidate: [grandhigh/Chatterbox-TTS-Indonesian](https://huggingface.co/grandhigh/Chatterbox-TTS-Indonesian). The recommended engine is now [Laras](https://github.com/Urdemonlord/laras-tts), based on Pocket TTS Indonesian ONNX weights. Its model card documents Indonesian TTS and voice cloning from a reference audio prompt and lists Apache-2.0 for the fine-tuned model. The checkpoint files are multi-gigabyte. The model card recommends Python 3.11+ and GPU for best performance; CPU-only operation is an experiment, not a guarantee.

The upstream Chatterbox codebase is now archived/retired, so dependency and security maintenance are risks. Review the model and upstream licenses before redistribution.

## Implemented source

- `backend/app.py` — legacy Chatterbox Gradio experiment; not the recommended deployment path.
- `laras/` — recommended CPU-first stack: authenticated mobile web UI, voice upload/recording, FastAPI wrapper, Docker Compose engine, private Tailscale HTTPS setup, and deployment guide.
- `backend/audio_utils.py` — validated audio normalization for browser uploads and microphone recordings.
- `backend/test_audio_utils.py` — unit tests for PCM scaling, stereo conversion, invalid duration, invalid samples, and channel limits.
- `backend/requirements.txt` — Python dependencies for a CPU-first experiment.
- `backend/README.md` — Hugging Face Spaces deployment instructions.
- `docs/ARCHITECTURE.md` — design and acceptance criteria.
- `.gitignore` — excludes voice samples, model weights, and local artifacts.

## Deploying the backend

See [laras/README.md](laras/README.md) for the recommended Oracle Always Free + Tailscale private deployment. The Chatterbox Hugging Face Space workflow is retained only for the legacy experiment. Never make a personal voice-cloning endpoint public without authentication and abuse controls.

## Current limitations

- The Laras stack has not yet been deployed to a real VM or tested end-to-end with a personal voice recording.
- The Android phone remains a browser client; inference runs on the remote CPU VM.
- CPU inference may be too slow or exceed memory limits.
- Output is WAV only; MP3 export is not implemented.
- One persistent reference recording is stored in a Docker volume on the private VM; voice-profile management beyond one reference is not implemented.
- Basic login and private Tailscale access are implemented in source, but production deployment, automated backup/deletion verification, and real-world security testing remain outstanding.
- The actual application UI is the Gradio interface served by the backend; there is no separate frontend to configure.

## Privacy and consent

Only clone a voice you own or have explicit permission to use. Do not upload private voice samples to this GitHub repository. Hosting providers may temporarily process uploaded audio; review their privacy and retention policies before testing. Use a private Space and avoid sensitive recordings.

## Development branch

This work is isolated on `feature/ned-voice-ai-bootstrap` inside `junaidi9913/ned-clip-ai`. The NED Clip AI `main` branch has not been changed. A dedicated repository can be created later if the GitHub connection supports repository creation.


## Native Android project scaffold (new)

A first native Android project skeleton now exists under `android/`: Gradle project/module configuration, a Java launcher activity, a deliberately disabled Generate button, speech-style definitions, batch-item state model, local-engine interface, and an explicit unavailable-engine provider. ONNX Runtime Android is now included as the runtime foundation, with a diagnostic probe that verifies the native runtime can load; this does not yet load or execute a voice model. A GitHub Actions workflow attempts to assemble a debug APK from this scaffold.

This is **application scaffolding only**, not a working TTS engine. No model is bundled, no Android inference/JNI/ONNX implementation exists, and recording, synthesis, WAV/ZIP export, and actual batch execution are not implemented. The UI intentionally refuses to generate audio until a real engine is integrated. See [android/ARCHITECTURE.md](android/ARCHITECTURE.md).

## Native Android offline target (in progress)

The desired product direction is a native Android APK that performs synthesis locally, with one saved profile based only on the device owner's own voice, sequential batch generation, WAV export, and offline operation after model installation.

This is **not implemented yet**. The current `laras/` folder is a remote Docker/server web app and requires a host. It must not be described as an offline Android application.

An engineering assessment is maintained at [android/PORTING_ASSESSMENT.md](android/PORTING_ASSESSMENT.md). An existing community Pocket TTS Android engine demonstrates Kotlin/JNI + ONNX offline inference and reference-WAV import, but its documented model packs cover English, German, Italian, Portuguese and Spanish—not Indonesian. It is only a technical reference until Indonesian model compatibility is demonstrated.

No APK is ready to install. The next gate is a proof-of-concept that synthesizes Indonesian text using the user's own reference WAV on an ARM64 Android device, then measures memory and batch stability on the target 4-GB phone.
