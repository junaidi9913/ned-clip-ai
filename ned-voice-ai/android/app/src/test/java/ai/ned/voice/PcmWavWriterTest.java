package ai.ned.voice;

import org.junit.Test;
import java.io.File;
import java.io.RandomAccessFile;
import static org.junit.Assert.*;

public class PcmWavWriterTest {
    private File tempFile() throws Exception {
        File file = File.createTempFile("ned-voice-test-", ".wav");
        file.deleteOnExit();
        return file;
    }

    private int readUnsignedShortLE(RandomAccessFile file) throws Exception {
        return file.readUnsignedByte() | (file.readUnsignedByte() << 8);
    }

    private long readUnsignedIntLE(RandomAccessFile file) throws Exception {
        return (file.readUnsignedByte())
                | ((long) file.readUnsignedByte() << 8)
                | ((long) file.readUnsignedByte() << 16)
                | ((long) file.readUnsignedByte() << 24);
    }

    @Test public void writesValidPcm16MonoWavHeaderAndSamples() throws Exception {
        File output = tempFile();
        try (PcmWavWriter writer = new PcmWavWriter(output)) {
            assertTrue(writer.write(new float[] {0f, 0.5f, -0.5f}));
        }
        try (RandomAccessFile file = new RandomAccessFile(output, "r")) {
            byte[] riff = new byte[4];
            file.readFully(riff);
            assertEquals("RIFF", new String(riff, "US-ASCII"));
            assertEquals(42L, readUnsignedIntLE(file));
            byte[] wave = new byte[8];
            file.readFully(wave);
            assertEquals("WAVEfmt ", new String(wave, "US-ASCII"));
            assertEquals(16L, readUnsignedIntLE(file));
            assertEquals(1, readUnsignedShortLE(file));
            assertEquals(1, readUnsignedShortLE(file));
            assertEquals(24000L, readUnsignedIntLE(file));
            assertEquals(48000L, readUnsignedIntLE(file));
            assertEquals(2, readUnsignedShortLE(file));
            assertEquals(16, readUnsignedShortLE(file));
            byte[] data = new byte[4];
            file.readFully(data);
            assertEquals("data", new String(data, "US-ASCII"));
            assertEquals(6L, readUnsignedIntLE(file));
            assertEquals(50L, file.length() - 44L);
        }
    }

    @Test public void silenceAddsExactNumberOfPcmSamples() throws Exception {
        File output = tempFile();
        try (PcmWavWriter writer = new PcmWavWriter(output)) {
            assertTrue(writer.write(new float[] {0.1f, -0.1f}));
            assertTrue(writer.writeSilence(100));
        }
        try (RandomAccessFile file = new RandomAccessFile(output, "r")) {
            file.seek(40);
            assertEquals(4804L, readUnsignedIntLE(file));
            assertEquals(4848L, file.length());
        }
    }

    @Test public void rejectsInvalidSilenceDuration() throws Exception {
        File output = tempFile();
        try (PcmWavWriter writer = new PcmWavWriter(output)) {
            assertFalse(writer.writeSilence(-1));
            assertFalse(writer.writeSilence(5001));
            assertTrue(writer.writeSilence(0));
        }
        assertEquals(44L, output.length());
    }
}
