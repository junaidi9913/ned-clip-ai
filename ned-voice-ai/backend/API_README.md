# NED Voice API

Private REST API prototype for managing voice-reference recordings and generating WAV speech with the Indonesian Chatterbox fine-tune.

## Important before deployment

This API is source-integrated and its syntax/audio-input tests have passed in CI. **The model has not yet been proven to load or generate intelligible speech on a deployed host.** This is not yet a production-ready ElevenLabs replacement.

The model weights are several gigabytes. The model source may be available without a per-character API subscription, but inference still requires compute, storage, electricity, or hosting. Do not assume an always-on free GPU server exists.

## Run locally

Use Python 3.11. From this directory:

```bash
python -m venv .venv
# Activate the environment first.
pip install -r requirements.txt
export NED_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export NED_VOICE_DIR="./data/voices"
uvicorn api:app --host 127.0.0.1 --port 7860
```

The model loads lazily on the first generation. Set `NED_DEVICE=cuda` to require NVIDIA CUDA, `NED_DEVICE=cpu` to force CPU, or leave it as `auto`.

Keep the service on localhost or a private network. For remote access, use HTTPS through a private tunnel. Do not expose this personal cloning API publicly without authentication, rate limiting, and abuse controls.

## Authentication

Every `/v1/*` route requires:

```http
Authorization: Bearer YOUR_NED_API_TOKEN
```

Set `NED_API_TOKEN` as a server environment secret. Never put it in Git, an Android APK, or client-side JavaScript.

## Endpoints

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Process health; does not load the model |
| POST | `/v1/voices` | Create a profile from a WAV reference (1–30 seconds, max 20 MB) |
| GET | `/v1/voices` | List saved profiles |
| GET | `/v1/voices/{voice_id}` | Inspect a profile |
| DELETE | `/v1/voices/{voice_id}` | Delete a saved reference WAV |
| POST | `/v1/text-to-speech/{voice_id}` | Generate speech and return WAV |

## Create a voice profile

Use a WAV recording of your own voice:

```bash
curl -X POST http://127.0.0.1:7860/v1/voices \
  -H "Authorization: Bearer $NED_API_TOKEN" \
  -F "file=@voice-reference.wav"
```

Save the returned `voice_id`. The reference is stored under `NED_VOICE_DIR`; mount that directory on persistent private storage if profiles must survive restarts.

## Generate speech

```bash
curl -X POST http://127.0.0.1:7860/v1/text-to-speech/VOICE_ID \
  -H "Authorization: Bearer $NED_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text":"Halo, ini suara dari NED Voice AI."}' \
  --output speech.wav
```

The current API returns mono or model-native WAV output. The exact sample rate is determined by the loaded model.

## Current limitations

- This is a first API foundation, not a feature-complete ElevenLabs clone.
- Full emotion, prosody, voice settings, streaming, batch jobs, and complete SSML support are not implemented by the current adapter.
- The current API rejects a non-empty `style` field rather than pretending unsupported style controls work.
- Similarity to the user's voice, Indonesian intelligibility, latency, concurrency, and long-form stability need real inference tests.
- API profiles are stored as WAV files on the server. Back up and protect the volume; deleting a profile permanently deletes its reference.

## Existing Gradio interface

`app.py` is a separate experimental Gradio UI. It is not the REST API and is not automatically connected to the Android app. See [backend README](README.md).

## Privacy

Only clone your own voice or a voice for which you have explicit permission. Review the hosting provider's retention and access policies before uploading personal voice data.
