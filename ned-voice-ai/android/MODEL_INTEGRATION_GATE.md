# NED Voice AI — Android model integration gate

## Runtime foundation

- Android ABI target: `arm64-v8a`.
- ONNX Runtime Android: `com.microsoft.onnxruntime:onnxruntime-android:1.32.0`.
- `OnnxRuntimeProbe` verifies that the ONNX Runtime Java API and native library load on the device.
- This probe is not TTS inference and must not be presented as voice cloning.

## Indonesian model candidate

Candidate: Laras TTS / `anak10thn/pocket-tts-indonesian` 6-layer student model.

Published model card facts: approximately 438 MB model size, CPU-capable upstream implementation, Indonesian speech training, reference-voice conditioning. These facts do not prove Android NDK compatibility or fit in the target phone's available memory.

## Mandatory graph compatibility audit

Before writing a synthesizer, obtain the exact model bundle and inspect:

1. Every ONNX graph's input/output names, element types, ranks and dynamic dimensions.
2. Required custom operators and ONNX opset.
3. Tokenizer format and exact text normalization.
4. Reference WAV sample rate, channel count, crop/padding and feature extraction.
5. State/cache tensors required between autoregressive calls.
6. Mimi encoder/decoder streaming behavior and output PCM format.
7. Whether the ONNX Runtime Android AAR includes all required operators.
8. Peak memory while all graphs and intermediate tensors are resident.

Do not infer compatibility merely because both projects use Pocket TTS.

## Planned adapter boundary

`IndonesianPocketTtsEngine` may implement `VoiceEngine` only after the audit is complete. The adapter must:

- load a verified model manifest and SHA-256 hashes;
- reject incomplete or mismatched model packs;
- accept only a locally stored reference recording selected by the owner;
- normalize reference audio deterministically;
- run all inference on a background executor;
- support cancellation between synthesis chunks;
- emit validated mono PCM/WAV;
- release ONNX sessions and native memory on close;
- make no network calls during synthesis.

## Proof-of-concept acceptance

- ONNX runtime smoke test passes on physical ARM64 Android.
- All Indonesian graph sessions open successfully.
- One short Indonesian sentence is synthesized using the user's own reference recording.
- Output is intelligible and speaker similarity is evaluated against the reference.
- At least 10 sequential generations finish without crash or OOM.
- Airplane-mode test confirms offline inference.
- Peak memory, latency, temperature and battery use are recorded.

Until all gates pass, `EngineProvider.create()` must remain unavailable and Generate must remain disabled.


## Upstream compatibility findings (2026-12-15)

- Laras documents an Indonesian-first pipeline over Pocket TTS, including number normalization, sentence chunking, reference trimming and multi-take selection. Its published executable/container targets Linux; a Linux ARM64 build is not proof of Android/Bionic compatibility.
- The Indonesian model card recommends the 6-layer student (about 438 MB weights). Reported upstream CPU speed, WER and speaker-similarity metrics are not benchmarks for this app or the user's device.
- The community Pocket TTS Android engine demonstrates a JNI/ONNX Android implementation, but its documented language packs are English, German, Italian, Portuguese and Spanish. It is not an Indonesian-ready drop-in.
- ONNX Runtime's Android package supports Java/C/C++ inference, but the runtime library alone does not implement tokenizer, voice conditioning, text normalization, decoder state management or WAV generation.

## Porting sequence

1. Pin upstream source/model revisions and record SHA-256 checksums and separate code/model license obligations.
2. Inspect all Indonesian ONNX graph names, types, ranks, dynamic shapes, opsets, custom operators, tokenizer, reference conditioning, decoder state/cache and PCM post-processing.
3. Implement a minimal ARM64 Android proof of concept using Android-compatible ONNX Runtime native libraries and JNI/C++ or an Android-targeted Rust build. Never reuse the Linux binary.
4. Load each graph, log metadata, synthesize a fixed sentence from a permitted test reference, and validate finite/non-silent PCM, sample rate and duration.
5. Measure real peak memory, cold start, synthesis real-time factor, heat and battery on a physical 4 GB ARM64 phone. Model file size is not RAM usage.
6. Only after the proof passes, build private reference import/recording, sequential background batch processing, cancel/resume, WAV/ZIP export and UI enablement.

Initial model download needs internet and storage; inference is intended to work offline afterward. No hosted inference or per-generation API is part of the target architecture. Keep this work on the feature branch and do not merge into main before all gates pass.
