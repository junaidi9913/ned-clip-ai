package ai.ned.voice;

/** Native library load smoke test; this does not prove a model can synthesize speech. */
public final class OnnxRuntimeProbe {
    private OnnxRuntimeProbe() {}
    public static Result run() {
        try {
            System.loadLibrary("ned_voice_native");
            return new Result(true, "Library native NED berhasil dimuat; model belum diuji.");
        } catch (Throwable error) {
            String message = error.getMessage() == null ? error.getClass().getSimpleName() : error.getMessage();
            return new Result(false, "Library native gagal dimuat: " + message);
        }
    }
    public static final class Result {
        public final boolean loaded;
        public final String message;
        Result(boolean loaded, String message) { this.loaded = loaded; this.message = message; }
    }
}
