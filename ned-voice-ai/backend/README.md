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
2. Create a new **private Gradio Space** if private Spaces are available on your account. Select free CPU Basic hardware; do not select paid hardware. Do not deploy a personal voice-cloning endpoint publicly without authentication and abuse controls.
3. Upload the contents of this folder (`app.py`, `requirements.txt`, and this README) to the Space root.
4. Wait for dependency installation and model loading. The first startup downloads model weights and can take a long time.
5. Open the Space URL on Android.

If you cannot create a private Space on the free tier, stop here rather than publishing your personal voice-cloning endpoint. Free CPU hardware is not guaranteed to have enough RAM or compute for this model. If it runs out of memory or times out, the app will report a failure. Do not upgrade to paid hardware unless you independently choose to.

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
- This app currently exports WAV only. MP3 export, persistent voice profiles, authentication, and automated file cleanup are not yet implemented.
- No audio is stored in GitHub by this application, but hosting providers may process temporary uploads. Review the host's current privacy and retention terms before uploading personal voice data.

## Consent and safety

Only use your own voice or a voice for which you have explicit permission. Do not impersonate people or use generated audio to deceive others.
