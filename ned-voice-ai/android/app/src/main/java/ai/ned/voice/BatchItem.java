package ai.ned.voice;

import java.io.File;

/** One queued narration. Persist completed output paths so interrupted batches can resume later. */
public final class BatchItem {
    public enum State { PENDING, RUNNING, COMPLETED, FAILED, CANCELLED }
    public final String id;
    public final String text;
    public final SpeechStyle style;
    public State state = State.PENDING;
    public File output;
    public String error;

    public BatchItem(String id, String text, SpeechStyle style) {
        if (id == null || id.trim().isEmpty()) throw new IllegalArgumentException("id is required");
        if (text == null || text.trim().isEmpty()) throw new IllegalArgumentException("text is required");
        this.id = id; this.text = text.trim(); this.style = style == null ? SpeechStyle.NATURAL : style;
    }
}
