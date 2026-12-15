---
title: NED Voice AI
emoji: 🎙️
colorFrom: indigo
colorTo: purple
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
python_version: 3.11
pinned: false
---

# NED Voice AI — Indonesian voice cloning

This is the Gradio backend for NED Voice AI. It uses the Indonesian Chatterbox fine-tune and a user-supplied reference recording.

## Deploy to a free CPU Space

1. Create a Hugging Face account.
2. Decide the Space ID, for example `your-huggingface-username/ned-voice-ai`. The deployment workflow will create it as a private Gradio Space automatically (if your account permits private Spaces). It does not select paid hardware.
3. In GitHub, open repository **Settings → Secrets and variables → Actions** and add:
   - `HF_TOKEN`: a Hugging Face access token with write access to this Space.
   - `HF_SPACE`: the Space ID in `username/space-name` format.
4. Open **Actions → Deploy NED Voice AI to Hugging Face Space → Run workflow**. This creates the private Space if needed, then uploads only the backend folder to its root. The token is stored as a GitHub secret and is not committed to source.
5. Wait for dependency installation and model loading. The first startup downloads multi-gigabyte model weights and can take a long time.
6. Open the private Space URL on Android while signed in to the authorized Hugging Face account.

If you cannot create a private Space on the free tier, stop here rather than publishing your personal voice-cloning endpoint. Free CPU hardware is not guaranteed to have enough RAM or compute for this model. If it runs out of memory or times out, the app will report a failure. Do not upgrade to paid hardware unless you independently choose to.

## GitHub deployment workflow

The repository includes a manual deployment workflow at `.github/workflows/deploy-ned-voice-ai-space.yml`. It requires both repository secrets above and a Space that already exists. Do not run it before creating a private Space and configuring the secrets.

## Local run (for developers)

Python 3.11 is recommended.

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
python app.py
```

## Model

- Model: `grandhigh/Chatterbox-TTS-Indonesian`
- Model license: Apache-2.0 (see model card).
- Model weights are downloaded at runtime and are not committed to this repository.
- This app loads `t3_cfg.safetensors` into the Chatterbox T3 module after loading the base pipeline.

## Limitations

- CPU-only inference can be very slow.
- A free Space may sleep while idle and may not have enough memory.
- This app currently exports WAV only. MP3 export, persistent voice profiles, authentication, and automated cleanup is best-effort and has not yet been verified on the hosted service.
- No audio is stored in GitHub by this application, but hosting providers may process temporary uploads. Review the host's current privacy and retention terms before uploading personal voice data.

## Consent and safety

Only use your own voice or a voice for which you have explicit permission. Do not impersonate people or use generated audio to deceive others.
