package ai.ned.voice;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Downloads the public Indonesian Pocket TTS ONNX bundle into private app storage.
 * Every file is checked against the upstream Laras SHA-256 manifest before activation.
 */
public final class ModelPackInstaller {
    private static final String BASE =
            "https://huggingface.co/anak10thn/pocket-tts-indonesian/resolve/main/onnx/";
    private static final Entry[] FILES = {
        new Entry("flow_lm_main_int8.onnx", 75865936L, "dba97a71fdb9f099165298f930936d170a42d14967d1fb0ab6853a84a7fef026"),
        new Entry("mimi_encoder.onnx", 39259746L, "ec1ec959af10d161776a4385043448409e371312ceed5d7ff2ee7e47c24b766a"),
        new Entry("mimi_decoder_int8.onnx", 22616918L, "a05a81992037d3322e8945c3c7884e7a1f31b31932bdb550e5ee2861f2a6f79d"),
        new Entry("text_conditioner.onnx", 16388310L, "f3927e4c01994d1aaad306820aead1033cabc30bb3ac43469ff9919a3d2006e7"),
        new Entry("flow_lm_flow_int8.onnx", 9935594L, "5160e2a82d0ce3839c048b3da413ab8c2fa330202a7dd00b55fe81934b8e0791"),
        new Entry("tokenizer.model", 311347L, "3ae0af2658bf8f54c6720603b4d965cad97d67cb0f245636d0eb23ff4f865fd8"),
        new Entry("bos_before_voice.npy", 4224L, "2c52fe74873052f8daa1d0e6ff079c474b184ec2165c20cc4e5bca41ff9bbf0c"),
        new Entry("VALIDATION.txt", 2494L, "adaee7c240d0a5a7cdb9642e8da7be766705fb3ef7cac534fd58899ca39357ca"),
        new Entry("bundle.json", 497L, "a777975cbbd61eaab340fcfeb71b2f77f2f8f236ce296657587db1769faeb710")
    };

    public interface ProgressListener {
        void onProgress(String fileName, int completedFiles, int totalFiles, long fileBytes, long expectedBytes);
    }

    public static final class Result {
        public final File modelDirectory;
        public final long totalBytes;
        Result(File directory, long bytes) { modelDirectory = directory; totalBytes = bytes; }
    }

    private static final class Entry {
        final String name, sha256;
        final long size;
        Entry(String name, long size, String sha256) {
            this.name = name; this.size = size; this.sha256 = sha256;
        }
    }

    private ModelPackInstaller() {}

    public static Result install(File appFiles, AtomicBoolean cancelled,
                                 ProgressListener listener) throws Exception {
        File staging = new File(appFiles, ".models-staging");
        File active = new File(appFiles, "models");
        File backup = new File(appFiles, ".models-backup");
        deleteTree(staging);
        if (!staging.mkdirs()) throw new IOException("Tidak dapat membuat folder staging model.");

        long total = 0;
        for (Entry entry : FILES) total += entry.size;
        long completed = 0;
        try {
            for (int fileIndex = 0; fileIndex < FILES.length; fileIndex++) {
                Entry entry = FILES[fileIndex];
                checkCancelled(cancelled);
                File target = new File(staging, entry.name);
                downloadAndVerify(entry, target, cancelled, listener, fileIndex, completed, total);
                completed += entry.size;
            }

            File attribution = new File(staging, "MODEL_ATTRIBUTION.txt");
            try (FileOutputStream out = new FileOutputStream(attribution)) {
                out.write(("Pocket TTS Indonesian oleh anak10thn. Model dan bobot: CC BY 4.0. " +
                        "Sumber: https://huggingface.co/anak10thn/pocket-tts-indonesian\n" +
                        "Perubahan: paket ONNX INT8 dipasang untuk inferensi lokal Android.\n" +
                        "Lisensi: https://creativecommons.org/licenses/by/4.0/\n").getBytes("UTF-8"));
            }

            deleteTree(backup);
            if (active.exists() && !active.renameTo(backup)) {
                throw new IOException("Tidak dapat memindahkan model lama.");
            }
            if (!staging.renameTo(active)) {
                if (backup.exists()) backup.renameTo(active);
                throw new IOException("Tidak dapat mengaktifkan model baru.");
            }
            deleteTree(backup);
            return new Result(active, total);
        } catch (Throwable error) {
            deleteTree(staging);
            throw error;
        }
    }

    private static void downloadAndVerify(Entry entry, File target, AtomicBoolean cancelled,
                                          ProgressListener listener, int completedFiles, long completed,
                                          long total) throws Exception {
        File part = new File(target.getParentFile(), entry.name + ".part");
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(BASE + entry.name).openConnection();
            connection.setInstanceFollowRedirects(true);
            connection.setConnectTimeout(20000);
            connection.setReadTimeout(45000);
            connection.setRequestProperty("User-Agent", "NED-Voice-AI/0.2");
            int code = connection.getResponseCode();
            if (code < 200 || code >= 300) throw new IOException("Unduhan " + entry.name + " gagal: HTTP " + code);

            try (InputStream input = connection.getInputStream();
                 FileOutputStream output = new FileOutputStream(part)) {
                byte[] buffer = new byte[64 * 1024];
                long written = 0;
                int read;
                while ((read = input.read(buffer)) != -1) {
                    checkCancelled(cancelled);
                    written += read;
                    if (written > entry.size) throw new IOException("Ukuran berkas melebihi manifes: " + entry.name);
                    output.write(buffer, 0, read);
                    if (listener != null) listener.onProgress(entry.name, completedFiles, FILES.length,
                            completed + written, total);
                }
                output.getFD().sync();
                if (written != entry.size) throw new IOException("Unduhan tidak lengkap: " + entry.name);
            }
            String actual = sha256(part);
            if (!entry.sha256.equals(actual)) {
                throw new IOException("SHA-256 tidak cocok untuk " + entry.name + ": " + actual);
            }
            if (!part.renameTo(target)) throw new IOException("Gagal menyimpan " + entry.name);
        } finally {
            if (connection != null) connection.disconnect();
            if (part.exists()) part.delete();
        }
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) digest.update(buffer, 0, read);
        }
        StringBuilder result = new StringBuilder(64);
        for (byte value : digest.digest()) result.append(String.format(Locale.US, "%02x", value & 0xff));
        return result.toString();
    }

    private static void checkCancelled(AtomicBoolean cancelled) throws IOException {
        if (cancelled != null && cancelled.get()) throw new IOException("Pemasangan model dibatalkan.");
        if (Thread.currentThread().isInterrupted()) throw new IOException("Pemasangan model dihentikan.");
    }

    private static void deleteTree(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) deleteTree(child);
        file.delete();
    }
}
