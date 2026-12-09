import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as ned_app
from clip_ai import rank_clip_candidates
from youtube_utils import parse_youtube_url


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

    def test_empty_transcript_has_no_candidates(self):
        self.assertEqual(rank_clip_candidates([]), [])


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


if __name__ == "__main__":
    unittest.main()
