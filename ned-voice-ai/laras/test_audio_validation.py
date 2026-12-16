import math
import struct
import unittest
import wave
from io import BytesIO

from audio_validation import validate_generated_wav


def make_wav(rate=24000, channels=1, seconds=1.0, amplitude=8000):
    frames = int(rate * seconds)
    output = BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        values = []
        for i in range(frames):
            sample = int(amplitude * math.sin(2 * math.pi * 440 * i / rate))
            values.extend([sample] * channels)
        wav.writeframes(b"".join(struct.pack("<h", value) for value in values))
    return output.getvalue()


class AudioValidationTests(unittest.TestCase):
    def test_accepts_clear_pcm16_mono_24khz(self):
        result = validate_generated_wav(make_wav())
        self.assertEqual(result["sample_rate"], 24000)
        self.assertEqual(result["channels"], 1)
        self.assertEqual(result["sample_width_bits"], 16)
        self.assertEqual(result["duration_seconds"], 1.0)
        self.assertLess(result["rms_dbfs"], 0)

    def test_rejects_silence(self):
        with self.assertRaisesRegex(ValueError, "hening"):
            validate_generated_wav(make_wav(amplitude=0))

    def test_rejects_wrong_sample_rate(self):
        with self.assertRaisesRegex(ValueError, "24 kHz"):
            validate_generated_wav(make_wav(rate=16000))

    def test_rejects_stereo(self):
        with self.assertRaisesRegex(ValueError, "mono"):
            validate_generated_wav(make_wav(channels=2))

    def test_rejects_clipped_audio(self):
        with self.assertRaisesRegex(ValueError, "clipping"):
            validate_generated_wav(make_wav(amplitude=32767))

    def test_rejects_truncated_data(self):
        with self.assertRaises(ValueError):
            validate_generated_wav(make_wav()[:-100])


if __name__ == "__main__":
    unittest.main()
