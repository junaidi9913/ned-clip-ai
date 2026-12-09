import unittest

from youtube_utils import parse_youtube_url


class ParseYouTubeUrlTests(unittest.TestCase):
    VIDEO_ID = "AbCdEf123_-"

    def test_watch_url(self):
        video_id, canonical = parse_youtube_url(
            f"https://www.youtube.com/watch?v={self.VIDEO_ID}&feature=share"
        )
        self.assertEqual(video_id, self.VIDEO_ID)
        self.assertEqual(canonical, f"https://www.youtube.com/watch?v={self.VIDEO_ID}")

    def test_shorts_url(self):
        self.assertEqual(
            parse_youtube_url(f"https://m.youtube.com/shorts/{self.VIDEO_ID}")[0],
            self.VIDEO_ID,
        )

    def test_embed_url(self):
        self.assertEqual(
            parse_youtube_url(f"https://www.youtube.com/embed/{self.VIDEO_ID}")[0],
            self.VIDEO_ID,
        )

    def test_short_link(self):
        self.assertEqual(
            parse_youtube_url(f"https://youtu.be/{self.VIDEO_ID}")[0],
            self.VIDEO_ID,
        )

    def test_rejects_http(self):
        with self.assertRaises(ValueError):
            parse_youtube_url(f"http://youtu.be/{self.VIDEO_ID}")

    def test_rejects_lookalike_host(self):
        with self.assertRaises(ValueError):
            parse_youtube_url(f"https://youtube.com.attacker.example/watch?v={self.VIDEO_ID}")

    def test_rejects_credentials_and_nonstandard_port(self):
        for url in (
            f"https://user@youtube.com/watch?v={self.VIDEO_ID}",
            f"https://youtube.com:8443/watch?v={self.VIDEO_ID}",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                parse_youtube_url(url)

    def test_rejects_extra_short_link_path(self):
        with self.assertRaises(ValueError):
            parse_youtube_url(f"https://youtu.be/{self.VIDEO_ID}/extra")

    def test_rejects_invalid_video_id(self):
        with self.assertRaises(ValueError):
            parse_youtube_url("https://youtube.com/watch?v=not-a-valid-id")


if __name__ == "__main__":
    unittest.main()


# API integration tests
from unittest.mock import patch

from fastapi.testclient import TestClient
import app as ned_app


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


class ApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(ned_app.app)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_inspect_youtube_rejects_invalid_url(self):
        response = self.client.post(
            "/api/inspect-youtube",
            data={"youtube_url": "https://youtube.com.attacker.example/watch?v=AbCdEf123_-"},
        )
        self.assertEqual(response.status_code, 400)

    @patch("app.urlopen", return_value=FakeYouTubeResponse())
    def test_inspect_youtube_returns_public_metadata(self, mocked_urlopen):
        response = self.client.post(
            "/api/inspect-youtube",
            data={"youtube_url": "https://youtu.be/AbCdEf123_-"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "metadata_ready")
        self.assertEqual(payload["video_id"], "AbCdEf123_-")
        self.assertEqual(payload["title"], "Sample permitted video")
        self.assertEqual(payload["author"], "Sample Channel")
        self.assertEqual(mocked_urlopen.call_count, 1)


if __name__ == "__main__":
    unittest.main()


class AuthorizedClipApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(ned_app.app)

    def _upload(self, **data):
        return self.client.post(
            "/api/create-clip",
            files={"video": ("sample.mp4", b"not-a-real-video", "video/mp4")},
            data=data,
        )

    def test_clip_requires_explicit_rights_confirmation(self):
        response = self._upload(start_seconds="0", end_seconds="10", rights_confirmed="false")
        self.assertEqual(response.status_code, 400)
        self.assertIn("izin", response.json()["detail"].lower())

    def test_clip_rejects_invalid_time_range(self):
        response = self._upload(start_seconds="10", end_seconds="5", rights_confirmed="true")
        self.assertEqual(response.status_code, 400)

    def test_clip_rejects_overlong_duration(self):
        response = self._upload(start_seconds="0", end_seconds="181", rights_confirmed="true")
        self.assertEqual(response.status_code, 400)

    def test_clip_rejects_unsupported_file_type(self):
        response = self.client.post(
            "/api/create-clip",
            files={"video": ("sample.exe", b"not-a-video", "application/octet-stream")},
            data={"start_seconds": "0", "end_seconds": "10", "rights_confirmed": "true"},
        )
        self.assertEqual(response.status_code, 415)


class ClipCandidateRankingTests(unittest.TestCase):
    def test_returns_candidate_for_substantial_transcript(self):
        from clip_ai import rank_clip_candidates
        phrase = "Ternyata ini rahasia yang sangat mengejutkan dan lucu sekali "
        segments = [{"start": i*4, "end": i*4+3.5, "text": phrase*2} for i in range(6)]
        candidates = rank_clip_candidates(segments)
        self.assertTrue(candidates)
        self.assertGreaterEqual(candidates[0]["score"], 0)
        self.assertLessEqual(candidates[0]["score"], 100)
    def test_empty_transcript_returns_no_candidates(self):
        from clip_ai import rank_clip_candidates
        self.assertEqual(rank_clip_candidates([]), [])
