# NED Voice AI — Architecture

## Architecture

```text
Android browser (4 GB RAM)
  ├─ upload personal reference audio
  ├─ submit Indonesian narration text
  ├─ preview generated audio
  └─ download WAV / MP3
          |
          | HTTPS (authenticated endpoint; not implemented yet)
          v
Inference service (free tier only, when available)
  ├─ validates audio and text limits
  ├─ loads Indonesian voice-cloning model
  ├─ performs inference
  └─ returns generated audio
```

GitHub stores source code only. It is not an inference server and does not provide free GPU compute.

## Candidate inference engine

The community Chatterbox Indonesian project is the first candidate because it explicitly targets Indonesian TTS and zero-shot cloning. Its README reports a roughly 5.3 GB checkpoint and desktop-oriented dependencies. This makes a 4 GB Android device unsuitable for local inference and makes free CPU hosting uncertain.

Before integration, verify:
- exact model source and license;
- model/runtime dependency compatibility;
- peak RAM use on CPU;
- Indonesian pronunciation and speaker similarity;
- cold-start and generation latency;
- whether the selected free host permits the intended workload.

Do not assume Google Colab can be used as a permanent web-serving backend. Its free resources are dynamic, and its terms restrict hosting web services and deepfake-related activity on managed runtimes.

## Hosting decision

Preferred first experiment: a free CPU runtime that explicitly permits an interactive Gradio app and provides enough memory for the model. Hugging Face Spaces documents free CPU Basic hardware, but it sleeps when idle and has no GPU by default. A 5.3 GB model may still be too slow or memory-intensive on CPU. If the experiment fails, stop and report the result; do not enable paid hardware.

## Security

- Accept only audio the user owns or is authorized to clone.
- Limit upload size and duration.
- Validate MIME type and decode audio server-side.
- Do not expose model or host tokens in frontend code.
- Keep reference recordings and output files out of Git.
- Use private storage or temporary files with automatic cleanup.
- Add authentication before any public deployment.
- Do not expose an unauthenticated endpoint that can be abused to generate synthetic speech.

## Acceptance criteria

- [ ] Mobile interface works on Android browser.
- [ ] Upload accepts a supported audio file and shows its metadata.
- [ ] Text input validates length and rejects empty content.
- [ ] Backend model loads successfully on a zero-cost host.
- [ ] A user's own reference voice produces intelligible Indonesian speech.
- [ ] Generated audio can be previewed and downloaded.
- [ ] Errors are shown clearly; no fake/simulated successful output.
- [ ] Uploaded audio and generated files are deleted according to the privacy policy.
- [ ] No paid API, subscription, or paid compute is required for the tested workflow.
