import os
import unittest
from unittest.mock import patch

from owner_auth import (
    SESSION_SECONDS,
    _config,
    _same_origin,
    make_session,
    valid_session,
)


class OwnerAuthTests(unittest.TestCase):
    def test_session_is_signed_and_expires(self):
        token = make_session("s" * 40, now=1000)
        self.assertTrue(valid_session(token, "s" * 40, now=1001))
        self.assertFalse(valid_session(token, "x" * 40, now=1001))
        self.assertFalse(valid_session(token, "s" * 40, now=1000 + SESSION_SECONDS))
        self.assertFalse(valid_session("not-a-token", "s" * 40, now=1001))

    def test_session_rejects_expiry_too_far_in_future(self):
        token = make_session("s" * 40, now=1001)
        expires, signature = token.split(".", 1)
        forged = f"{int(expires) + SESSION_SECONDS + 1}.{signature}"
        self.assertFalse(valid_session(forged, "s" * 40, now=1000))

    def test_same_origin_requires_exact_host(self):
        self.assertTrue(_same_origin([
            (b"host", b"ned.example.com"),
            (b"origin", b"https://ned.example.com"),
        ]))
        self.assertFalse(_same_origin([
            (b"host", b"ned.example.com"),
            (b"origin", b"https://evil.example.com"),
        ]))
        self.assertFalse(_same_origin([(b"host", b"ned.example.com")]))

    def test_auth_configuration_fails_closed(self):
        env = {
            "NED_REQUIRE_AUTH": "true",
            "NED_AUTH_PASSWORD": "short",
            "NED_AUTH_SECRET": "short",
        }
        with patch.dict(os.environ, env, clear=False):
            with self.assertRaises(RuntimeError):
                _config()

    def test_auth_configuration_accepts_strong_values(self):
        env = {
            "NED_REQUIRE_AUTH": "true",
            "NED_AUTH_PASSWORD": "a-strong-owner-password",
            "NED_AUTH_SECRET": "s" * 48,
        }
        with patch.dict(os.environ, env, clear=False):
            self.assertEqual(
                _config(),
                (True, "a-strong-owner-password", "s" * 48),
            )


if __name__ == "__main__":
    unittest.main()
