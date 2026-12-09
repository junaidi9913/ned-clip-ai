import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as ned_app
from clip_ai import rank_clip_candidates
from youtube_utils import parse_youtube_url
from job_store import JobStore


class ParseYouTubeUrlTests(unittest.TestCase):
    VIDEO_ID = "AbCdEf123_-"

    def test_accepts_supported_link_forms(self):
        links = [
            f"https://www.youtube.com/watch?v={self.VIDEO_ID}&feature=share",
            f"https://m.youtube.com/shorts/{self.VIDEO_ID}",
            f"https://www.youtube.com/embed/{self.VIDEO_ID}",
            f"https://youtu.be/{self.VIDEO_ID}",
        ]
        for link in links:
            with self.subTest(link=link):
                self.assertEqual(parse_youtube_url(link)[0], self.VIDEO_ID)

    def test_returns_canonical_watch_url(self):
        video_id, canonical = parse_youtube_url(f"https://youtu.be/{self.VIDEO_ID}")
        self.assertEqual(video_id, self.VIDEO_ID)
        self.assertEqual(canonical, f"https://www.youtube.com/watch?v={self.VIDEO_ID}")

    def test_rejects_unsafe_or_invalid_urls(self):
        invalid = [
            f"http://youtu.be/{self.VIDEO_ID}",
            f"https://youtube.com.attacker.example/watch?v={self.VIDEO_ID}",
            f"https://user@youtube.com/watch?v={self.VIDEO_ID}",
            f"https://youtube.com:8443/watch?v={self.VIDEO_ID}",
            f"https://youtu.be/{self.VIDEO_ID}/extra",
            "https://youtube.com/watch?v=not-a-valid-id",
        ]
        for link in invalid:
            with self.subTest(link=link), self.assertRaises(ValueError):
                parse_youtube_url(link)


class FakeYouTubeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, _limit):
        return (
            b'{"title":"Sample permitted video","author_name":"Sample Channel",'
            b'"thumbnail_url":"https://i.ytimg.com/vi/AbCdEf123_-/hqdefault.jpg"}'
        )


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(ned_app.app)

    def test_health_and_home(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("NED Clip AI", home.text)

    def test_local_editor_and_pwa_assets_are_served(self):
        editor = self.client.get("/local-editor.html")
        self.assertEqual(editor.status_code, 200)
        self.assertIn("LOCAL AI AUTO EDITOR", editor.text)
        self.assertEqual(self.client.get("/sw.js").status_code, 200)
        self.assertEqual(self.client.get("/manifest.webmanifest").status_code, 200)
        self.assertEqual(self.client.get("/vendor/ffmpeg-worker.js").status_code, 200)

    def test_inspect_rejects_invalid_url(self):
        response = self.client.post(
            "/api/inspect-youtube",
            data={"youtube_url": "https://youtube.com.attacker.example/watch?v=AbCdEf123_-"},
        )
        self.assertEqual(response.status_code, 400)


    @patch("app.urlopen", return_value=FakeYouTubeResponse())
    def test_inspect_returns_public_metadata(self, mocked_urlopen):
        response = self.client.post(
            "/api/inspect-youtube",
            data={"youtube_url": "https://youtu.be/AbCdEf123_-"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "metadata_ready")
        self.assertEqual(payload["title"], "Sample permitted video")
        self.assertEqual(payload["author"], "Sample Channel")
        mocked_urlopen.assert_called_once()


class ClipCandidateTests(unittest.TestCase):
    def test_ranks_transcript_candidate(self):
        phrase = "Ternyata ini rahasia yang sangat mengejutkan dan lucu sekali "
        segments = [
            {"start": index * 4, "end": index * 4 + 3.5, "text": phrase * 2}
            for index in range(6)
        ]
        candidates = rank_clip_candidates(segments)
        self.assertTrue(candidates)
        self.assertGreaterEqual(candidates[0]["score"], 0)
        self.assertLessEqual(candidates[0]["score"], 100)

    def test_normalizes_whitespace_and_splits_words(self):
        transcript = "Ternyata ini rahasia yang sangat mengejutkan dan lucu sekali " * 3
        segments = [{"start": 0, "end": 20, "text": "  " + transcript + "  "}]
        candidates = rank_clip_candidates(segments)
        self.assertTrue(candidates)
        self.assertNotIn("  ", candidates[0]["transcript"])

    def test_empty_transcript_has_no_candidates(self):
        self.assertEqual(rank_clip_candidates([]), [])

    def test_malformed_segments_are_ignored(self):
        segments = [
            None,
            {"start": "not-a-time", "end": 20, "text": "bad"},
            {"start": float("nan"), "end": 20, "text": "bad"},
            {"start": 5, "end": 4, "text": "reversed"},
            {"start": 0, "end": 20, "text": "Ternyata ini rahasia yang sangat mengejutkan dan lucu sekali " * 2},
        ]
        candidates = rank_clip_candidates(segments)
        self.assertTrue(candidates)
        self.assertEqual(candidates[0]["score_type"], "transcript_heuristic")

    def test_candidate_results_are_non_overlapping_and_bounded(self):
        segments = [
            {"start": index * 3, "end": index * 3 + 2.8,
             "text": "Ternyata ini sangat lucu haha dan mengejutkan sekali " * 2}
            for index in range(20)
        ]
        candidates = rank_clip_candidates(segments, target_seconds=30, max_candidates=3)
        self.assertLessEqual(len(candidates), 3)
        for left, right in zip(candidates, candidates[1:]):
            self.assertTrue(left["end"] <= right["start"] or right["end"] <= left["start"])

    def test_rejects_unsafe_candidate_limits(self):
        with self.assertRaises(ValueError):
            rank_clip_candidates([], target_seconds=1000)
        with self.assertRaises(ValueError):
            rank_clip_candidates([], max_candidates=100)


class ClipValidationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(ned_app.app)

    def upload(self, filename="sample.mp4", content_type="video/mp4", **data):
        return self.client.post(
            "/api/create-clip",
            files={"video": (filename, b"not-a-real-video", content_type)},
            data=data,
        )

    def test_clip_requires_rights_confirmation(self):
        response = self.upload(
            start_seconds="0", end_seconds="10", rights_confirmed="false"
        )
        self.assertEqual(response.status_code, 400)

    def test_clip_rejects_invalid_time_range(self):
        response = self.upload(
            start_seconds="10", end_seconds="5", rights_confirmed="true"
        )
        self.assertEqual(response.status_code, 400)

    def test_clip_rejects_overlong_duration(self):
        response = self.upload(
            start_seconds="0", end_seconds="181", rights_confirmed="true"
        )
        self.assertEqual(response.status_code, 400)

    def test_clip_rejects_unsupported_file_type(self):
        response = self.upload(
            filename="sample.exe",
            content_type="application/octet-stream",
            start_seconds="0",
            end_seconds="10",
            rights_confirmed="true",
        )
        self.assertEqual(response.status_code, 415)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed")
    def test_renders_real_vertical_mp4_with_subtitles(self):
        with tempfile.TemporaryDirectory(prefix="ned-clip-test-") as directory:
            source = Path(directory) / "source.mp4"
            command = [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=24:d=3",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(source),
            ]
            subprocess.run(command, check=True, capture_output=True, timeout=30)
            with source.open("rb") as video_file:
                response = self.client.post(
                    "/api/create-clip",
                    files={"video": ("source.mp4", video_file, "video/mp4")},
                    data={
                        "start_seconds": "0",
                        "end_seconds": "2.5",
                        "rights_confirmed": "true",
                        "subtitles_json": json.dumps([
                            {"start": 0.2, "end": 2.0, "text": "Tes subtitle NED Clip AI"}
                        ]),
                    },
                )
            self.assertEqual(response.status_code, 200, response.text[:500])
            self.assertEqual(response.headers.get("content-type"), "video/mp4")
            self.assertGreater(len(response.content), 1000)
            self.assertIn(b"ftyp", response.content[:32])




class RenderJobApiTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed")
    def test_persistent_job_api_produces_downloadable_mp4(self):
        with tempfile.TemporaryDirectory(prefix="ned-render-job-test-") as directory:
            root = Path(directory)
            source = root / "source.mp4"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=24:d=3",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(source),
            ], check=True, capture_output=True, timeout=30)
            store = JobStore(root / "jobs.sqlite3")
            with patch.object(ned_app, "JOB_STORE", store), patch.object(ned_app, "JOB_ROOT", root / "queued"):
                with TestClient(ned_app.app) as client:
                    with source.open("rb") as media:
                        response = client.post(
                            "/api/jobs/render",
                            files={"video": ("source.mp4", media, "video/mp4")},
                            data={"start_seconds": "0", "end_seconds": "2.5", "rights_confirmed": "true"},
                        )
                    self.assertEqual(response.status_code, 200, response.text[:300])
                    job_id = response.json()["job"]["id"]
                    deadline = time.time() + 30
                    state = None
                    while time.time() < deadline:
                        status = client.get(f"/api/jobs/{job_id}")
                        self.assertEqual(status.status_code, 200)
                        state = status.json()["job"]
                        if state["state"] in {"succeeded", "failed", "cancelled"}:
                            break
                        time.sleep(0.15)
                    self.assertEqual(state["state"], "succeeded", state)
                    self.assertEqual(state["progress"], 100)
                    downloaded = client.get(state["download_url"])
                    self.assertEqual(downloaded.status_code, 200)
                    self.assertEqual(downloaded.headers.get("content-type"), "video/mp4")
                    self.assertIn(b"ftyp", downloaded.content[:32])
                    self.assertGreater(len(downloaded.content), 1000)
                    rendered = root / "downloaded.mp4"
                    rendered.write_bytes(downloaded.content)
                    probe = subprocess.run([
                        "ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0",
                        str(rendered),
                    ], check=True, capture_output=True, text=True, timeout=15)
                    self.assertEqual(probe.stdout.strip(), "720x1280")

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed")
    def test_worker_recovers_stale_job_during_server_startup(self):
        with tempfile.TemporaryDirectory(prefix="ned-restart-job-test-") as directory:
            root = Path(directory)
            job_dir = root / "queued" / "recovered"
            job_dir.mkdir(parents=True)
            source = job_dir / "source.mp4"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=green:s=320x240:r=24:d=3",
                "-f", "lavfi", "-i", "sine=frequency=550:duration=3",
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(source),
            ], check=True, capture_output=True, timeout=30)
            output = job_dir / "recovered.mp4"
            store = JobStore(root / "restart.sqlite3")
            job = store.enqueue("render", source, output, {"start_seconds": 0, "end_seconds": 2.5})
            store.claim_next()
            with store._connect() as db:
                db.execute("UPDATE jobs SET heartbeat_at=? WHERE id=?", (time.time() - 60, job["id"]))
            with patch.object(ned_app, "JOB_STORE", store), patch.object(ned_app, "JOB_ROOT", root / "queued"):
                with TestClient(ned_app.app) as client:
                    deadline = time.time() + 30
                    recovered = store.get(job["id"])
                    while time.time() < deadline:
                        recovered = store.get(job["id"])
                        if recovered["state"] in {"succeeded", "failed", "cancelled"}:
                            break
                        time.sleep(0.15)
                    self.assertEqual(recovered["state"], "succeeded", recovered)
                    downloaded = client.get(f"/api/jobs/{job['id']}/download")
                    self.assertEqual(downloaded.status_code, 200)
                    self.assertIn(b"ftyp", downloaded.content[:32])

class ResourceGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_capacity_timeout_returns_retryable_503(self):
        import asyncio
        original_semaphore = ned_app._MEDIA_SEMAPHORE
        original_timeout = ned_app.CAPACITY_WAIT_SECONDS
        ned_app._MEDIA_SEMAPHORE = asyncio.Semaphore(0)
        ned_app.CAPACITY_WAIT_SECONDS = 0.01
        try:
            with self.assertRaises(ned_app.HTTPException) as caught:
                await ned_app._acquire_slot(ned_app._MEDIA_SEMAPHORE, "video")
            self.assertEqual(caught.exception.status_code, 503)
            self.assertEqual(caught.exception.headers["Retry-After"], "15")
        finally:
            ned_app._MEDIA_SEMAPHORE = original_semaphore
            ned_app.CAPACITY_WAIT_SECONDS = original_timeout

    def test_upload_chunk_rejects_size_over_limit(self):
        import io
        with self.assertRaises(ned_app.HTTPException) as caught:
            ned_app._write_upload_chunk(io.BytesIO(), b"x", ned_app.MAX_UPLOAD_BYTES + 1)
        self.assertEqual(caught.exception.status_code, 413)

    @patch("app.shutil.disk_usage")
    def test_disk_guard_rejects_low_free_space(self, mocked_usage):
        mocked_usage.return_value = type("Usage", (), {"free": ned_app.MIN_FREE_DISK_BYTES})()
        with self.assertRaises(ned_app.HTTPException) as caught:
            ned_app._ensure_disk_space(1)
        self.assertEqual(caught.exception.status_code, 507)


if __name__ == "__main__":
    unittest.main()
