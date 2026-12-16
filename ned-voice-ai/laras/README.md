# NED Voice AI — CPU-first Indonesian engine

This is the recommended engine path for NED Voice AI. It uses the open-source Laras engine (Pocket TTS Indonesian ONNX weights) rather than the previous multi-gigabyte Chatterbox experiment.

## What the phone does

The Android phone is the client only: record/upload your own 10–15 second voice sample, write narration, generate, preview, and download WAV. Inference runs on the private server. No model is installed on the phone.

## Engine and limitations

- Engine image: `ghcr.io/urdemonlord/laras-tts:0.2.1` (CPU-first, ARM64 and AMD64).
- Indonesian ONNX model bundle: approximately 160 MB; the download script verifies SHA-256 hashes.
- Reference recording: 10–15 seconds recommended; the app stores a normalized WAV in a persistent Docker volume.
- Output: WAV, 24 kHz mono.
- Quick mode uses one take. Quality mode uses three takes for short requests; for long text split into sentences, the engine uses one take per sentence to keep CPU time manageable.
- Long text is chunked by the engine. The model still has known Indonesian consonant-cluster pronunciation weaknesses; test your own scripts before publishing.
- The upstream project's reported memory peak is around 1.6 GB on a 2-vCPU / 3.7-GB CPU VM. This is an upstream benchmark, not a benchmark of this deployment.

Upstream project: https://github.com/Urdemonlord/laras-tts  
Model attribution: Pocket TTS Indonesian by anak10thn, CC-BY-4.0: https://huggingface.co/anak10thn/pocket-tts-indonesian  
Engine code: MIT OR Apache-2.0. The model weights have separate CC-BY-4.0 terms; preserve attribution and license links if redistributing or using commercially. See upstream NOTICE.

## Recommended private host

Oracle Cloud Infrastructure Always Free currently lists up to 2 OCPUs and 12 GB RAM for Ampere A1, subject to account and capacity eligibility. For this engine, choose Ubuntu ARM64, 2 OCPUs, 4 GB RAM, and at least 50 GB boot volume. The upstream Laras image publishes ARM64 and AMD64 variants.

Important caveats:
- Oracle requires a valid payment card for identity verification; it says it does not charge unless you upgrade, but temporary authorization holds may occur.
- Always Free capacity is not guaranteed in every region. An "out of host capacity" error may require waiting.
- Oracle may reclaim idle A1 instances if CPU, network, and (for A1) memory utilization all remain below its idle thresholds for seven days. Availability is not a service-level guarantee.
- Do not upgrade to a paid account or select paid resources unless you independently decide to.
- A 4 GB VM is a starting configuration based on upstream measurements; monitor memory and logs.

Official docs: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm

## One-time setup on Ubuntu ARM64

1. Create the Ubuntu ARM64 VM with the resources above and add your SSH public key.
2. SSH into the VM from Android (for example, with an SSH client) or from a trusted computer.
3. Copy/clone this repository branch and enter this directory:

   ```bash
   git clone --branch feature/ned-voice-ai-bootstrap https://github.com/junaidi9913/ned-clip-ai.git
   cd ned-clip-ai/ned-voice-ai/laras
   ```

4. Run the guided installer:

   ```bash
   chmod +x install.sh tailscale-setup.sh
   ./install.sh
   ```

   It installs Docker Engine if needed using the official Docker convenience script, creates strong internal tokens, asks you to create a login password, downloads/verifies the model bundle, and starts the two containers. Keep the password private.

5. Enable private HTTPS access:

   ```bash
   ./tailscale-setup.sh
   ```

   Follow the Tailscale login URL. Then install Tailscale on your Android phone and sign in to the same Tailscale account. The server prints a private HTTPS `*.ts.net` address.

6. Open that HTTPS address on your phone. Log in with the username/password you created. Record your voice once, save it, write narration, and generate.

The app port is bound only to localhost on the VM. Tailscale Serve provides HTTPS only to devices in your tailnet; do not expose port 8088 publicly. The web app also requires HTTP Basic login as a second layer.

## Operations

From this directory:

- `docker compose ps` — service status.
- `docker compose logs -f laras web` — logs.
- `docker compose restart` — restart services.
- `docker compose down` — stop services without deleting saved voice/model volumes.
- `docker compose down -v` — permanently delete model, voice reference, cache, and generated audio volumes. Use only if you intentionally want to erase them.

Generated audio files older than 12 hours are cleaned during later generation requests. The saved reference recording remains in the private server volume until replaced or manually deleted.

## Privacy and security

- Keep the server private using Tailscale Serve; never use Tailscale Funnel for this personal voice endpoint.
- The web login password and internal engine token are stored in `.env`, which must not be committed or shared.
- The voice reference is stored in a Docker volume on the VM, not in GitHub.
- Only clone your own voice or a voice you have explicit permission to use.
- This is a single-user private installation, not a public multi-user service.
- Keep the VM and Docker images updated. Review Oracle and Tailscale account policies.

## Current verification status

The wrapper now validates the returned WAV container, sample rate, channel count, bit depth, duration, non-silence and clipping before exposing a download. Unit tests cover valid audio, silence, wrong format, clipping and truncated data. A separate GitHub Actions real-inference gate pulls the pinned Laras 0.2.1 image, downloads and verifies the upstream model bundle, starts the engine, checks authentication, synthesizes an Indonesian WAV using the upstream CC0 reference, validates the signal, checks the cache, and uploads the WAV plus a report as a short-lived artifact. This is a pipeline smoke test with a public CC0 voice, not proof of similarity to the owner's voice or subjective naturalness. The user's own 10–15 second WAV and listening review are still required before production approval.
