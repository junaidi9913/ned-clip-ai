import os
import unittest

os.environ.setdefault("NED_LOGIN_USER", "ned-test")
os.environ.setdefault("NED_LOGIN_PASSWORD", "test-password-123456")
os.environ.setdefault("LARAS_TOKEN", "test-engine-token")

from fastapi.testclient import TestClient
from webapp import app

client = TestClient(app)


class WebAppSecurityTests(unittest.TestCase):
    def test_health_is_available_without_login(self):
        response = client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])

    def test_home_requires_login(self):
        response = client.get("/")
        self.assertEqual(response.status_code, 401)

    def test_home_loads_with_valid_login(self):
        response = client.get("/", auth=("ned-test", "test-password-123456"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("NED Voice AI", response.text)

    def test_generate_rejects_request_without_saved_voice(self):
        response = client.post(
            "/api/generate",
            auth=("ned-test", "test-password-123456"),
            json={"text": "Halo dunia", "takes": 1},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("suara referensi", response.json()["detail"].lower())

    def test_status_rejects_wrong_password(self):
        response = client.get("/api/status", auth=("ned-test", "wrong-password"))
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
