import unittest

import numpy as np

from audio_utils import normalize_reference_audio


class NormalizeReferenceAudioTests(unittest.TestCase):
    def test_integer_pcm_is_scaled_to_float_audio(self):
        pcm = np.array([0, 16384, -16384, 32767] * 12000, dtype=np.int16)
        rate, audio = normalize_reference_audio(48000, pcm)
        self.assertEqual(rate, 48000)
        self.assertEqual(audio.dtype, np.float32)
        self.assertGreater(float(audio.max()), 0.99)
        self.assertLess(float(audio.min()), -0.49)

    def test_stereo_is_downmixed_to_mono(self):
        stereo = np.ones((24000, 2), dtype=np.float32) * 0.25
        _, audio = normalize_reference_audio(24000, stereo)
        self.assertEqual(audio.ndim, 1)
        self.assertEqual(audio.size, 24000)
        self.assertAlmostEqual(float(audio.mean()), 0.25, places=5)

    def test_rejects_too_short_audio(self):
        with self.assertRaisesRegex(ValueError, "Durasi"):
            normalize_reference_audio(16000, np.zeros(1000, dtype=np.float32))

    def test_rejects_non_finite_samples(self):
        samples = np.zeros(16000, dtype=np.float32)
        samples[0] = np.nan
        with self.assertRaisesRegex(ValueError, "tidak valid"):
            normalize_reference_audio(16000, samples)

    def test_rejects_more_than_two_channels(self):
        with self.assertRaisesRegex(ValueError, "mono atau stereo"):
            normalize_reference_audio(16000, np.zeros((16000, 3), dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
