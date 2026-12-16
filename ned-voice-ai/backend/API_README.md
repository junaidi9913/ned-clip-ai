# NED Voice AI Backend

Personal Indonesian voice-cloning studio and private REST API.

## Current engine

The current Indonesian engine adapter uses **Chatterbox-TTS-Indonesian**
(`grandhigh/Chatterbox-TTS-Indonesian`) with a reference WAV. Its model card
documents Indonesian fine-tuning and reference-audio voice prompting under
Apache-2.0. The weights are several gigabytes and the model card recommends a
CUDA GPU for best performance.

This is a self-hosted project, not a free always-on cloud service. The source
and model are available without an API subscription, but running the model
requires suitable compute, storage, and electricity or hosting. Free notebook
sessions may be temporary and can disconnect. Do not upload a personal voice
until you have reviewed the host's privacy and retention policies.

## REST API

Run on a machine with Python 3.11 and the backend dependencies installed:

```bash
pip install -r requirements.txt
export NED_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export NED_VOICE_DIR="./data/voices"
uvicorn api:app --host 0.0.0.0 --port 7860
```

The model loads lazily on the first generation. Set `NED_DEVICE=cuda` to
require NVIDIA CUDA, `NED_DEVICE=cpu` for CPU, or leave it as `auto`.

All `/v1/*` endpoints require `Authorization: Bearer <NED_API_TOKEN>`.
Keep the API on localhost or a private network. Use HTTPS and a private tunnel
if accessing it remotely; never expose it publicly without authentication and
rate limiting.

### Create a voice profile

Upload your own WAV recording (1-30 seconds, mono or stereo, max 20 MB):

```bash
curl -X POST http://127.0.0.1:7860/v1/voices \
  -H "Authorization: Bearer $NED_API_TOKEN" \
  -F "file=@voice-reference.wav"
```

Save the returned `voice_id`. The WAV is stored in `NED_VOICE_DIR`, so mount
that directory on persistent storage if profiles should survive restarts.

### Generate speech

```bash
curl -X POST http://127.0.0.1:7860/v1/text-to-speech/VOICE_ID \
  -H "Authorization: Bearer $NED_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text":"Halo, ini suara dari NED Voice AI."}' \
  --output speech.wav
```

### Manage profile

- `GET /v1/voices/{voice_id}` — profile status and audio metadata.
- `DELETE /v1/voices/{voice_id}` — permanently delete the stored reference WAV.
- `GET /health` — basic process health (does not load the model).

## Compatibility and honest limitations

- The API currently provides voice creation, retrieval, deletion, and WAV
  generation. It is a first API foundation, not a feature-complete ElevenLabs
  clone.
- The current Chatterbox Indonesian adapter does not yet implement the full
  style/emotion/SSML controls of ElevenLabs. The API rejects unsupported style
  instructions instead of silently pretending they work.
- Model quality, similarity to a specific user's voice, CPU feasibility,
  concurrency, latency, and long-form stability must be tested before release.
- Do not commit voice samples, generated WAVs, model weights, or API tokens.
- Only clone your own voice or voices for which you have explicit permission.

## Existing Gradio studio

`app.py` remains the experimental Gradio UI. The new `api.py` is a separate
REST service so the Android app can later call a stable API contract.
