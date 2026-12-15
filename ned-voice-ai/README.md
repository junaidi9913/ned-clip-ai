# NED Voice AI

A personal Indonesian voice-cloning and narration studio for Android. The target is local inference on the user's ARM64 phone, with no hosted inference API or per-generation charge.

## Current status — native engine integration in progress

The Android project now contains:
- A native Java Android application and NDK/CMake build configuration.
- PocketTTS.cpp C++ inference runtime with a JNI bridge.
- Pinned ONNX Runtime Android ARM64 dependency setup.
- An Indonesian ONNX model installer with SHA-256 verification.
- Private audio-reference import.
- A native synthesis adapter that streams model output into PCM16 WAV.
- A UI flow for model installation, reference import, plain-text/SSML generation, and playback.
- An initial SSML speech-direction layer: `<break>` inserts real silence into the output WAV and `<sub alias>` substitutes pronunciation text. Unsupported acoustic controls are surfaced as warnings.

**Important:** this is source-code integration, not proof that voice cloning works on the target phone yet. The latest native build must pass CI, then the model graphs must load and synthesize real Indonesian speech on a physical Android ARM64 device. No user voice has been uploaded or used in testing. Do not treat this app as production-ready yet.

## Target model

[Indonesian Pocket TTS by anak10thn](https://huggingface.co/anak10thn/pocket-tts-indonesian), using its 6-layer INT8 ONNX bundle. The public bundle is approximately 164 MB and includes the encoder, text conditioner, flow model, decoder, and tokenizer. The app downloads it on first setup and verifies the files using SHA-256 hashes before activation.

Model weights are licensed CC BY 4.0 and require attribution. The installer writes attribution information into the installed model directory. Code and model weights have separate licenses.

## Runtime design

- Native Android ARM64 inference using ONNX Runtime.
- PocketTTS.cpp C++17 runtime compiled with Android NDK and called through JNI.
- SentencePiece tokenizer and local ONNX graphs.
- Reference voice stored in app-private storage.
- Streaming PCM output written to mono 24 kHz PCM16 WAV.
- Two CPU threads by default, to be measured on the actual phone.
- No network calls during synthesis; first model download requires internet.

## Honest limitations

- Physical-device inference is not yet verified.
- 4 GB RAM fit, peak memory, speed, battery, heat, and speaker similarity are unmeasured.
- SSML `prosody`, `emphasis`, `say-as`, and `phoneme` are not acoustically implemented by the current PocketTTS model; they are preserved as text and reported as warnings. The parser does not pretend these tags change vocal performance.
- The parser and silence renderer are source-integrated but still require Android CI and physical-device validation.
- Batch processing, persistent resume/retry, ZIP export, and detailed audio quality checks remain future work.
- Initial installation requires about 160 MB of model data and extra working storage.
- Use only your own voice or a voice you have explicit permission to clone.

## Source layout

- `android/app/src/main/java/ai/ned/voice/` — Android UI, model installer, engine adapter, WAV writer, JNI wrapper.
- `android/app/src/main/cpp/` — JNI bridge and native build configuration.
- `android/vendor/PocketTTS.cpp/` — MIT-licensed native inference runtime and its license.
- `android/scripts/prepare_ned_voice_native.sh` — fetches the pinned ONNX Runtime ARM64 binary and matching headers.
- `android/ARCHITECTURE.md` — architecture and release acceptance gates.
- `backend/` and `laras/` — retained legacy server prototypes; they are not used by the native Android inference path.

## Build

CI prepares the pinned ONNX Runtime native dependency and runs the Android NDK/CMake build. Local prerequisites: JDK 17, Android SDK Platform 35, NDK 27.2.12479018, CMake 3.22.1, and Gradle 8.9.

Do not merge the feature branch into `main` until the physical-device voice-cloning and offline acceptance tests pass.
