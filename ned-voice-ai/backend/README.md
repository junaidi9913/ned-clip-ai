---
title: NED Voice AI — Chatterbox experiment
emoji: 🎙️
colorFrom: indigo
colorTo: purple
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
python_version: 3.11
pinned: false
---

# NED Voice AI — Chatterbox experiment

This folder contains two distinct server prototypes:

- `app.py` — Gradio UI and Hugging Face Spaces entrypoint.
- `api.py` — separate authenticated FastAPI REST API for voice profiles and WAV synthesis.

They share audio validation and model-loading assumptions, but the Gradio deployment workflow uploads this folder with `app.py` as its entrypoint. The REST API requires a separate deployment command; see [API_README.md](API_README.md).

## Model

- Fine-tune: `grandhigh/Chatterbox-TTS-Indonesian`.
- Checkpoint: `t3_cfg.safetensors`.
- The model and base pipeline are downloaded at runtime; weights are not stored in this repository.
- The model card and checkpoint license must be reviewed before redistribution or commercial use.

## Local Gradio experiment

Python 3.11 is recommended.

```bash
python -m venv .venv
# Activate the environment first.
pip install -r requirements.txt
python app.py
```

## REST API

See [API_README.md](API_README.md) for:
- Bearer-token authentication.
- WAV voice-profile creation, listing, inspection, and deletion.
- Text-to-speech WAV generation.
- Private-network deployment guidance.

## Deployment and resource limits

The Gradio Space workflow is manual and requires configured GitHub Actions secrets. Do not run it until the destination Space is private and account eligibility has been confirmed. CPU-only inference may be very slow or exceed available memory. A successful source check does not prove model loading or speech generation.

Do not enable paid hosting or paid hardware without the owner's explicit decision.

## Privacy

Never commit voice recordings, generated audio, model weights, API tokens, passwords, or private environment files. Only clone a voice that belongs to you or for which you have explicit permission.
