import pytest
from fastapi.testclient import TestClient

from app import app


def test_health_check_remains_public_when_owner_auth_is_enabled(monkeypatch):
    monkeypatch.setenv("NED_REQUIRE_AUTH", "true")
    monkeypatch.delenv("NED_APP_USERNAME", raising=False)
    monkeypatch.delenv("NED_APP_PASSWORD", raising=False)
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200


def test_owner_routes_fail_closed_when_credentials_are_missing(monkeypatch):
    monkeypatch.setenv("NED_REQUIRE_AUTH", "true")
    monkeypatch.delenv("NED_APP_USERNAME", raising=False)
    monkeypatch.delenv("NED_APP_PASSWORD", raising=False)
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 503


def test_owner_routes_require_valid_basic_auth(monkeypatch):
    monkeypatch.setenv("NED_REQUIRE_AUTH", "true")
    monkeypatch.setenv("NED_APP_USERNAME", "single-owner")
    monkeypatch.setenv("NED_APP_PASSWORD", "test-only-password")
    with TestClient(app) as client:
        assert client.get("/").status_code == 401
        assert client.get("/", auth=("single-owner", "wrong-password")).status_code == 401
        assert client.get("/", auth=("single-owner", "test-only-password")).status_code == 200


def test_owner_auth_can_be_disabled_for_local_development(monkeypatch):
    monkeypatch.setenv("NED_REQUIRE_AUTH", "false")
    monkeypatch.delenv("NED_APP_USERNAME", raising=False)
    monkeypatch.delenv("NED_APP_PASSWORD", raising=False)
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
