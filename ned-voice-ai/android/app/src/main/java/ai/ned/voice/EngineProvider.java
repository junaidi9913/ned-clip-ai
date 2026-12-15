package ai.ned.voice;

/** Deliberately unavailable until an Indonesian on-device model passes Android proof-of-concept. */
public final class EngineProvider {
    private EngineProvider() {}
    public static VoiceEngine create() { return null; }
    public static String unavailableReason() {
        return "Belum ada engine voice-cloning Indonesia yang terverifikasi berjalan offline di Android ARM64.";
    }
}
