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
