# NED Voice AI — Native Android engine architecture

## Product target

A private Indonesian voice-cloning studio running inference locally on ARM64 Android. The user imports a reference recording of their own voice, enters narration text, and exports a PCM16 WAV. No cloud inference endpoint is part of the design.

## Current implementation

- Native Android app: Java, minSdk 26, target/compile SDK 35, ARM64-only.
- Native inference runtime: PocketTTS.cpp C++17 port compiled through Android NDK/JNI.
- Runtime dependency: pinned ONNX Runtime Android 1.20.0 ARM64 binary; fetched at build time and checksum-verified, not committed.
- Tokenizer dependency: SentencePiece, built as a static native dependency.
- Model installation: downloads the Indonesian ONNX bundle over HTTPS into private app storage and verifies SHA-256 for every file before activation.
- Synthesis adapter: validates model files, opens native sessions, warms up, streams float PCM chunks through JNI, and writes mono 24 kHz PCM16 WAV.
- Voice import: Android document picker copies a selected audio file into app-private storage.
- UI: explicit model installation, progress/cancel, voice import, plain-text or SSML input, synthesis, and playback of the last generated WAV.
- SSML parser: secure XML parsing with DOCTYPE/external entities disabled; plain text remains supported. `<break>` creates actual PCM silence in the WAV, and `<sub alias>` substitutes spoken text.
- Model attribution: installer writes CC BY 4.0 attribution metadata into the installed model directory.

## Model pack

Source: `anak10thn/pocket-tts-indonesian`, ONNX INT8 bundle. The pack contains:
- `flow_lm_main_int8.onnx`
- `flow_lm_flow_int8.onnx`
- `mimi_decoder_int8.onnx`
- `mimi_encoder.onnx`
- `text_conditioner.onnx`
- `tokenizer.model`
- `bos_before_voice.npy`, `bundle.json`, and `VALIDATION.txt`

The upstream bundle is approximately 164 MB. The installer pins expected byte sizes and SHA-256 hashes from the Laras model-download manifest. The model is CC BY 4.0; retain attribution and license link. Model size is not peak RAM.

## Native bridge contract

- `NativePocketTts`: Java wrapper for create/warmup/stream/cancel/destroy.
- `jni_bridge.cpp`: serializes synthesis and forwards float PCM chunks to a Java sink.
- `PocketTtsNativeEngine`: implements `VoiceEngine`, validates required files, initializes native runtime, and writes WAV output.
- `PcmWavWriter`: streams mono 24 kHz float PCM to little-endian PCM16 RIFF/WAV.
- Default model settings: INT8, temperature 0.3, EOS threshold -6.0 (recommended by the Indonesian model card), one flow step, two CPU threads, 180 ms sentence pause, 50 tokens per segment.

## Honest current limits

- The native runtime and app integration have been added to source, but CI compilation of the NDK/JNI target is still pending.
- The ONNX bundle has not yet been loaded by this app on a physical phone.
- No real Indonesian voice-cloning inference has yet been proven on the user's OPPO Android 16 / 4 GB device.
- Voice quality, speaker similarity, latency, thermal behavior, and peak memory remain unmeasured on the target device.
- SSML `break` and `sub alias` are implemented in source; parser unit tests cover pauses, alias replacement, unsupported controls, duration bounds, plain text, and XXE rejection.
- `prosody`, `emphasis`, `say-as`, and `phoneme` are parsed without dropping their text but are not acoustically realized by this model; the app reports warnings. Do not interpret them as working emotional acting controls.
- Semantic emotion, reliable pitch shaping, batch queue, resume, and ZIP export are not implemented yet.
- The first model install needs internet and roughly 160 MB of data/storage. Inference is designed to work offline afterward.
- The user's personal voice sample must remain private; use only a voice with explicit permission.

## Build

Requires JDK 17, Android SDK Platform 35, Android NDK 27.2.12479018, CMake 3.22.1, and Gradle 8.9. CI runs `scripts/prepare_ned_voice_native.sh` before `assembleDebug`.

## Acceptance gates before release

1. JVM SSML parser tests pass and CI builds the APK with native ARM64 library.
2. Install on a physical ARM64 Android phone and load all model graphs successfully.
3. Synthesize a known Indonesian test utterance from a permitted test voice; validate non-silent PCM, duration, 24 kHz sample rate, and intelligibility.
4. Import the user's own reference only after the test voice succeeds; verify similarity and consent.
5. Run 10+ sequential generations and record peak memory, latency, temperature, and battery.
6. Verify airplane-mode inference.
7. Add persistent batch processing, cancellation/resume, audio QC, and WAV/ZIP export.
8. Keep changes on the feature branch; do not merge to main until release gates pass.
