# NED Voice AI — Native Android skeleton

## What this directory is

A native Android application scaffold (Java, Android Gradle Plugin 8.7.3, minSdk 26, target/compile SDK 35). It establishes the package, launcher activity, UI shell, style enum, batch-item state model, and a stable local-engine contract.

## What it is not

This is not a functioning voice-cloning app. It now includes the ONNX Runtime Android dependency and a runtime-load diagnostic, but contains no Indonesian model weights, JNI synthesis bridge, voice recording/import, audio synthesis, WAV encoding, ZIP export, or working batch processor. The Generate control is intentionally disabled. `EngineProvider.create()` returns null until a real Indonesian on-device engine has passed proof-of-concept. This prevents a mock from being mistaken for AI inference.

## Modules / responsibilities

- `MainActivity`: presentation only; never performs inference on the UI thread.
- `VoiceEngine`: contract for local model loading, own-reference synthesis, cancellation, and cleanup.
- `SpeechStyle`: requested narration delivery. Actual emotion control is model-dependent.
- `BatchItem`: queue state and output metadata. A future worker must process items sequentially and persist completion state.
- `EngineProvider`: explicit gate; currently reports that no verified local engine is available.

## Planned runtime flow

1. Import/record the device owner's own reference WAV into app-private storage.
2. Install a legally compatible Indonesian model pack into app-private model storage.
3. Validate ABI, model hashes, ONNX graph inputs/outputs, tokenizer and reference-conditioning path.
4. Initialize `VoiceEngine` on a background executor and measure peak memory.
5. Process one `BatchItem` at a time; preserve completed files after interruption; support cancellation/retry.
6. Validate generated PCM/WAV, then offer WAV and ZIP export via Android Storage Access Framework.
7. Repeat synthesis in airplane mode and confirm no network activity.

## Build

Use JDK 17, Android SDK Platform 35, Android Build Tools 35.x, and Gradle 8.9 or a compatible Gradle 8.x distribution:

```bash
gradle -p ned-voice-ai/android assembleDebug
```

The CI workflow uses the same project build. No Gradle wrapper is committed yet.

## Hard acceptance gates

- A genuine Indonesian reference-voice synthesis succeeds on ARM64 Android.
- App installs and runs on the user's Android 4-GB device.
- At least 10 sequential items finish without crash/OOM; memory, latency, battery and thermal behavior are recorded.
- Voice reference is private and only the user's own voice is used.
- Offline synthesis is verified with airplane mode and network inspection.
- WAV and ZIP export are validated with real generated audio.

Until those gates pass, do not call the app ready or claim that voice cloning works on the phone.
