package ai.ned.voice;

/** Thin JNI boundary to the local PocketTTS.cpp runtime. Calls must run off the UI thread. */
final class NativePocketTts implements AutoCloseable {
    static { System.loadLibrary("ned_voice_native"); }

    interface AudioSink { boolean onAudio(float[] samples); }

    private long handle;

    synchronized void create(String models, String voices, String tokenizer,
                             String precision, float temperature, float eosThreshold, int lsdSteps,
                             int threads, int sentencePauseMs, int maxTextTokens) {
        if (handle != 0) throw new IllegalStateException("Native engine already loaded");
        handle = nativeCreate(models, voices, tokenizer, precision, temperature, eosThreshold,
                lsdSteps, threads, sentencePauseMs, maxTextTokens);
        if (handle == 0) throw new IllegalStateException("Native Pocket TTS failed to load model sessions");
    }

    synchronized double warmup() {
        if (handle == 0) throw new IllegalStateException("Engine is not loaded");
        return nativeWarmup(handle);
    }

    boolean synthesize(String text, String voicePath, AudioSink sink) {
        final long current;
        synchronized (this) {
            if (handle == 0) throw new IllegalStateException("Engine is not loaded");
            current = handle;
        }
        return nativeSynthesize(current, text, voicePath, sink);
    }

    synchronized void stop() {
        if (handle != 0) nativeStop(handle);
    }

    @Override public synchronized void close() {
        if (handle != 0) {
            nativeDestroy(handle);
            handle = 0;
        }
    }

    private native long nativeCreate(String models, String voices, String tokenizer,
                                     String precision, float temperature, float eosThreshold, int lsdSteps,
                                     int threads, int sentencePauseMs, int maxTextTokens);
    private native double nativeWarmup(long handle);
    private native boolean nativeSynthesize(long handle, String text, String voicePath, AudioSink sink);
    private native void nativeStop(long handle);
    private native void nativeDestroy(long handle);
}
