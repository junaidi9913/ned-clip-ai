"""Strict parsing helpers for supported YouTube URL formats."""
import re
from urllib.parse import parse_qs, urlsplit

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


def parse_youtube_url(raw_url: str) -> tuple[str, str]:
    """Return (video_id, canonical_watch_url) or raise ValueError."""
    try:
        parsed = urlsplit((raw_url or "").strip())
        host = (parsed.hostname or "").lower()
        # Accessing .port can raise ValueError for malformed ports.
        port = parsed.port
    except (TypeError, ValueError):
        raise ValueError("Format tautan tidak valid.") from None

    if (
        parsed.scheme != "https"
        or host not in _ALLOWED_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or port is not None
    ):
        raise ValueError("Gunakan tautan HTTPS standar dari youtube.com atau youtu.be.")

    video_id = ""
    path_parts = [part for part in parsed.path.split("/") if part]
    if host == "youtu.be":
        if len(path_parts) == 1:
            video_id = path_parts[0]
    elif parsed.path == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
    elif len(path_parts) == 2 and path_parts[0] in {"shorts", "embed"}:
        video_id = path_parts[1]

    if not _VIDEO_ID.fullmatch(video_id):
        raise ValueError("ID video YouTube tidak dikenali. Periksa kembali tautannya.")

    return video_id, f"https://www.youtube.com/watch?v={video_id}"
