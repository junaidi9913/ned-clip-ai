"""Authenticated mobile web wrapper for the Laras Indonesian TTS engine."""

import hmac
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from audio_validation import validate_generated_wav
from validation import validate_file_id, validate_narration

DATA_DIR = Path(os.getenv("NED_DATA_DIR", "/data"))
VOICE_DIR = DATA_DIR / "ref"
OUTPUT_DIR = DATA_DIR / "out"
VOICE_PATH = VOICE_DIR / "user-voice.wav"
LARAS_URL = os.getenv("LARAS_URL", "http://laras:8080").rstrip("/")
LARAS_TOKEN = os.getenv("LARAS_TOKEN", "")
LOGIN_USER = os.getenv("NED_LOGIN_USER", "")
LOGIN_PASSWORD = os.getenv("NED_LOGIN_PASSWORD", "")
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_SUFFIXES = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm", ".mp4"}

if not LOGIN_USER or not LOGIN_PASSWORD or not LARAS_TOKEN:
    raise RuntimeError("NED_LOGIN_USER, NED_LOGIN_PASSWORD, and LARAS_TOKEN must be set.")

app = FastAPI(title="NED Voice AI", docs_url=None, redoc_url=None)
security = HTTPBasic()


def require_login(credentials: HTTPBasicCredentials = Depends(security)):
    user_ok = hmac.compare_digest(credentials.username.encode(), LOGIN_USER.encode())
    pass_ok = hmac.compare_digest(credentials.password.encode(), LOGIN_PASSWORD.encode())
    if not (user_ok and pass_ok):
        from fastapi import status
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login NED Voice AI tidak valid.",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def run_ffprobe(path: Path) -> float:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            check=True, capture_output=True, text=True, timeout=20,
        )
        return float(result.stdout.strip())
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        raise HTTPException(400, "File audio tidak dapat dibaca. Coba WAV, MP3, atau rekam ulang.") from exc


@app.get("/healthz")
async def healthz():
    return {"ok": True, "app": "ned-voice-ai"}


@app.get("/", response_class=HTMLResponse)
async def home(_user: str = Depends(require_login)):
    return HTMLResponse((Path(__file__).parent / "index.html").read_text(encoding="utf-8"))


@app.get("/api/status")
async def status(_user: str = Depends(require_login)):
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    engine_ready = False
    engine_version = None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
            response = await client.get(f"{LARAS_URL}/health")
        if response.status_code == 200:
            health = response.json()
            engine_ready = health.get("ok") is True
            engine_version = health.get("version")
    except (httpx.HTTPError, ValueError):
        pass
    return {
        "ok": True,
        "voice_ready": VOICE_PATH.is_file(),
        "engine_ready": engine_ready,
        "engine_version": engine_version,
    }


@app.post("/api/reference")
async def upload_reference(file: UploadFile = File(...), _user: str = Depends(require_login)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, "Format audio belum didukung. Gunakan WAV, MP3, M4A, OGG, FLAC, atau rekaman browser.")
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    fd, raw_name = tempfile.mkstemp(prefix="ned-ref-", suffix=suffix, dir=str(VOICE_DIR))
    os.close(fd)
    raw_path = Path(raw_name)
    normalized_tmp = VOICE_DIR / f".{uuid.uuid4().hex}.wav"
    total = 0
    try:
        with raw_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Ukuran rekaman maksimal 20 MB.")
                out.write(chunk)
        if total == 0:
            raise HTTPException(400, "File rekaman kosong.")
        duration = run_ffprobe(raw_path)
        if duration < 1:
            raise HTTPException(400, "Rekaman minimal 1 detik.")
        if duration > 60:
            raise HTTPException(400, "Rekaman maksimal 60 detik; engine akan memakai bagian suara awal hingga 15 detik.")
        try:
            subprocess.run(
                ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(raw_path),
                 "-t", "15", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
                 str(normalized_tmp)],
                check=True, capture_output=True, timeout=45,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            raise HTTPException(400, "Konversi rekaman gagal. Coba file audio lain.") from exc
        if not normalized_tmp.is_file() or normalized_tmp.stat().st_size < 1000:
            raise HTTPException(400, "Audio hasil konversi kosong.")
        os.replace(normalized_tmp, VOICE_PATH)
        return {"ok": True, "message": "Referensi suara tersimpan di server pribadi.", "duration_seconds": round(min(duration, 15), 1)}
    finally:
        await file.close()
        raw_path.unlink(missing_ok=True)
        normalized_tmp.unlink(missing_ok=True)


@app.post("/api/generate")
async def generate(payload: dict, _user: str = Depends(require_login)):
    if not VOICE_PATH.is_file():
        raise HTTPException(400, "Rekam atau unggah suara referensi terlebih dahulu.")
    try:
        narration = validate_narration(payload.get("text"))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        takes = int(payload.get("takes", 3))
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, "Pilihan kualitas tidak valid.") from exc
    if takes not in (1, 3):
        raise HTTPException(400, "Pilih mode cepat (1 take) atau kualitas (3 take).")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = time.time() - 12 * 60 * 60
    for old in OUTPUT_DIR.glob("*.wav"):
        try:
            if old.stat().st_mtime < cutoff:
                old.unlink(missing_ok=True)
        except OSError:
            pass

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=15.0)) as client:
            response = await client.post(
                f"{LARAS_URL}/tts",
                json={"text": narration, "voice": str(VOICE_PATH), "takes": takes},
                headers={"Authorization": f"Bearer {LARAS_TOKEN}"},
            )
        if response.status_code != 200:
            detail = response.text[:500] if response.text else "Engine TTS menolak permintaan."
            raise HTTPException(502, f"Mesin suara gagal ({response.status_code}): {detail}")
        try:
            audio_info = validate_generated_wav(response.content)
        except ValueError as exc:
            raise HTTPException(502, f"Hasil mesin suara ditolak: {exc}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Mesin suara belum siap atau koneksi internal terputus.") from exc

    file_id = str(uuid.uuid4())
    output_path = OUTPUT_DIR / f"{file_id}.wav"
    output_path.write_bytes(response.content)
    return {
        "ok": True,
        "file_id": file_id,
        "duration": response.headers.get("x-duration") or str(audio_info["duration_seconds"]),
        "audio_info": audio_info,
        "wer": response.headers.get("x-wer"),
        "preview_url": f"/api/audio/{file_id}",
        "download_url": f"/api/audio/{file_id}?download=1",
    }


@app.get("/api/audio/{file_id}")
async def audio(file_id: str, download: int = 0, _user: str = Depends(require_login)):
    try:
        safe_id = validate_file_id(file_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    path = OUTPUT_DIR / f"{safe_id}.wav"
    if not path.is_file():
        raise HTTPException(404, "Audio tidak ditemukan atau sudah dibersihkan.")
    disposition = "attachment" if download else "inline"
    return FileResponse(path, media_type="audio/wav", filename=f"ned-narasi-{safe_id[:8]}.wav", content_disposition_type=disposition)
