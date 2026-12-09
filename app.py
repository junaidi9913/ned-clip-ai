"""NED Clip AI API — metadata inspection and authorized-file clip rendering MVP."""
import asyncio
import json
import math
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from fastapi import FastAPI, Form, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from youtube_utils import parse_youtube_url
from clip_ai import rank_clip_candidates
from gemini_video import analyze_video_with_gemini

ROOT = Path(__file__).parent


@lru_cache(maxsize=1)
def _get_whisper_model(model_name: str):
    """Keep one CPU Whisper model warm instead of reloading it for every request."""
    from faster_whisper import WhisperModel

    return WhisperModel(model_name, device="cpu", compute_type="int8")


def _transcribe_audio(audio_path: str, model_name: str):
    """Consume Whisper's lazy segment iterator off the event loop."""
    model = _get_whisper_model(model_name)
    segments_iter, info = model.transcribe(audio_path, beam_size=1, vad_filter=True)
    segments = [
        {"start": round(float(segment.start), 2),
         "end": round(float(segment.end), 2),
         "text": segment.text.strip()}
        for segment in segments_iter
        if segment.text.strip()
    ]
    return segments, getattr(info, "language", "unknown")

WEB_INDEX = ROOT / "web" / "index.html"
LOCAL_EDITOR = ROOT / "web" / "local-editor.html"
MAX_SOURCE_SECONDS = 600
_TRANSCRIPTION_SEMAPHORE = asyncio.Semaphore(1)
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_CLIP_SECONDS = 180
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/webm", "video/x-matroska", "application/octet-stream"}
ALLOWED_SUFFIXES = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

app = FastAPI(title="NED Clip AI")
app.mount("/vendor", StaticFiles(directory=ROOT / "web" / "vendor"), name="vendor")
_cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.get("/local-editor.html")
def local_editor():
    return FileResponse(LOCAL_EDITOR)


@app.get("/sw.js")
def service_worker():
    return FileResponse(ROOT / "web" / "sw.js", media_type="application/javascript")


@app.get("/manifest.webmanifest")
def web_manifest():
    return FileResponse(ROOT / "web" / "manifest.webmanifest", media_type="application/manifest+json")


def _probe_duration(path: Path) -> float:
    """Read media duration with ffprobe and reject malformed/unsupported inputs."""
    if shutil.which("ffprobe") is None:
        raise HTTPException(503, "FFprobe belum tersedia pada server ini.")
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=20, check=True,
        )
        duration = float(result.stdout.strip())
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(422, "Metadata durasi video tidak dapat dibaca.") from None
    if not math.isfinite(duration) or duration <= 0:
        raise HTTPException(422, "Durasi video tidak valid.")
    return duration


@app.get("/health")
def health():
    return {"status": "ok", "app": "NED Clip AI"}


@app.get("/")
def home():
    return FileResponse(WEB_INDEX)


@app.post("/api/inspect-youtube")
async def inspect_youtube(youtube_url: str = Form(...)):
    """Inspect public YouTube metadata only; never downloads video bytes."""
    try:
        video_id, canonical_url = parse_youtube_url(youtube_url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    endpoint = "https://www.youtube.com/oembed?" + urlencode({"url": canonical_url, "format": "json"})
    request = Request(endpoint, headers={"User-Agent": "NED-Clip-AI/0.1"})
    try:
        with urlopen(request, timeout=10) as response:
            metadata = json.loads(response.read(1_000_000).decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise HTTPException(404, "Metadata video tidak tersedia. Video mungkin privat, dihapus, atau membatasi embed.") from exc
        raise HTTPException(502, "YouTube belum dapat memberikan metadata. Coba lagi nanti.") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(502, "Tidak dapat menghubungi layanan metadata YouTube saat ini.") from exc
    return {
        "status": "metadata_ready", "video_id": video_id, "canonical_url": canonical_url,
        "title": metadata.get("title", "Judul tidak tersedia"),
        "author": metadata.get("author_name", "Kanal tidak tersedia"),
        "thumbnail_url": metadata.get("thumbnail_url"),
        "message": "Tautan berhasil diperiksa. Untuk membuat klip, unggah file video yang kamu miliki atau yang diberikan pemiliknya.",
        "next_step": "authorized_media_upload",
    }


@app.post("/api/create-clip")
async def create_clip(
    video: UploadFile = File(...),
    start_seconds: float = Form(...),
    end_seconds: float = Form(...),
    rights_confirmed: bool = Form(...),
    subtitles_json: str = Form("[]"),
):
    """Render a short vertical MP4 from a user-supplied, authorized video file."""
    if not rights_confirmed:
        raise HTTPException(400, "Konfirmasikan bahwa kamu memiliki hak atau izin untuk memproses video ini.")
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES or (video.content_type and video.content_type not in ALLOWED_VIDEO_TYPES):
        raise HTTPException(415, "Format video tidak didukung. Gunakan MP4, MOV, M4V, WEBM, atau MKV.")
    if (
        not math.isfinite(start_seconds)
        or not math.isfinite(end_seconds)
        or start_seconds < 0
        or end_seconds <= start_seconds
    ):
        raise HTTPException(400, "Waktu awal dan akhir klip tidak valid.")
    duration = end_seconds - start_seconds
    if duration > MAX_CLIP_SECONDS:
        raise HTTPException(400, f"Durasi satu klip maksimal {MAX_CLIP_SECONDS} detik.")
    if shutil.which("ffmpeg") is None:
        raise HTTPException(503, "Mesin FFmpeg belum tersedia pada server ini.")
    workdir = tempfile.mkdtemp(prefix="ned-clip-")
    source_path = Path(workdir) / f"source{suffix}"
    output_path = Path(workdir) / "ned-clip-vertical.mp4"
    total = 0
    try:
        with source_path.open("wb") as target:
            while True:
                chunk = await video.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Ukuran video maksimal 500 MB.")
                target.write(chunk)
        if total == 0:
            raise HTTPException(400, "File video kosong.")
        source_duration = _probe_duration(source_path)
        if source_duration > MAX_SOURCE_SECONDS:
            raise HTTPException(413, f"Durasi video sumber maksimal {MAX_SOURCE_SECONDS} detik.")
        if end_seconds > source_duration + 0.25:
            raise HTTPException(400, "Waktu akhir klip melebihi durasi video sumber.")
        try:
            subtitle_segments = json.loads(subtitles_json or "[]")
        except json.JSONDecodeError as exc:
            raise HTTPException(400, "Data subtitle tidak valid.") from exc
        if not isinstance(subtitle_segments, list) or len(subtitle_segments) > 5000:
            raise HTTPException(400, "Data subtitle tidak valid atau terlalu banyak.")
        subtitle_path = Path(workdir) / "captions.srt"
        subtitle_lines = []
        def srt_time(seconds):
            millis = max(0, int(round(seconds * 1000)))
            hours, remainder = divmod(millis, 3600000)
            minutes, remainder = divmod(remainder, 60000)
            secs, millis = divmod(remainder, 1000)
            return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"
        index = 1
        for item in subtitle_segments:
            if not isinstance(item, dict):
                continue
            try:
                seg_start, seg_end = float(item.get("start", 0)), float(item.get("end", 0))
                caption = str(item.get("text", "")).replace("-->", "→").replace("\r", " ").replace("\n", " ").strip()
            except (TypeError, ValueError):
                continue
            if not math.isfinite(seg_start) or not math.isfinite(seg_end):
                continue
            clip_start, clip_end = max(seg_start, start_seconds), min(seg_end, end_seconds)
            if not caption or clip_end <= clip_start:
                continue
            subtitle_lines.extend([str(index), f"{srt_time(clip_start-start_seconds)} --> {srt_time(clip_end-start_seconds)}", caption[:300], ""])
            index += 1
        has_subtitles = bool(subtitle_lines)
        if has_subtitles:
            subtitle_path.write_text("\n".join(subtitle_lines), encoding="utf-8")
        video_filter = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"
        if has_subtitles:
            escaped = str(subtitle_path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            video_filter += f",subtitles='{escaped}':force_style='FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=100'"
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", str(start_seconds), "-i", str(source_path), "-t", str(duration),
            "-map", "0:v:0", "-map", "0:a?", "-vf", video_filter,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(output_path),
        ]
        result = await run_in_threadpool(subprocess.run, command, capture_output=True, text=True, timeout=240)
        if result.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
            raise HTTPException(422, "Video gagal diproses. Periksa file sumber dan rentang waktunya.")
        return FileResponse(
            output_path, media_type="video/mp4", filename="NED-Clip-AI.mp4",
            background=BackgroundTask(shutil.rmtree, workdir, ignore_errors=True),
        )
    except HTTPException:
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(504, "Proses rendering melewati batas waktu. Coba klip yang lebih pendek.") from exc
    except Exception:
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    finally:
        await video.close()


@app.post("/api/analyze-video-gemini")
async def analyze_video_gemini(video: UploadFile = File(...), rights_confirmed: bool = Form(...)):
    """Analyze an authorized uploaded video with optional Gemini multimodal understanding."""
    if not rights_confirmed:
        raise HTTPException(400, "Konfirmasikan bahwa kamu memiliki hak atau izin untuk memproses video ini.")
    if not os.getenv("GEMINI_API_KEY", "").strip():
        raise HTTPException(503, "Gemini belum diaktifkan. Admin perlu menambahkan GEMINI_API_KEY pada environment server.")
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES or (video.content_type and video.content_type not in ALLOWED_VIDEO_TYPES):
        raise HTTPException(415, "Format video tidak didukung.")
    workdir = tempfile.mkdtemp(prefix="ned-gemini-")
    source_path = Path(workdir) / f"source{suffix}"
    total = 0
    try:
        with source_path.open("wb") as target:
            while True:
                chunk = await video.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Ukuran video maksimal 500 MB.")
                target.write(chunk)
        if total == 0:
            raise HTTPException(400, "File video kosong.")
        source_duration = await run_in_threadpool(_probe_duration, source_path)
        if source_duration > MAX_SOURCE_SECONDS:
            raise HTTPException(413, f"Durasi video sumber maksimal {MAX_SOURCE_SECONDS} detik.")
        mime_by_suffix = {
            ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime",
            ".webm": "video/webm", ".mkv": "video/x-matroska",
        }
        mime_type = mime_by_suffix.get(suffix, "video/mp4")
        try:
            result = await run_in_threadpool(
                analyze_video_with_gemini, str(source_path), mime_type
            )
        except TimeoutError as exc:
            raise HTTPException(504, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(502, str(exc)) from exc
        except Exception as exc:
            # Do not leak provider internals or API credentials into client responses.
            raise HTTPException(502, "Analisis Gemini gagal. Periksa konfigurasi API, kuota, dan format video server.") from exc
        bounded = []
        for candidate in result.get("candidates", []):
            if candidate["end"] > source_duration:
                continue
            bounded.append(candidate)
        result["candidates"] = bounded
        return result
    except HTTPException:
        raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        await video.close()


@app.post("/api/analyze-video")
async def analyze_video(video: UploadFile = File(...), rights_confirmed: bool = Form(...)):
    """Transcribe an authorized uploaded file and suggest timestamp windows."""
    if not rights_confirmed:
        raise HTTPException(400, "Konfirmasikan bahwa kamu memiliki hak atau izin untuk memproses video ini.")
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES or (video.content_type and video.content_type not in ALLOWED_VIDEO_TYPES):
        raise HTTPException(415, "Format video tidak didukung.")
    if shutil.which("ffmpeg") is None:
        raise HTTPException(503, "FFmpeg belum tersedia pada server ini.")
    workdir = tempfile.mkdtemp(prefix="ned-analyze-")
    source_path = Path(workdir) / f"source{suffix}"
    audio_path = Path(workdir) / "audio.wav"
    total = 0
    try:
        with source_path.open("wb") as target:
            while True:
                chunk = await video.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Ukuran video maksimal 500 MB.")
                target.write(chunk)
        if total == 0:
            raise HTTPException(400, "File video kosong.")
        source_duration = _probe_duration(source_path)
        if source_duration > MAX_SOURCE_SECONDS:
            raise HTTPException(413, f"Durasi video sumber maksimal {MAX_SOURCE_SECONDS} detik.")
        extract_command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source_path), "-vn", "-ac", "1", "-ar", "16000",
            str(audio_path),
        ]
        extract = await run_in_threadpool(
            subprocess.run, extract_command, capture_output=True, text=True, timeout=240
        )
        if extract.returncode != 0 or not audio_path.exists():
            raise HTTPException(422, "Audio video tidak dapat dibaca.")
        # Serialize CPU-heavy Whisper jobs; cancelling a thread await does not stop native inference.
        async with _TRANSCRIPTION_SEMAPHORE:
            segments, language = await run_in_threadpool(
                _transcribe_audio, str(audio_path), os.getenv("WHISPER_MODEL", "tiny")
            )
        if not segments:
            raise HTTPException(422, "Ucapan tidak terdeteksi. Pastikan video memiliki audio yang jelas.")
        return {
            "status": "analysis_ready",
            "language": language,
            "segments": segments,
            "candidates": rank_clip_candidates(segments),
            "message": "Transkripsi selesai. Skor kandidat adalah heuristik, bukan jaminan viral.",
        }
    except HTTPException:
        raise
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(504, "Analisis melewati batas waktu. Coba file lebih pendek.") from exc
    except Exception as exc:
        raise HTTPException(503, "Mesin transkripsi gagal dijalankan. Coba ulang atau gunakan file yang lebih pendek.") from exc
    finally:
        shutil.rmtree(workdir,ignore_errors=True)
        await video.close()
