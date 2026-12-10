import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app


class OwnerAuthenticationTests(unittest.TestCase):
    def test_health_check_remains_public_when_owner_auth_is_enabled(self):
        with patch.dict(os.environ, {"NED_REQUIRE_AUTH": "true"}, clear=False):
            os.environ.pop("NED_APP_USERNAME", None)
            os.environ.pop("NED_APP_PASSWORD", None)
            with TestClient(app) as client:
                response = client.get("/health")
        self.assertEqual(response.status_code, 200)

    def test_owner_routes_fail_closed_when_credentials_are_missing(self):
        with patch.dict(os.environ, {"NED_REQUIRE_AUTH": "true"}, clear=False):
            os.environ.pop("NED_APP_USERNAME", None)
            os.environ.pop("NED_APP_PASSWORD", None)
            with TestClient(app) as client:
                response = client.get("/")
        self.assertEqual(response.status_code, 503)

    def test_owner_auth_protects_ui_api_and_file_routes(self):
        config = {
            "NED_REQUIRE_AUTH": "true",
            "NED_APP_USERNAME": "single-owner",
            "NED_APP_PASSWORD": "test-only-password",
        }
        protected_requests = [
            ("GET", "/"),
            ("GET", "/local-editor.html"),
            ("GET", "/sw.js"),
            ("GET", "/manifest.webmanifest"),
            ("GET", "/api/jobs/probe"),
            ("POST", "/api/jobs/probe/cancel"),
            ("GET", "/api/jobs/probe/download"),
        ]
        with patch.dict(os.environ, config, clear=False):
            with TestClient(app) as client:
                for method, path in protected_requests:
                    with self.subTest(method=method, path=path):
                        response = client.request(method, path)
                        self.assertEqual(response.status_code, 401)
                        self.assertIn("Basic", response.headers.get("www-authenticate", ""))

    def test_owner_routes_require_valid_basic_auth(self):
        config = {
            "NED_REQUIRE_AUTH": "true",
            "NED_APP_USERNAME": "single-owner",
            "NED_APP_PASSWORD": "test-only-password",
        }
        with patch.dict(os.environ, config, clear=False):
            with TestClient(app) as client:
                self.assertEqual(client.get("/", auth=("single-owner", "wrong-password")).status_code, 401)
                self.assertEqual(client.get("/", auth=("single-owner", "test-only-password")).status_code, 200)

    def test_owner_auth_can_be_disabled_for_local_development(self):
        with patch.dict(os.environ, {"NED_REQUIRE_AUTH": "false"}, clear=False):
            os.environ.pop("NED_APP_USERNAME", None)
            os.environ.pop("NED_APP_PASSWORD", None)
            with TestClient(app) as client:
                response = client.get("/")
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
