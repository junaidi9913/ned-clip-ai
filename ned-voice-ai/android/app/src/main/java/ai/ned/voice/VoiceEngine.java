package ai.ned.voice;

import java.io.File;

/** Contract for a genuinely local voice-cloning engine. No implementation is wired yet. */
public interface VoiceEngine {
    EngineStatus status();
    void load(File modelDirectory) throws Exception;
    File synthesize(String text, File ownVoiceReference, SpeechStyle style, File outputDirectory) throws Exception;
    void cancel();
    void close();

    final class EngineStatus {
        public final boolean available;
        public final String message;
        public EngineStatus(boolean available, String message) {
            this.available = available;
            this.message = message;
        }
    }
}
