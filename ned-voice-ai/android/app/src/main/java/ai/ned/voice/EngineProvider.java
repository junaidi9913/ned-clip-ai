package ai.ned.voice;

import java.io.File;

/** Creates the native adapter; a verified Indonesian model pack is still required. */
public final class EngineProvider {
    private EngineProvider() {}

    public static VoiceEngine create(File appFilesDirectory) {
        if (appFilesDirectory == null) throw new IllegalArgumentException("App files directory is required");
        return new PocketTtsNativeEngine(appFilesDirectory);
    }

    public static String unavailableReason() {
        return "Mesin native sudah disiapkan, tetapi voice cloning belum dapat dijalankan sampai paket model ONNX Indonesia yang cocok dipasang dan diuji.";
    }
}
