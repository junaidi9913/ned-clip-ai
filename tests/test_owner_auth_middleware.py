import asyncio
import os
import unittest
from unittest.mock import patch

from owner_auth import COOKIE_NAME, OwnerAuthMiddleware, _LOGIN_ATTEMPTS


class OwnerAuthMiddlewareTests(unittest.TestCase):
    def setUp(self):
        _LOGIN_ATTEMPTS.clear()
        self.env = {
            "NED_REQUIRE_AUTH": "true",
            "NED_AUTH_PASSWORD": "a-strong-owner-password",
            "NED_AUTH_SECRET": "z" * 48,
            "NED_COOKIE_SECURE": "false",
        }

    def call_middleware(self, path="/", method="GET", headers=(), body=b""):
        captured = []
        called_inner = []

        async def inner(scope, receive, send):
            called_inner.append(True)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        messages = [{"type": "http.request", "body": body, "more_body": False}]

        async def receive():
            return messages.pop(0) if messages else {"type": "http.disconnect"}

        async def send(message):
            captured.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "https",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": list(headers),
            "client": ("127.0.0.1", 12345),
            "server": ("ned.example.com", 443),
        }
        with patch.dict(os.environ, self.env, clear=False):
            asyncio.run(OwnerAuthMiddleware(inner)(scope, receive, send))
        return captured, called_inner

    def test_private_page_redirects_without_session(self):
        messages, called_inner = self.call_middleware()
        self.assertEqual(messages[0]["status"], 303)
        self.assertIn((b"location", b"/login"), messages[0]["headers"])
        self.assertFalse(called_inner)

    def test_api_returns_401_without_session(self):
        messages, called_inner = self.call_middleware(path="/api/jobs/example")
        self.assertEqual(messages[0]["status"], 401)
        self.assertFalse(called_inner)

    def test_health_is_public_and_login_works(self):
        health, health_inner = self.call_middleware(path="/health")
        self.assertEqual(health[0]["status"], 200)
        self.assertTrue(health_inner)

        body = b"password=a-strong-owner-password"
        login, login_inner = self.call_middleware(
            path="/login",
            method="POST",
            headers=[
                (b"host", b"ned.example.com"),
                (b"origin", b"https://ned.example.com"),
                (b"content-type", b"application/x-www-form-urlencoded"),
            ],
            body=body,
        )
        self.assertEqual(login[0]["status"], 303)
        self.assertFalse(login_inner)
        cookie_header = next(v for k, v in login[0]["headers"] if k == b"set-cookie")
        self.assertIn(COOKIE_NAME.encode(), cookie_header)
        self.assertIn(b"HttpOnly", cookie_header)
        self.assertIn(b"SameSite=Strict", cookie_header)

    def test_cross_origin_login_is_rejected(self):
        messages, called_inner = self.call_middleware(
            path="/login",
            method="POST",
            headers=[
                (b"host", b"ned.example.com"),
                (b"origin", b"https://attacker.example"),
            ],
            body=b"password=a-strong-owner-password",
        )
        self.assertEqual(messages[0]["status"], 403)
        self.assertFalse(called_inner)


if __name__ == "__main__":
    unittest.main()
