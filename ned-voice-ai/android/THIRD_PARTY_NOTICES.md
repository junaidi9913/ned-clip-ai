# Third-party notices — NED Voice AI Android

- **PocketTTS.cpp native inference runtime** — MIT License. Source adapted from VolgaGerm/PocketTTS.cpp and the Android integration snapshot maintained by The-unknown-Shadowman/PocketTTS-Android-Engine. See `vendor/PocketTTS.cpp/LICENSE` and `vendor/PocketTTS-Android-Engine-LICENSE`.
- **Android JNI integration pattern** — MIT License. Upstream: https://github.com/The-unknown-Shadowman/PocketTTS-Android-Engine
- **ONNX Runtime Android** — MIT License. Version pinned to 1.20.0 for the current ARM64 native build. Downloaded at build time from Maven Central; not committed.
- **SentencePiece** — Apache License 2.0. Built as a static dependency through CMake FetchContent.
- **Pocket TTS Indonesian ONNX model** — CC BY 4.0. Model author: anak10thn. Source: https://huggingface.co/anak10thn/pocket-tts-indonesian
- **LEMAS speech data** — dataset and source recording rights remain with their respective owners. This app does not redistribute user recordings.

The model weights and the inference code have separate licenses. Retain attribution, license links, and a notice of model conversion/quantization when redistributing model packs. Only use voice references for which the app user has explicit permission.
