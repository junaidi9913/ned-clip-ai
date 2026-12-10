"""Single-owner password gate for private NED Clip AI deployments.

Enable with NED_REQUIRE_AUTH=true and set both NED_AUTH_PASSWORD and
NED_AUTH_SECRET to long, independently generated secrets.
"""
import hashlib
import hmac
import os
import time
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlsplit


COOKIE_NAME = "ned_owner_session"
SESSION_SECONDS = 12 * 60 * 60
LOGIN_WINDOW_SECONDS = 10 * 60
LOGIN_MAX_ATTEMPTS = 5
_LOGIN_ATTEMPTS = {}


def _config():
    required = os.getenv("NED_REQUIRE_AUTH", "false").strip().lower() in {"1", "true", "yes"}
    password = os.getenv("NED_AUTH_PASSWORD", "")
    secret = os.getenv("NED_AUTH_SECRET", "")
    if required and (len(password) < 14 or len(secret) < 32):
        raise RuntimeError(
            "NED_REQUIRE_AUTH=true requires NED_AUTH_PASSWORD (14+ chars) "
            "and NED_AUTH_SECRET (32+ chars)."
        )
    return required, password, secret


def validate_owner_auth_config() -> None:
    """Fail application startup when required owner credentials are absent or weak."""
    _config()


def _signature(secret: str, expires: int) -> str:
    message = f"ned-owner-session:{expires}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def make_session(secret: str, now: int | None = None) -> str:
    expires = int(now if now is not None else time.time()) + SESSION_SECONDS
    return f"{expires}.{_signature(secret, expires)}"


def valid_session(value: str, secret: str, now: int | None = None) -> bool:
    try:
        expires_text, supplied = value.split(".", 1)
        expires = int(expires_text)
    except (AttributeError, TypeError, ValueError):
        return False
    current = int(now if now is not None else time.time())
    if expires <= current or expires > current + SESSION_SECONDS:
        return False
    return hmac.compare_digest(supplied, _signature(secret, expires))


def _cookie_value(headers) -> str:
    raw = next((v.decode("latin1") for k, v in headers if k.lower() == b"cookie"), "")
    cookie = SimpleCookie()
    try:
        cookie.load(raw)
        return cookie[COOKIE_NAME].value if COOKIE_NAME in cookie else ""
    except Exception:
        return ""


def _same_origin(headers) -> bool:
    host = next((v.decode("latin1") for k, v in headers if k.lower() == b"host"), "")
    origin = next((v.decode("latin1") for k, v in headers if k.lower() == b"origin"), "")
    if not host or not origin:
        return False
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and parsed.netloc.lower() == host.lower()


def _login_allowed(client: str, now: int) -> bool:
    attempts = [stamp for stamp in _LOGIN_ATTEMPTS.get(client, []) if now - stamp < LOGIN_WINDOW_SECONDS]
    _LOGIN_ATTEMPTS[client] = attempts
    if len(_LOGIN_ATTEMPTS) > 1024:
        for key in list(_LOGIN_ATTEMPTS):
            if not _LOGIN_ATTEMPTS[key]:
                _LOGIN_ATTEMPTS.pop(key, None)
    return len(attempts) < LOGIN_MAX_ATTEMPTS


def _record_failure(client: str, now: int) -> None:
    _LOGIN_ATTEMPTS.setdefault(client, []).append(now)


def _response(send, status: int, body: bytes, headers=()):
    base = [
        (b"content-type", b"text/html; charset=utf-8"),
        (b"content-length", str(len(body)).encode("ascii")),
        (b"cache-control", b"no-store"),
        (b"x-content-type-options", b"nosniff"),
        (b"referrer-policy", b"same-origin"),
    ]
    base.extend(headers)

    async def emit():
        await send({"type": "http.response.start", "status": status, "headers": base})
        await send({"type": "http.response.body", "body": body})

    return emit()


_LOGIN_HTML = b"""<!doctype html>
<html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Masuk - NED Clip AI</title>
<style>
body{font:16px system-ui;background:#111827;color:#f9fafb;display:grid;place-items:center;min-height:90vh;margin:0}
main{width:min(90vw,360px);padding:28px;background:#1f2937;border-radius:16px}
input,button{box-sizing:border-box;width:100%;padding:14px;margin-top:12px;border-radius:9px;border:1px solid #4b5563;font:inherit}
input{background:#111827;color:white}button{background:#2563eb;color:white;border:0;font-weight:700}
p{color:#cbd5e1;line-height:1.5}
</style><main><h1>NED Clip AI</h1><p>Aplikasi pribadi. Masukkan kata sandi pemilik untuk melanjutkan.</p>
<form method="post" action="/login"><input type="password" name="password" autocomplete="current-password" required autofocus>
<button type="submit">Masuk</button></form></main></html>"""


class OwnerAuthMiddleware:
    """Protect every route except the minimal health check and login page."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        required, password, secret = _config()
        if not required:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "/")
        method = scope.get("method", "GET").upper()
        headers = scope.get("headers", [])

        if path == "/health" and method == "GET":
            await self.app(scope, receive, send)
            return

        if path == "/login" and method == "GET":
            await _response(send, 200, _LOGIN_HTML)()
            return

        if path == "/login" and method == "POST":
            if not _same_origin(headers):
                await _response(send, 403, b"Permintaan login ditolak.")()
                return
            client = (scope.get("client") or ("unknown", 0))[0]
            now = int(time.time())
            if not _login_allowed(client, now):
                await _response(send, 429, b"Terlalu banyak percobaan. Coba lagi dalam 10 menit.")()
                return
            chunks = []
            size = 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                size += len(chunk)
                if size > 8192:
                    await _response(send, 413, b"Form terlalu besar.")()
                    return
                chunks.append(chunk)
                if not message.get("more_body", False):
                    break
            form = parse_qs(b"".join(chunks).decode("utf-8", errors="replace"))
            supplied = form.get("password", [""])[0]
            if not hmac.compare_digest(supplied.encode("utf-8"), password.encode("utf-8")):
                _record_failure(client, now)
                await _response(send, 401, b"Kata sandi salah. Kembali dan coba lagi.")()
                return
            _LOGIN_ATTEMPTS.pop(client, None)
            secure = os.getenv("NED_COOKIE_SECURE", "true").strip().lower() not in {"0", "false", "no"}
            cookie = f"{COOKIE_NAME}={make_session(secret)}; Path=/; Max-Age={SESSION_SECONDS}; HttpOnly; SameSite=Strict"
            if secure:
                cookie += "; Secure"
            await _response(
                send, 303, b"",
                [(b"location", b"/"), (b"set-cookie", cookie.encode("ascii"))],
            )()
            return

        if path == "/login":
            await _response(send, 405, b"Metode tidak diizinkan.")()
            return

        if method not in {"GET", "HEAD", "OPTIONS"} and not _same_origin(headers):
            await _response(send, 403, b"Permintaan lintas situs ditolak.")()
            return

        session = _cookie_value(headers)
        if not valid_session(session, secret):
            if path.startswith("/api/") or method not in {"GET", "HEAD"}:
                body = b'{"detail":"Login pemilik diperlukan."}'
                async def emit_api():
                    await send({"type": "http.response.start", "status": 401, "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"cache-control", b"no-store"),
                    ]})
                    await send({"type": "http.response.body", "body": body})
                await emit_api()
            else:
                await _response(send, 303, b"", [(b"location", b"/login")])()
            return

        await self.app(scope, receive, send)
