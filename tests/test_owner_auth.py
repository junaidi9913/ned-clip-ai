import pytest

from owner_auth import (
    SESSION_SECONDS,
    _config,
    _same_origin,
    make_session,
    valid_session,
)


def test_session_is_signed_and_expires():
    token = make_session("s" * 40, now=1000)
    assert valid_session(token, "s" * 40, now=1001)
    assert not valid_session(token, "x" * 40, now=1001)
    assert not valid_session(token, "s" * 40, now=1000 + SESSION_SECONDS)
    assert not valid_session("not-a-token", "s" * 40, now=1001)


def test_session_rejects_expiry_too_far_in_future():
    far_future = make_session("s" * 40, now=1000 + 1)
    expires, signature = far_future.split(".", 1)
    forged = f"{int(expires) + SESSION_SECONDS + 1}.{signature}"
    assert not valid_session(forged, "s" * 40, now=1000)


def test_same_origin_requires_exact_host():
    assert _same_origin([
        (b"host", b"ned.example.com"),
        (b"origin", b"https://ned.example.com"),
    ])
    assert not _same_origin([
        (b"host", b"ned.example.com"),
        (b"origin", b"https://evil.example.com"),
    ])
    assert not _same_origin([(b"host", b"ned.example.com")])


def test_auth_configuration_fails_closed(monkeypatch):
    monkeypatch.setenv("NED_REQUIRE_AUTH", "true")
    monkeypatch.setenv("NED_AUTH_PASSWORD", "short")
    monkeypatch.setenv("NED_AUTH_SECRET", "short")
    with pytest.raises(RuntimeError):
        _config()


def test_auth_configuration_accepts_strong_values(monkeypatch):
    monkeypatch.setenv("NED_REQUIRE_AUTH", "true")
    monkeypatch.setenv("NED_AUTH_PASSWORD", "a-strong-owner-password")
    monkeypatch.setenv("NED_AUTH_SECRET", "s" * 48)
    assert _config() == (True, "a-strong-owner-password", "s" * 48)
