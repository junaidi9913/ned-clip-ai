# NED Voice AI — Architecture and engine boundaries

## Preferred product direction

The current preferred route is **private server inference with Laras / Indonesian Pocket TTS**, while the Android phone acts as a client for voice-reference upload, narration entry, preview, and WAV download.

This is a deployment direction, not proof of a live server. A successful deployment, model load, and real speech generation still need to be demonstrated.

## Separate implementation paths

| Path | Location | Role | Current status |
|---|---|---|---|
| Laras server wrapper | `laras/` | Private mobile web UI and CPU-first TTS server | Source and tests exist; real host/inference not verified |
| Chatterbox REST API | `backend/api.py` | Authenticated voice-profile API and WAV synthesis | Source checks pass; model inference not verified |
| Chatterbox Gradio | `backend/app.py` | Experimental browser UI | Prototype only |
| Pocket TTS Android | `android/` | Native offline Android inference experiment | Android build passed in CI; physical synthesis not verified |

Do not connect or combine these engines without an explicit adapter and end-to-end tests. Their model formats, runtime assumptions, API contracts, and voice-conditioning implementations differ.

## Server path flow

```text
OPPO Android phone
  -> private HTTPS access (VPN / Tailscale)
  -> authenticated NED mobile web wrapper
  -> Laras service on private Docker network
  -> Indonesian Pocket TTS model
  -> generated WAV
  -> private preview and download
```

The phone does not run the server model in this path. GitHub stores source code; it does not provide inference compute.

## Private deployment and costs

The Laras model and source are open-source, but the inference host still consumes CPU/RAM, storage, electricity, and network. Free hosting is not guaranteed to be available, persistent, or fast. Do not select paid compute or upgrade an account without the owner's explicit approval.

See [Laras deployment guide](../laras/README.md) for the current server wrapper and its operational warnings.

## API security

- Require bearer-token authentication for the REST API.
- Keep tokens in environment variables or a secret manager, never in the APK or source.
- Bind personal endpoints to localhost or a private network.
- Use HTTPS for remote access.
- Add rate limits, request-size limits, and audit logging before any wider deployment.
- Store voice profiles and generated audio on protected persistent storage with explicit deletion.

## Voice privacy and consent

Only process the user's own voice or a voice for which they have explicit permission. Review the hosting provider's privacy, retention, backup, and deletion policies before uploading voice references. Never commit recordings, generated audio, model weights, or credentials to GitHub.

## Release acceptance

- [ ] Choose one engine as the deployed source of truth.
- [ ] Deploy to a private host and verify health checks.
- [ ] Load the model successfully within host memory.
- [ ] Upload a test WAV and create a profile.
- [ ] Generate a short Indonesian utterance and listen for intelligibility.
- [ ] Evaluate speaker similarity against the reference.
- [ ] Test long text, repeated requests, failure recovery, and cleanup.
- [ ] Verify private access from the OPPO phone.
- [ ] Only then integrate the selected endpoint into the Android client.
