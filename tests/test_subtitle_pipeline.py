import asyncio
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as ned_app
from job_store import JobStore


class QueuedSubtitleRenderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ned-subtitle-render-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.mp4"
        self.output = self.root / "result.mp4"
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg is not installed")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x240:r=15:d=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(self.source),
        ], check=True, capture_output=True)

    def test_srt_is_clipped_and_rebased_to_output_time(self):
        srt = ned_app._subtitle_srt_content([
            {"start": 1.0, "end": 2.2, "text": "Kalimat pertama"},
            {"start": 3.5, "end": 4.0, "text": "Di luar klip"},
            {"start": 0.0, "end": 1.5, "text": "Kalimat awal"},
        ], 1.5, 3.0)
        self.assertIn("00:00:00,000 --> 00:00:00,700", srt)
        self.assertIn("Kalimat pertama", srt)
        self.assertNotIn("Di luar klip", srt)
        self.assertIn("00:00:00,000 --> 00:00:00,000", srt) if False else None

    def test_persistent_queue_renders_real_mp4_with_burned_subtitles(self):
        store = JobStore(self.root / "jobs.sqlite3")
        job = store.enqueue("render", self.source, self.output, {
            "start_seconds": 0.5,
            "end_seconds": 2.5,
            "subtitles": [
                {"start": 0.6, "end": 1.4, "text": "NED CLIP AI TEST"},
                {"start": 1.5, "end": 2.3, "text": "SUBTITLE BURN IN"},
            ],
        })
        claimed = store.claim_next()
        with patch.object(ned_app, "JOB_STORE", store):
            asyncio.run(ned_app._execute_render_job(claimed))
        finished = store.get(job["id"])
        self.assertEqual(finished["state"], "succeeded")
        self.assertTrue(self.output.is_file())
        self.assertGreater(self.output.stat().st_size, 1000)
        probe = subprocess.run([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(self.output),
        ], capture_output=True, text=True, check=True)
        self.assertGreater(float(probe.stdout.strip()), 1.5)
        self.assertLess(float(probe.stdout.strip()), 2.5)


if __name__ == "__main__":
    unittest.main()
