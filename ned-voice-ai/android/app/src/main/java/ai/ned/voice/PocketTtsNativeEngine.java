package ai.ned.voice;

import java.io.File;
import java.io.IOException;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Native Indonesian Pocket TTS adapter.
 * Requires a validated model pack in the app-private model directory.
 */
public final class PocketTtsNativeEngine implements VoiceEngine {
    private static final String[] REQUIRED_MODELS = {
            "mimi_encoder.onnx", "text_conditioner.onnx", "bos_before_voice.npy",
            "flow_lm_main_int8.onnx", "flow_lm_flow_int8.onnx",
            "mimi_decoder_int8.onnx", "tokenizer.model"
    };

    /**
     * Conservative CPU profile for OPPO Reno11 F 5G (Dimensity 7050).
     * Three intra-op workers provide a modest parallel budget without
     * occupying all eight CPU cores continuously. CPU is the verified
     * baseline; no unverified GPU delegate is enabled.
     */
    private static final int DEVICE_CPU_THREADS = 3;
    private static final float MODEL_TEMPERATURE = 0.3f;
    private static final float MODEL_EOS_THRESHOLD = -6.0f;
    private static final int MODEL_LSD_STEPS = 1;
    private static final int SENTENCE_PAUSE_MS = 180;
    private static final int MAX_TEXT_TOKENS = 50;

    private final File appFiles;
    private final File voicesDirectory;
    private NativePocketTts nativeEngine;
    private volatile boolean cancelled;
    private static final AtomicLong OUTPUT_SEQUENCE = new AtomicLong();

    public PocketTtsNativeEngine(File appFiles) {
        this.appFiles = appFiles;
        this.voicesDirectory = new File(appFiles, "voices");
    }

    @Override public synchronized EngineStatus status() {
        if (nativeEngine != null) return new EngineStatus(true, "Mesin native sudah dimuat.");
        return new EngineStatus(false, "Mesin native belum dimuat. Pasang model Indonesia terlebih dahulu.");
    }

    @Override public synchronized void load(File modelDirectory) throws Exception {
        close();
        if (modelDirectory == null || !modelDirectory.isDirectory()) {
            throw new IOException("Folder model tidak ditemukan.");
        }
        for (String name : REQUIRED_MODELS) {
            File model = new File(modelDirectory, name);
            if (!model.isFile() || model.length() < 1024) {
                throw new IOException("Berkas model hilang atau tidak lengkap: " + name);
            }
        }
        if (!voicesDirectory.exists() && !voicesDirectory.mkdirs()) {
            throw new IOException("Tidak dapat membuat folder suara privat.");
        }
        NativePocketTts candidate = new NativePocketTts();
        try {
            candidate.create(modelDirectory.getAbsolutePath(), voicesDirectory.getAbsolutePath(),
                    new File(modelDirectory, "tokenizer.model").getAbsolutePath(),
                    "int8", MODEL_TEMPERATURE, MODEL_EOS_THRESHOLD, MODEL_LSD_STEPS,
                    DEVICE_CPU_THREADS, SENTENCE_PAUSE_MS, MAX_TEXT_TOKENS);
            double warmupSeconds = candidate.warmup();
            if (!Double.isFinite(warmupSeconds) || warmupSeconds < 0) {
                throw new IOException("Native model warm-up gagal.");
            }
            nativeEngine = candidate;
        } catch (Throwable error) {
            candidate.close();
            throw error;
        }
    }

    @Override public File synthesize(String text, File ownVoiceReference,
                                     SpeechStyle style, File outputDirectory) throws Exception {
        if (text == null || text.trim().isEmpty()) throw new IllegalArgumentException("Naskah masih kosong.");
        if (ownVoiceReference == null || !ownVoiceReference.isFile()) {
            throw new IOException("Rekaman suara referensi tidak ditemukan.");
        }
        final NativePocketTts engine;
        synchronized (this) {
            if (nativeEngine == null) throw new IllegalStateException("Mesin belum dimuat.");
            engine = nativeEngine;
        }
        if (outputDirectory == null) throw new IOException("Folder keluaran tidak tersedia.");
        if (!outputDirectory.exists() && !outputDirectory.mkdirs()) {
            throw new IOException("Tidak dapat membuat folder keluaran.");
        }

        cancelled = false;
        // Prosody/emotion controls remain disabled until an acoustic implementation is validated.
        File output = new File(outputDirectory,
                String.format(Locale.US, "ned_voice_%d_%d.wav", System.currentTimeMillis(), OUTPUT_SEQUENCE.incrementAndGet()));
        try (PcmWavWriter writer = new PcmWavWriter(output)) {
            boolean ok = engine.synthesize(text.trim(), ownVoiceReference.getAbsolutePath(), writer::write);
            if (!ok || cancelled) {
                output.delete();
                throw new IOException(cancelled ? "Sintesis dibatalkan." : "Sintesis native gagal.");
            }
        } catch (Throwable error) {
            output.delete();
            throw error;
        }
        if (output.length() <= 44) {
            output.delete();
            throw new IOException("Mesin tidak menghasilkan audio yang valid.");
        }
        return output;
    }

    /** Synthesize SSML as ordered speech segments and exact PCM silence gaps. */
    public File synthesizeSsml(String ssml, File ownVoiceReference, File outputDirectory,
                               java.util.function.Consumer<String> warningSink) throws Exception {
        SsmlDocument document = SsmlDocument.parse(ssml);
        if (warningSink != null) for (String warning : document.warnings) warningSink.accept(warning);
        if (ownVoiceReference == null || !ownVoiceReference.isFile()) {
            throw new IOException("Rekaman suara referensi tidak ditemukan.");
        }
        final NativePocketTts engine;
        synchronized (this) {
            if (nativeEngine == null) throw new IllegalStateException("Mesin belum dimuat.");
            engine = nativeEngine;
        }
        if (outputDirectory == null) throw new IOException("Folder keluaran tidak tersedia.");
        if (!outputDirectory.exists() && !outputDirectory.mkdirs()) throw new IOException("Folder keluaran tidak dapat dibuat.");
        cancelled = false;
        File output = new File(outputDirectory, String.format(Locale.US, "ned_voice_%d_%d.wav",
                System.currentTimeMillis(), OUTPUT_SEQUENCE.incrementAndGet()));
        try (PcmWavWriter writer = new PcmWavWriter(output)) {
            for (SsmlDocument.Segment segment : document.segments) {
                if (cancelled) throw new IOException("Sintesis dibatalkan.");
                if (segment.pauseAfterMs > 0) {
                    if (!writer.writeSilence(segment.pauseAfterMs)) throw new IOException("Gagal menulis jeda audio.");
                } else if (segment.text != null && !segment.text.isEmpty()) {
                    boolean ok = engine.synthesize(segment.text, ownVoiceReference.getAbsolutePath(), writer::write);
                    if (!ok) throw new IOException("Sintesis segmen gagal: " + segment.text);
                }
            }
        } catch (Throwable error) {
            output.delete();
            throw error;
        }
        if (output.length() <= 44) { output.delete(); throw new IOException("Mesin tidak menghasilkan audio yang valid."); }
        return output;
    }

    @Override public void cancel() {
        cancelled = true;
        NativePocketTts engine;
        synchronized (this) { engine = nativeEngine; }
        if (engine != null) engine.stop();
    }

    @Override public synchronized void close() {
        if (nativeEngine != null) {
            nativeEngine.close();
            nativeEngine = null;
        }
    }
}
