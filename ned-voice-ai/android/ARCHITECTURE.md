# NED Voice AI — Native Android architecture

## Product target

A private Indonesian voice-cloning studio on ARM64 Android. The user imports a WAV reference recording, enters narration text, and exports a PCM16 WAV. The intended local inference path uses Pocket TTS ONNX; the preferred server path is documented separately in [Laras deployment](../laras/README.md).

## Current implementation

- Native Android application: Java, minSdk 26, target/compile SDK 35, ARM64-only.
- Native inference runtime: PocketTTS.cpp C++17 compiled through Android NDK/JNI.
- Runtime dependency: ONNX Runtime Android 1.20.0 ARM64, fetched by the pinned preparation script and checksum-verified.
- Tokenizer dependency: SentencePiece, built as a static native dependency.
- Model installation: downloads the Indonesian ONNX bundle over HTTPS into private app storage and verifies SHA-256 before activation.
- Voice import: Android document picker copies a selected audio file into app-private storage.
- Output: mono 24 kHz PCM16 WAV.
- SSML: `<break>` creates silence and `<sub alias>` substitutes spoken text. Unsupported acoustic controls are reported as warnings.

## Source map

- `app/src/main/java/ai/ned/voice/` — Android UI, model installer, engine adapter, SSML parser, WAV writer, JNI wrapper.
- `app/src/main/cpp/` — JNI bridge and CMake configuration.
- `vendor/PocketTTS.cpp/` — native inference runtime and upstream license.
- `scripts/prepare_ned_voice_native.sh` — downloads the pinned ONNX Runtime ARM64 library and headers.
- `MODEL_INTEGRATION_GATE.md` — model compatibility and release acceptance criteria.
- `PORTING_ASSESSMENT.md` — Android versus Linux/server deployment assessment.

## Build

The CI workflow prepares the pinned ONNX Runtime dependency and builds the debug APK.

Requirements for a local build:
- JDK 17
- Android SDK Platform 35
- Android NDK 27.2.12479018
- CMake 3.22.1
- Gradle 8.9

## Verified versus unverified

**Verified in source/CI**
- The Android source compiles in the recorded GitHub Actions run for the current native branch.
- JVM tests cover the SSML parser and WAV writer.
- The model installer includes required-file and checksum checks.

**Not yet verified**
- Loading every Indonesian model graph on a physical OPPO Reno11 F 5G.
- Producing intelligible Indonesian speech from a reference voice.
- Similarity to the user's own voice.
- Peak RAM, latency, heat, battery, and 10+ sequential generations.
- Successful airplane-mode inference after model installation.

A CI build is not proof of voice-cloning quality. Do not deliver a new APK as a working voice clone until the physical-device acceptance tests pass.

## Release acceptance

1. Build and JVM tests pass.
2. All model graphs load on physical ARM64 Android.
3. A permitted test reference generates non-silent, intelligible Indonesian speech.
4. The user's own reference is tested only after the test voice passes.
5. At least 10 sequential generations complete without crash or out-of-memory termination.
6. Record peak memory, latency, temperature, and battery impact.
7. Verify airplane-mode inference.
8. Keep user recordings and generated WAV files in private app storage with explicit delete controls.
