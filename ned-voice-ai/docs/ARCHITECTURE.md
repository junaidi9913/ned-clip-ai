# NED Voice AI — Architecture

## Runtime flow

```text
Android browser (4 GB RAM)
  -> Gradio mobile web interface
  -> upload user's authorized voice reference + Indonesian text
  -> validation and explicit consent check
  -> CPU inference host (free tier only, if capable)
  -> Chatterbox Indonesian model
  -> generated WAV preview and download
```

GitHub stores source code; it is not an inference server and does not provide free GPU compute.

## Model integration

The model card for `grandhigh/Chatterbox-TTS-Indonesian` documents:
- Python 3.11+;
- loading the Chatterbox TTS pipeline;
- downloading `t3_cfg.safetensors` and loading it into `model.t3`;
- voice cloning by passing `audio_prompt_path` to `model.generate()`;
- Apache-2.0 license for the fine-tuned model.

The implementation in `backend/app.py` follows this documented loading and generation flow, selecting CPU rather than CUDA. That CPU path has not yet been validated on the target host.

## Zero-cost hosting reality

Hugging Face currently documents that Gradio/Docker Spaces on CPU Basic require an eligible PRO subscription for individuals or an organization plan; compute grants may be another route. Do not assume a free account can deploy this server. The model and dependencies are large. Even when compute access exists, a successful build is separate from successful inference. Never enable paid hardware automatically.

Google Colab is not treated as a persistent web server. Free resources are temporary and availability is dynamic.

## Security and privacy

- Require the user to affirm ownership or authorization for the reference voice.
- Validate decoded audio duration, sample rate, numeric content, and channel count; normalize integer PCM and stereo to mono.
- Delete the temporary reference WAV after each generation attempt.
- Limit text length and serialize generation to reduce CPU/RAM spikes.
- Do not put tokens or credentials in frontend code or Git.
- Do not commit voice recordings, generated audio, or model weights.
- Prefer a private hosted Space. A public unauthenticated cloning endpoint is not production-safe.
- Host-side temporary-file retention and deletion must be reviewed and tested before production use.
- Add authentication, rate limiting, and verified cleanup before public deployment.

## Acceptance criteria

- [x] Mobile-first Gradio interface source created.
- [x] Reference upload and text length validation implemented.
- [x] Audio normalization helper unit-tested for PCM scaling, stereo conversion, duration, NaN, and channel count.
- [x] Consent checkbox required before generation.
- [x] Lazy model loading and CPU selection implemented.
- [x] WAV output and preview wired in source.
- [ ] Python dependencies install successfully on selected free host.
- [ ] Model checkpoint loads successfully within free host memory.
- [ ] Voice cloning produces intelligible Indonesian speech from user's own reference.
- [ ] End-to-end generation latency is usable.
- [ ] Upload/output temporary-file cleanup is verified.
- [ ] Private hosting/authentication and rate limits are configured.
- [ ] MP3 export and persistent user-managed profiles (optional future work).


## Recommended engine pivot (December 2026)

The original Chatterbox backend is retained as a legacy experiment because its Indonesian checkpoint is multi-gigabyte and free hosting is not a reliable fit. The recommended deployment uses Laras / Pocket TTS Indonesian ONNX weights (about 160 MB), CPU inference, sentence chunking, Indonesian number normalization, and WAV output. See `../laras/README.md`.

The Laras wrapper is designed for a private single-user VM:
- FastAPI mobile interface with Basic authentication.
- Reference audio upload/browser recording, converted to mono 48 kHz WAV and persisted in a Docker volume.
- Internal Laras API call with an engine token; generated audio stored in a separate volume.
- Docker port binds only to localhost; Tailscale Serve supplies private HTTPS.
- Oracle Always Free is a possible host, not a guarantee. Current documented quota is 2 OCPU / 12 GB RAM total, with card verification, capacity limits, and idle reclamation caveats.

Acceptance still requires a real deployment, health checks, model load, upload test, and successful WAV generation from the user's own consented voice.
