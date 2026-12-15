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
