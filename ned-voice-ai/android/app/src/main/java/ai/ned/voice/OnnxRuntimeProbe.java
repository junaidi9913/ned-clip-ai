package ai.ned.voice;

import com.microsoft.onnxruntime.OrtEnvironment;

/**
 * Verifies that the ONNX Runtime Android AAR and its native ARM64 library load.
 * This is a runtime smoke test only; it does not load a TTS graph or synthesize audio.
 */
public final class OnnxRuntimeProbe {
    private OnnxRuntimeProbe() {}

    public static Result run() {
        try {
            OrtEnvironment environment = OrtEnvironment.getEnvironment();
            String version = OrtEnvironment.getVersion();
            environment.close();
            return new Result(true, "ONNX Runtime " + version + " berhasil dimuat. Model suara belum diuji.");
        } catch (Throwable error) {
            String message = error.getMessage() == null ? error.getClass().getSimpleName() : error.getMessage();
            return new Result(false, "ONNX Runtime gagal dimuat: " + message);
        }
    }

    public static final class Result {
        public final boolean loaded;
        public final String message;
        Result(boolean loaded, String message) {
            this.loaded = loaded;
            this.message = message;
        }
    }
}
