"""NED Clip AI API — YouTube link inspection MVP."""
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from fastapi import FastAPI, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from youtube_utils import parse_youtube_url

ROOT = Path(__file__).parent
STATIC_DIR = ROOT / "static"
STATIC_DIR.mkdir(exist_ok=True)

app = FastAPI(title="NED Clip AI")
_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health():
    return {"status": "ok", "app": "NED Clip AI"}


@app.get("/")
def home():
    from fastapi.responses import FileResponse

    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/inspect-youtube")
async def inspect_youtube(youtube_url: str = Form(...)):
    """Inspect public YouTube metadata only; never downloads video bytes."""
    try:
        video_id, canonical_url = parse_youtube_url(youtube_url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    endpoint = "https://www.youtube.com/oembed?" + urlencode(
        {"url": canonical_url, "format": "json"}
    )
    request = Request(endpoint, headers={"User-Agent": "NED-Clip-AI/0.1"})

    try:
        with urlopen(request, timeout=10) as response:
            metadata = json.loads(response.read(1_000_000).decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise HTTPException(
                404,
                "Metadata video tidak tersedia. Video mungkin privat, dihapus, atau membatasi embed.",
            ) from exc
        raise HTTPException(
            502, "YouTube belum dapat memberikan metadata. Coba lagi nanti."
        ) from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(
            502, "Tidak dapat menghubungi layanan metadata YouTube saat ini."
        ) from exc

    return {
        "status": "metadata_ready",
        "video_id": video_id,
        "canonical_url": canonical_url,
        "title": metadata.get("title", "Judul tidak tersedia"),
        "author": metadata.get("author_name", "Kanal tidak tersedia"),
        "thumbnail_url": metadata.get("thumbnail_url"),
        "message": (
            "Tautan berhasil diperiksa. Tahap analisis momen membutuhkan "
            "transkrip atau sumber media yang dapat diakses secara sah."
        ),
        "next_step": "authorized_transcript_or_media",
    }
