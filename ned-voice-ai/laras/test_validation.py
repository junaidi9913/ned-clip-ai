import unittest
import uuid

from validation import validate_file_id, validate_narration


class ValidationTests(unittest.TestCase):
    def test_trims_narration(self):
        self.assertEqual(validate_narration("  Halo dunia.  "), "Halo dunia.")

    def test_rejects_empty_narration(self):
        with self.assertRaisesRegex(ValueError, "Masukkan teks"):
            validate_narration("   ")

    def test_rejects_overlong_narration(self):
        with self.assertRaisesRegex(ValueError, "maksimal"):
            validate_narration("a" * 6001)

    def test_accepts_uuid_file_id(self):
        value = str(uuid.uuid4())
        self.assertEqual(validate_file_id(value), value)

    def test_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            validate_file_id("../../etc/passwd")


if __name__ == "__main__":
    unittest.main()
