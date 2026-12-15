package ai.ned.voice;

import android.app.Activity;
import android.content.Intent;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Bundle;
import android.graphics.Typeface;
import android.view.ViewGroup;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/** Native offline voice studio. Model install and synthesis run off the UI thread. */
public final class MainActivity extends Activity {
    private static final int REQUEST_VOICE = 4102;
    private static final int REQUEST_EXPORT = 4103;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final AtomicBoolean installCancelled = new AtomicBoolean(false);

    private TextView status;
    private TextView progressText;
    private EditText script;
    private Button installButton;
    private Button voiceButton;
    private Button generateButton;
    private Button cancelButton;
    private Button playButton;
    private Button exportButton;
    private ProgressBar progress;
    private PocketTtsNativeEngine engine;
    private File voiceReference;
    private File lastOutput;
    private MediaPlayer player;
    private boolean modelReady;

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    private TextView label(String value, int size) {
        TextView v = new TextView(this);
        v.setText(value);
        v.setTextSize(size);
        v.setTextColor(0xFF18212F);
        return v;
    }

    private void gap(LinearLayout root, int height) {
        TextView v = new TextView(this);
        v.setHeight(dp(height));
        root.addView(v);
    }

    private Button button(String text) {
        Button b = new Button(this);
        b.setText(text);
        return b;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFFF5F7FA);
        getWindow().setNavigationBarColor(0xFFF5F7FA);
        getWindow().getDecorView().setSystemUiVisibility(0x00002000 | 0x00000010);

        engine = new PocketTtsNativeEngine(getFilesDir());
        buildUi();
        restoreVoiceReference();
        loadExistingModel();
    }

    private void buildUi() {
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(28), dp(20), dp(28));
        root.setBackgroundColor(0xFFF5F7FA);
        scroll.addView(root);
        setContentView(scroll);

        TextView title = label("NED Voice AI", 28);
        title.setTypeface(null, Typeface.BOLD);
        root.addView(title);
        TextView subtitle = label("Offline voice cloning · Indonesian", 14);
        subtitle.setTextColor(0xFF64748B);
        root.addView(subtitle);
        gap(root, 18);

        status = label("MESIN BELUM DIMUAT", 14);
        status.setTypeface(null, Typeface.BOLD);
        status.setTextColor(0xFFB45309);
        root.addView(status);
        TextView disclaimer = label(
                "Model dijalankan di perangkat. Unduhan model pertama membutuhkan internet sekitar 160 MB; setelah terpasang, inferensi dirancang berjalan offline.",
                13);
        disclaimer.setTextColor(0xFF475569);
        root.addView(disclaimer);
        gap(root, 12);

        installButton = button("Unduh & pasang model Indonesia (±160 MB)");
        installButton.setOnClickListener(v -> installModel());
        root.addView(installButton);

        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(1000);
        root.addView(progress, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(8)));
        progressText = label("Model belum terpasang.", 12);
        progressText.setTextColor(0xFF64748B);
        root.addView(progressText);
        cancelButton = button("Batalkan proses");
        cancelButton.setEnabled(false);
        cancelButton.setOnClickListener(v -> cancelCurrentWork());
        root.addView(cancelButton);
        gap(root, 18);

        TextView voiceTitle = label("1. Suara referensi milik sendiri", 17);
        voiceTitle.setTypeface(null, Typeface.BOLD);
        root.addView(voiceTitle);
        TextView voiceInfo = label(
                "Pilih rekaman bersih tanpa musik atau gema. Disarankan 10–15 detik; WAV, MP3, atau FLAC.",
                13);
        voiceInfo.setTextColor(0xFF64748B);
        root.addView(voiceInfo);
        voiceButton = button("Pilih rekaman suara");
        voiceButton.setOnClickListener(v -> chooseVoice());
        root.addView(voiceButton);
        gap(root, 16);

        TextView scriptTitle = label("2. Naskah narasi", 17);
        scriptTitle.setTypeface(null, Typeface.BOLD);
        root.addView(scriptTitle);
        script = new EditText(this);
        script.setHint("Tulis teks biasa atau SSML <speak>...</speak> di sini...");
        script.setMinLines(5);
        script.setGravity(0x00800003 | 0x00000010);
        root.addView(script, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        gap(root, 12);

        generateButton = button("Buat suara WAV");
        generateButton.setEnabled(false);
        generateButton.setOnClickListener(v -> generate());
        root.addView(generateButton);
        playButton = button("Putar hasil terakhir");
        playButton.setEnabled(false);
        playButton.setOnClickListener(v -> playLastOutput());
        root.addView(playButton);
        exportButton = button("Simpan WAV ke perangkat");
        exportButton.setEnabled(false);
        exportButton.setOnClickListener(v -> exportLastOutput());
        root.addView(exportButton);
        gap(root, 14);

        TextView note = label(
                "SSML: tag break menghasilkan jeda nyata; tag sub alias mengganti pengucapan. Tag prosody, emphasis, say-as, dan phoneme belum didukung secara akustik oleh model saat ini dan akan diberi peringatan. Gunakan hanya suara sendiri atau suara dengan izin.",
                12);
        note.setTextColor(0xFF64748B);
        root.addView(note);
    }

    private void restoreVoiceReference() {
        File directory = new File(getFilesDir(), "voices");
        String[] names = {"my_voice_reference.wav", "my_voice_reference.mp3", "my_voice_reference.flac"};
        for (String name : names) {
            File candidate = new File(directory, name);
            if (candidate.isFile() && candidate.length() > 1024) {
                voiceReference = candidate;
                voiceButton.setText("Suara referensi tersimpan ✓");
                break;
            }
        }
        refreshGenerateButton();
    }

    private void loadExistingModel() {
        File models = new File(getFilesDir(), "models");
        if (!models.isDirectory()) return;
        setBusy(true, "Memuat model lokal...");
        worker.execute(() -> {
            try {
                engine.load(models);
                runOnUiThread(() -> {
                    modelReady = true;
                    setBusy(false, "Model Indonesia berhasil dimuat. Impor suara referensi untuk mulai.");
                    refreshGenerateButton();
                });
            } catch (Throwable error) {
                runOnUiThread(() -> setBusy(false, "Model belum siap: " + safeMessage(error)));
            }
        });
    }

    private void installModel() {
        installCancelled.set(false);
        setBusy(true, "Mengunduh model dan memverifikasi SHA-256...");
        progress.setProgress(0);
        worker.execute(() -> {
            try {
                ModelPackInstaller.Result result = ModelPackInstaller.install(getFilesDir(),
                        installCancelled, (file, completed, count, bytes, total) -> {
                            int percent = (int) Math.min(1000L, (bytes * 1000L) / Math.max(1L, total));
                            runOnUiThread(() -> {
                                progress.setProgress(percent);
                                progressText.setText(String.format(java.util.Locale.US,
                                        "%s · %d/%d · %.1f / %.1f MB",
                                        file, completed + 1, count, bytes / 1048576.0,
                                        total / 1048576.0));
                            });
                        });
                engine.load(result.modelDirectory);
                runOnUiThread(() -> {
                    modelReady = true;
                    progress.setProgress(1000);
                    setBusy(false, "Model terpasang dan berhasil dimuat. Impor suara referensi.");
                    refreshGenerateButton();
                });
            } catch (Throwable error) {
                runOnUiThread(() -> setBusy(false, "Pemasangan gagal: " + safeMessage(error)));
            }
        });
    }

    private void chooseVoice() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("audio/*");
        startActivityForResult(intent, REQUEST_VOICE);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_EXPORT && resultCode == RESULT_OK && data != null && data.getData() != null) {
            Uri destination = data.getData();
            setBusy(true, "Mengekspor WAV...");
            worker.execute(() -> copyOutputTo(destination));
            return;
        }
        if (requestCode != REQUEST_VOICE || resultCode != RESULT_OK || data == null) return;
        Uri uri = data.getData();
        if (uri == null) return;
        voiceButton.setEnabled(false);
        worker.execute(() -> {
            try {
                File directory = new File(getFilesDir(), "voices");
                if (!directory.exists() && !directory.mkdirs()) throw new IllegalStateException("Folder suara tidak dapat dibuat.");
                String mime = getContentResolver().getType(uri);
                String extension = "audio/wav".equals(mime) || "audio/x-wav".equals(mime) ? ".wav" :
                        ("audio/flac".equals(mime) || "audio/x-flac".equals(mime) ? ".flac" :
                        ("audio/mpeg".equals(mime) || "audio/mp3".equals(mime) ? ".mp3" : null));
                if (extension == null) throw new IllegalStateException("Format belum didukung. Pilih WAV, MP3, atau FLAC.");
                File target = new File(directory, "my_voice_reference" + extension);
                try (InputStream in = getContentResolver().openInputStream(uri);
                     FileOutputStream out = new FileOutputStream(target)) {
                    if (in == null) throw new IllegalStateException("File audio tidak dapat dibaca.");
                    byte[] buffer = new byte[32 * 1024];
                    int n;
                    long copied = 0;
                    while ((n = in.read(buffer)) != -1) {
                        copied += n;
                        if (copied > 100L * 1024L * 1024L) throw new IllegalStateException("Audio terlalu besar (maksimum 100 MB).");
                        out.write(buffer, 0, n);
                    }
                    out.getFD().sync();
                }
                if (target.length() < 1024) throw new IllegalStateException("Rekaman terlalu kecil atau kosong.");
                runOnUiThread(() -> {
                    voiceReference = target;
                    voiceButton.setText("Suara referensi siap ✓");
                    voiceButton.setEnabled(true);
                    status.setText("Rekaman tersimpan privat di perangkat.");
                    refreshGenerateButton();
                });
            } catch (Throwable error) {
                runOnUiThread(() -> {
                    voiceButton.setEnabled(true);
                    Toast.makeText(this, safeMessage(error), Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private void generate() {
        String text = script.getText().toString().trim();
        if (!modelReady || voiceReference == null || text.isEmpty()) return;
        setBusy(true, "Mesin sedang menghasilkan suara...");
        worker.execute(() -> {
            try {
                java.util.List<String> ssmlWarnings = new java.util.ArrayList<>();
                File output = engine.synthesizeSsml(text, voiceReference,
                        new File(getFilesDir(), "outputs"), ssmlWarnings::add);
                runOnUiThread(() -> {
                    lastOutput = output;
                    playButton.setEnabled(true);
                    exportButton.setEnabled(true);
                    String message = "Berhasil membuat WAV: " + output.getName();
                    if (!ssmlWarnings.isEmpty()) message += "\nPeringatan SSML: " + String.join(" | ", ssmlWarnings);
                    setBusy(false, message);
                    Toast.makeText(this, ssmlWarnings.isEmpty() ? "Audio tersimpan di folder privat aplikasi." : "Audio dibuat, tetapi beberapa arahan SSML belum didukung model.", Toast.LENGTH_LONG).show();
                });
            } catch (Throwable error) {
                runOnUiThread(() -> setBusy(false, "Sintesis gagal: " + safeMessage(error)));
            }
        });
    }

    private void exportLastOutput() {
        if (lastOutput == null || !lastOutput.isFile()) return;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("audio/wav");
        intent.putExtra(Intent.EXTRA_TITLE, lastOutput.getName());
        startActivityForResult(intent, REQUEST_EXPORT);
    }

    private void copyOutputTo(Uri destination) {
        try (InputStream in = new java.io.FileInputStream(lastOutput);
             java.io.OutputStream out = getContentResolver().openOutputStream(destination, "w")) {
            if (out == null) throw new IllegalStateException("Lokasi penyimpanan tidak dapat dibuka.");
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            out.flush();
            runOnUiThread(() -> {
                setBusy(false, "WAV berhasil disimpan ke perangkat.");
                Toast.makeText(this, "WAV berhasil disimpan ke perangkat.", Toast.LENGTH_LONG).show();
            });
        } catch (Throwable error) {
            runOnUiThread(() -> {
                setBusy(false, "Ekspor gagal: " + safeMessage(error));
                Toast.makeText(this, "Ekspor gagal: " + safeMessage(error), Toast.LENGTH_LONG).show();
            });
        }
    }

    private void playLastOutput() {
        if (lastOutput == null || !lastOutput.isFile()) return;
        try {
            if (player != null) { player.release(); player = null; }
            player = new MediaPlayer();
            player.setDataSource(lastOutput.getAbsolutePath());
            player.setOnCompletionListener(p -> { p.release(); if (player == p) player = null; });
            player.prepare();
            player.start();
        } catch (Exception error) {
            Toast.makeText(this, "Tidak dapat memutar audio: " + safeMessage(error), Toast.LENGTH_LONG).show();
        }
    }

    private void cancelCurrentWork() {
        installCancelled.set(true);
        if (engine != null) engine.cancel();
        status.setText("Pembatalan diminta. Menunggu proses berhenti dengan aman...");
    }

    private void refreshGenerateButton() {
        generateButton.setEnabled(modelReady && voiceReference != null);
    }

    private void setBusy(boolean busy, String message) {
        status.setText(message);
        installButton.setEnabled(!busy);
        voiceButton.setEnabled(!busy);
        generateButton.setEnabled(!busy && modelReady && voiceReference != null);
        cancelButton.setEnabled(busy);
        if (exportButton != null) exportButton.setEnabled(!busy && lastOutput != null && lastOutput.isFile());
    }

    private String safeMessage(Throwable error) {
        String message = error.getMessage();
        return message == null ? error.getClass().getSimpleName() : message;
    }

    @Override protected void onDestroy() {
        if (player != null) { player.release(); player = null; }
        installCancelled.set(true);
        if (engine != null) {
            // Stop native inference now, but destroy the JNI handle only after the
            // current worker task has returned; closing it concurrently can crash JNI.
            engine.cancel();
            worker.execute(engine::close);
        }
        worker.shutdown();
        super.onDestroy();
    }
}
