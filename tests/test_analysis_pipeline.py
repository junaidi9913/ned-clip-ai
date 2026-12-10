import asyncio
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as ned_app
from job_store import JobStore


class PersistentAnalysisPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ned-analysis-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.mp4"
        self.output = self.root / "analysis.json"
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg is not installed")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x240:r=15:d=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(self.source),
        ], check=True, capture_output=True)
        self.store = JobStore(self.root / "jobs.sqlite3")

    def test_analysis_worker_persists_transcript_and_candidates(self):
        job = self.store.enqueue("analysis", self.source, self.output, {"model": "tiny"})
        claimed = self.store.claim_next()
        self.assertEqual(claimed["id"], job["id"])
        transcript = [{"start": 0.2, "end": 1.8, "text": "Ini transkrip uji NED."}]
        with patch.object(ned_app, "JOB_STORE", self.store), patch.object(
            ned_app, "_transcribe_audio", return_value=(transcript, "id")
        ):
            asyncio.run(ned_app._execute_analysis_job(claimed))
        finished = self.store.get(job["id"])
        self.assertEqual(finished["state"], "succeeded")
        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(saved["segments"], transcript)
        self.assertEqual(saved["language"], "id")
        self.assertIn("candidates", saved)

    def test_analysis_job_cancelled_before_processing(self):
        job = self.store.enqueue("analysis", self.source, self.output, {"model": "tiny"})
        claimed = self.store.claim_next()
        self.store.request_cancel(job["id"])
        with patch.object(ned_app, "JOB_STORE", self.store), patch.object(
            ned_app, "_transcribe_audio"
        ) as transcribe:
            asyncio.run(ned_app._execute_analysis_job(claimed))
        self.assertEqual(self.store.get(job["id"])["state"], "cancelled")
        transcribe.assert_not_called()

    def test_render_reuses_completed_analysis_source_without_reupload(self):
        analysis_source = self.root / "jobs" / "analysis-job" / "source.mp4"
        analysis_source.parent.mkdir(parents=True)
        analysis_source.write_bytes(self.source.read_bytes())
        analysis_output = self.root / "analysis.json"
        analysis_job = self.store.enqueue(
            "analysis", analysis_source, analysis_output, {"model": "tiny"}
        )
        claimed = self.store.claim_next()
        self.store.finish(claimed["id"], "succeeded")

        with patch.object(ned_app, "JOB_STORE", self.store), \\
             patch.object(ned_app, "JOB_ROOT", self.root / "jobs"), \\
             patch.object(ned_app, "_probe_duration", return_value=3.0), \\
             patch.object(ned_app, "_ensure_disk_space"), \\
             patch.object(ned_app.shutil, "which", return_value="/usr/bin/ffmpeg"):
            response = asyncio.run(ned_app.enqueue_render_job(
                video=None,
                start_seconds=0.5,
                end_seconds=2.5,
                rights_confirmed=True,
                subtitles_json="[]",
                analysis_job_id=analysis_job["id"],
            ))

        render_job = response["job"]
        copied_source = Path(self.store.get(render_job["id"])["input_path"])
        self.assertEqual(render_job["kind"], "render")
        self.assertTrue(copied_source.is_file())
        self.assertEqual(copied_source.read_bytes(), analysis_source.read_bytes())
        self.assertNotEqual(copied_source, analysis_source)

    def test_render_rejects_unfinished_analysis_job(self):
        analysis_source = self.root / "unfinished-source.mp4"
        analysis_source.write_bytes(self.source.read_bytes())
        analysis_job = self.store.enqueue(
            "analysis", analysis_source, self.root / "unfinished.json", {"model": "tiny"}
        )
        with patch.object(ned_app, "JOB_STORE", self.store), \\
             patch.object(ned_app, "JOB_ROOT", self.root), \\
             patch.object(ned_app.shutil, "which", return_value="/usr/bin/ffmpeg"):
            with self.assertRaises(ned_app.HTTPException) as error:
                asyncio.run(ned_app.enqueue_render_job(
                    video=None,
                    start_seconds=0.5,
                    end_seconds=2.5,
                    rights_confirmed=True,
                    subtitles_json="[]",
                    analysis_job_id=analysis_job["id"],
                ))
        self.assertEqual(error.exception.status_code, 404)

    def test_analysis_result_is_returned_by_job_status(self):
        job = self.store.enqueue("analysis", self.source, self.output, {"model": "tiny"})
        self.output.write_text(json.dumps({
            "status": "analysis_ready", "language": "id",
            "segments": [{"start": 0, "end": 1, "text": "Halo"}],
            "candidates": [],
        }), encoding="utf-8")
        claimed = self.store.claim_next()
        self.store.finish(claimed["id"], "succeeded")
        with patch.object(ned_app, "JOB_STORE", self.store):
            response = ned_app.get_job_status(job["id"])
        self.assertEqual(response["result"]["language"], "id")
        self.assertIsNone(response["job"]["download_url"])
        with patch.object(ned_app, "JOB_STORE", self.store):
            with self.assertRaises(ned_app.HTTPException) as error:
                ned_app.download_job(job["id"])
        self.assertEqual(error.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
