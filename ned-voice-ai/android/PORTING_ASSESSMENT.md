# NED Voice AI — Android Offline Port Assessment

Date: 2026-12-15

## Goal

Deliver a native Android APK that runs inference on-device, works offline after model installation, accepts only the user's own voice reference, and supports a sequential batch queue. Target device class: Android ARM64 with 4 GB RAM.

## Important status

This document is an engineering assessment, not a claim that Android inference is implemented. The current Laras integration in `ned-voice-ai/laras/` is a Docker/server deployment. It does not run inference on the phone. Do not package or describe that web wrapper as an offline Android app.

## Candidate A: port Laras native engine

Upstream: https://github.com/Urdemonlord/laras-tts

Observed upstream facts:
- Laras is a Rust + ONNX Runtime application with Indonesian normalization and voice-reference conditioning.
- Its published production distribution is a Linux Docker image for amd64 and arm64, not an Android APK.
- The upstream manual build lists Rust, Python and additional dependencies; its release binary is built for Linux/glibc. A Linux ARM64 container image is not an Android-compatible executable.
- The ONNX model bundle is roughly 160 MB on disk, but model size is not peak runtime RAM. Upstream benchmark reports around 1.6 GB peak RAM on a 2-vCPU / 3.7-GB Linux VM; this is not an Android benchmark.
- The upstream benchmark indicates quality trade-offs between one and multiple takes and known Indonesian consonant-cluster pronunciation weaknesses.

Required work:
1. Build a Rust Android target for `aarch64-linux-android` using Android NDK and a compatible ONNX Runtime Android library.
2. Replace Linux-only process, filesystem, audio conversion and deployment assumptions with Android-compatible equivalents.
3. Expose a stable JNI interface for model initialization, reference voice embedding/conditioning, synthesis, cancellation and progress.
4. Verify that the ONNX graphs and all required operators work on Android ARM64.
5. Measure peak PSS/RSS, startup time, synthesis real-time factor, thermal throttling and battery use on the actual 4-GB device.
6. Confirm the reference voice is consistently used for every batch item and never silently falls back to another voice.

Risk: high. Linux ARM64 support does not prove Android NDK compatibility. A 160-MB model download does not prove it fits comfortably in 4-GB RAM.

## Candidate B: evaluate an existing Android Pocket TTS engine

Candidate: https://github.com/The-unknown-Shadowman/PocketTTS-Android-Engine

The public project describes an Android ARM64 offline TTS engine with importable ONNX model packs and a WAV voice-reference import path. However, the public compatibility notes and sample benchmark surfaced during this assessment do not establish that an Indonesian model pack is available or that the app exposes a stable embeddable SDK for NED Voice AI.

Required checks before adopting:
1. Inspect license and redistribution terms for app code, model packs, and upstream model weights separately.
2. Confirm an Indonesian model pack exists and supports reference-voice cloning (not merely selecting a bundled voice).
3. Confirm the app exposes a reusable library/API or determine whether a fork is required.
4. Build and install on the target Android device.
5. Test with the user's own consented recording and Indonesian test sentences.
6. Measure memory, latency, audio quality and batch stability.

Risk: medium-to-high until Indonesian voice cloning and integration are proven.

## Decision gate

Do not select a candidate based only on repository descriptions. First verify Indonesian voice cloning on Android ARM64. If neither candidate passes, keep the current server path clearly labeled as remote-only and do not claim the 4-GB phone can run offline inference.

## Acceptance tests for an offline APK

- Installs on the target Android version and ARM64 ABI.
- Downloads/imports model once; subsequent synthesis works with airplane mode enabled.
- Allows one local reference recording owned by the user; no bundled or alternate speaker is selectable.
- Generates at least 10 sequential narration files without process crash or out-of-memory termination.
- Reports per-item progress, supports pause/cancel/retry, and preserves completed files after interruption.
- Exports WAV files and a ZIP archive.
- Stores reference audio and generated audio in app-private storage; provides an explicit delete action.
- No network calls during offline synthesis; verify with Android network inspection.
- Sustained memory and thermal tests pass on the target 4-GB device.

## Privacy and consent

The app is single-user and intended to clone only the device owner's own voice. Do not upload voice recordings or model artifacts to GitHub. Never commit API tokens, private recordings, or generated audio.

## Next implementation step

Inspect both upstream codebases and model licenses, then run a proof-of-concept Android build of the strongest candidate. Only after a real Indonesian voice-reference synthesis succeeds should the project proceed to APK UI and batch queue integration.


## Follow-up: PocketTTS Android Engine inspection (2026-12-15)

Candidate repository: https://github.com/The-unknown-Shadowman/PocketTTS-Android-Engine

Verified from its README and model-pack guide:
- It is a real Kotlin/JNI Android application and documents offline on-device synthesis on ARM64.
- It supports importing a WAV reference for voice cloning.
- Its published model packs are English, German, Italian, Portuguese and Spanish. **There is no Indonesian pack in its documented releases.**
- Its pack exporter is tied to a pinned upstream Pocket TTS source snapshot and currently documents only those five language configurations.
- The app source is MIT, but the Pocket TTS weights and ONNX derivatives have separate CC-BY-4.0 conditions; the original Kyutai model page is gated and requires acceptance of its conditions.
- It is therefore not a ready-made Indonesian solution and must not be adopted unchanged for NED Voice AI.

Updated decision:
- Do not bundle this third-party APK or advertise it as NED Voice AI.
- It may be used as an engineering reference for Android JNI, ONNX Runtime integration, model-pack import, and offline storage.
- The next proof-of-concept must test whether the Indonesian Pocket TTS weights used by Laras are graph-compatible with this Android JNI runtime. This requires inspecting the exact ONNX input/output names, tensor shapes, tokenizer, voice-conditioning path, and preprocessing. Similar model family names alone do not establish compatibility.
- If compatible, create a custom Indonesian model pack with full attribution to the Indonesian model author and preserve CC-BY-4.0 terms. If not compatible, port the Laras Rust/ONNX runtime through Android NDK or stop and report the blocker.
