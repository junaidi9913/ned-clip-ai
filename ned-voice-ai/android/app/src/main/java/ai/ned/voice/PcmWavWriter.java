package ai.ned.voice;

import java.io.Closeable;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;

/** Streaming mono PCM16 WAV writer for 24 kHz Pocket TTS output. */
final class PcmWavWriter implements Closeable {
    static final int SAMPLE_RATE = 24000;
    private final RandomAccessFile file;
    private long samples;
    private boolean closed;

    PcmWavWriter(File output) throws IOException {
        File parent = output.getParentFile();
        if (parent != null && !parent.exists() && !parent.mkdirs()) {
            throw new IOException("Cannot create output directory");
        }
        file = new RandomAccessFile(output, "rw");
        file.setLength(0);
        writeHeader(0);
    }

    synchronized boolean write(float[] pcm) {
        if (closed || pcm == null) return false;
        try {
            // Batch PCM writes instead of issuing two RandomAccessFile writes per sample.
            byte[] buffer = new byte[8192];
            int offset = 0;
            for (float value : pcm) {
                float safe = Float.isFinite(value) ? Math.max(-1f, Math.min(1f, value)) : 0f;
                int sample = Math.round(safe * (safe < 0 ? 32768f : 32767f));
                buffer[offset++] = (byte) (sample & 0xff);
                buffer[offset++] = (byte) ((sample >>> 8) & 0xff);
                samples++;
                if (offset == buffer.length) {
                    file.write(buffer, 0, offset);
                    offset = 0;
                }
            }
            if (offset > 0) file.write(buffer, 0, offset);
            return true;
        } catch (IOException error) {
            return false;
        }
    }

    synchronized boolean writeSilence(int milliseconds) {
        if (closed || milliseconds < 0 || milliseconds > 5000) return false;
        long count = (long) SAMPLE_RATE * milliseconds / 1000L;
        byte[] silence = new byte[8192];
        long bytesRemaining = count * 2L;
        try {
            file.seek(file.length());
            while (bytesRemaining > 0) {
                int chunk = (int) Math.min(bytesRemaining, silence.length);
                file.write(silence, 0, chunk);
                bytesRemaining -= chunk;
            }
            samples += count;
            return true;
        } catch (IOException error) {
            return false;
        }
    }

    @Override public synchronized void close() throws IOException {
        if (closed) return;
        closed = true;
        long dataBytes = samples * 2L;
        if (dataBytes > 0xffffffffL - 36L) throw new IOException("WAV exceeds RIFF size limit");
        file.seek(0);
        writeHeader(dataBytes);
        file.getFD().sync();
        file.close();
    }

    private void writeHeader(long dataBytes) throws IOException {
        file.writeBytes("RIFF");
        writeIntLE((int) (36 + dataBytes));
        file.writeBytes("WAVEfmt ");
        writeIntLE(16);
        writeShortLE(1);
        writeShortLE(1);
        writeIntLE(SAMPLE_RATE);
        writeIntLE(SAMPLE_RATE * 2);
        writeShortLE(2);
        writeShortLE(16);
        file.writeBytes("data");
        writeIntLE((int) dataBytes);
    }

    private void writeShortLE(int value) throws IOException {
        file.write(value & 0xff); file.write((value >>> 8) & 0xff);
    }
    private void writeIntLE(int value) throws IOException {
        file.write(value & 0xff); file.write((value >>> 8) & 0xff);
        file.write((value >>> 16) & 0xff); file.write((value >>> 24) & 0xff);
    }
}
