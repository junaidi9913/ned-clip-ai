import unittest

from clip_ai import rank_clip_candidates


class ClipCandidateRankingTests(unittest.TestCase):
    def test_keeps_setup_and_reaction_in_same_candidate(self):
        segments = [
            {"start": 0, "end": 5, "text": "Kenapa saya datang paling pagi ke kantor?"},
            {"start": 5.4, "end": 10, "text": "Karena bos bilang hari ini ada kejutan besar."},
            {"start": 10.3, "end": 16, "text": "Ternyata kejutannya cuma saya yang disuruh lembur, waduh!"},
        ]

        candidates = rank_clip_candidates(segments, target_seconds=30, max_candidates=5)
        complete_story = next(
            item for item in candidates
            if "datang paling pagi" in item["transcript"]
            and "disuruh lembur" in item["transcript"]
        )

        self.assertEqual(complete_story["start"], 0)
        self.assertGreaterEqual(complete_story["duration"], 12)
        self.assertIn("reaksi", complete_story["reason"])
        self.assertEqual(complete_story["score_type"], "transcript_heuristic")

    def test_returns_distinct_non_overlapping_suggestions(self):
        segments = [
            {"start": 0, "end": 7, "text": "Kenapa semua orang panik ketika lampu kantor tiba-tiba mati?"},
            {"start": 7.2, "end": 15, "text": "Ternyata direktur sedang mencari saklar dan malah masuk gudang, astaga!"},
            {"start": 40, "end": 47, "text": "Saya pikir rapat hari ini akan berlangsung sangat serius."},
            {"start": 47.2, "end": 55, "text": "Tetapi presentasinya malah menampilkan foto kucing, semua tertawa!"},
        ]

        candidates = rank_clip_candidates(segments, target_seconds=24, max_candidates=5)
        self.assertGreaterEqual(len(candidates), 2)
        for index, left in enumerate(candidates):
            for right in candidates[index + 1:]:
                overlap = min(left["end"], right["end"]) - max(left["start"], right["start"])
                self.assertLessEqual(
                    overlap,
                    min(left["duration"], right["duration"]) * 0.35,
                )

    def test_ignores_malformed_segments_and_sorts_timestamps(self):
        segments = [
            {"start": 5, "end": 10, "text": "Bagaimana mungkin kejadian lucu ini bisa terjadi?"},
            {"start": float("nan"), "end": 12, "text": "invalid"},
            {"start": 0, "end": 5, "text": "Tadi pagi saya melihat sesuatu yang sangat aneh."},
            {"start": 8, "end": 8, "text": "invalid duration"},
            None,
        ]

        candidates = rank_clip_candidates(segments, target_seconds=20)
        self.assertTrue(candidates)
        self.assertTrue(all(item["start"] >= 0 for item in candidates))
        self.assertTrue(all(item["end"] > item["start"] for item in candidates))

    def test_rejects_invalid_limits(self):
        with self.assertRaises(ValueError):
            rank_clip_candidates([], target_seconds=5)
        with self.assertRaises(ValueError):
            rank_clip_candidates([], max_candidates=0)

    def test_empty_or_non_list_input_returns_no_candidates(self):
        self.assertEqual(rank_clip_candidates(None), [])
        self.assertEqual(rank_clip_candidates([]), [])


if __name__ == "__main__":
    unittest.main()
