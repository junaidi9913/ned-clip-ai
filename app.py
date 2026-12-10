"""NED Clip AI API — metadata inspection and authorized-file clip rendering MVP."""
import asyncio
import base64
import secrets
import json
import logging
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

from fastapi import FastAPI, Form, HTTPException, UploadFile, File, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from youtube_utils import parse_youtube_url
from clip_ai import rank_clip_candidates
from job_store import JobStore, QueueFullError
from job_maintenance import await_with_heartbeat, cleanup_orphan_workdirs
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
# Per-process limits. Multi-worker deployments need a shared queue/limiter.
MAX_CONCURRENT_MEDIA_JOBS = max(1, int(os.getenv("NED_MAX_CONCURRENT_MEDIA_JOBS", "2")))
MAX_CONCURRENT_RENDER_JOBS = max(1, int(os.getenv("NED_MAX_CONCURRENT_RENDER_JOBS", "1")))
CAPACITY_WAIT_SECONDS = max(1, int(os.getenv("NED_CAPACITY_WAIT_SECONDS", "30")))
MIN_FREE_DISK_BYTES = max(64 * 1024 * 1024, int(os.getenv("NED_MIN_FREE_DISK_BYTES", str(1024 * 1024 * 1024))))
_MEDIA_SEMAPHORE = asyncio.Semaphore(MAX_CONCURRENT_MEDIA_JOBS)
_RENDER_SEMAPHORE = asyncio.Semaphore(MAX_CONCURRENT_RENDER_JOBS)


async def _acquire_slot(semaphore: asyncio.Semaphore, label: str):
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=CAPACITY_WAIT_SECONDS)
    except asyncio.TimeoutError:
        raise HTTPException(503, f"Server sedang sibuk memproses {label}. Coba lagi sebentar.",
                            headers={"Retry-After": "15"}) from None


async def _render_capacity():
    await _acquire_slot(_MEDIA_SEMAPHORE, "video")
    try:
        await _acquire_slot(_RENDER_SEMAPHORE, "render")
    except Exception:
        _MEDIA_SEMAPHORE.release()
        raise
    try:
        yield
    finally:
        _RENDER_SEMAPHORE.release()
        _MEDIA_SEMAPHORE.release()


async def _analysis_capacity():
    await _acquire_slot(_MEDIA_SEMAPHORE, "video")
    try:
        yield
    finally:
        _MEDIA_SEMAPHORE.release()


def _ensure_disk_space(required_bytes: int = 0, storage_path=None):
    free_bytes = shutil.disk_usage(storage_path or tempfile.gettempdir()).free
    if free_bytes - required_bytes < MIN_FREE_DISK_BYTES:
        raise HTTPException(507, "Penyimpanan server hampir penuh. Coba lagi setelah ruang tersedia.")


def _write_upload_chunk(target, chunk: bytes, total: int, storage_path=None):
    if total > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Ukuran video maksimal 500 MB.")
    _ensure_disk_space(len(chunk), storage_path)
    target.write(chunk)

ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/webm", "video/x-matroska", "application/octet-stream"}
ALLOWED_SUFFIXES = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

app = FastAPI(title="NED Clip AI")

# Optional single-owner HTTP Basic authentication. Enable it on every hosted deployment.
def _owner_auth_enabled():
    return os.getenv("NED_REQUIRE_AUTH", "false").strip().lower() in {"1", "true", "yes", "on"}


@app.middleware("http")
async def require_single_owner(request, call_next):
    # Render's health probe must remain reachable without credentials.
    if request.url.path == "/health" or not _owner_auth_enabled():
        return await call_next(request)

    expected_user = os.getenv("NED_APP_USERNAME", "")
    expected_password = os.getenv("NED_APP_PASSWORD", "")
    challenge = {'WWW-Authenticate': 'Basic realm="NED Clip AI", charset="UTF-8"'}
    if not expected_user or not expected_password:
        return JSONResponse(
            status_code=503,
            content={"detail": "Owner authentication is enabled but not configured."},
        )

    scheme, separator, encoded = request.headers.get("authorization", "").partition(" ")
    if not separator or scheme.lower() != "basic":
        return JSONResponse(status_code=401, content={"detail": "Authentication required."}, headers=challenge)
    try:
        decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
        supplied_user, colon, supplied_password = decoded.partition(":")
    except (ValueError, UnicodeDecodeError):
        supplied_user, colon, supplied_password = "", "", ""
    valid = (
        bool(colon)
        and secrets.compare_digest(supplied_user.encode("utf-8"), expected_user.encode("utf-8"))
        and secrets.compare_digest(supplied_password.encode("utf-8"), expected_password.encode("utf-8"))
    )
    if not valid:
        return JSONResponse(status_code=401, content={"detail": "Invalid owner credentials."}, headers=challenge)
    return await call_next(request)

JOB_ROOT = Path(os.getenv("NED_JOB_ROOT", str(ROOT / "data" / "jobs")))
JOB_ROOT.mkdir(parents=True, exist_ok=True)
JOB_STORE = JobStore(os.getenv("NED_JOB_DB", str(ROOT / "data" / "ned-jobs.sqlite3")))
_ACTIVE_JOB_PROCESSES = {}
JOB_RETENTION_SECONDS = max(3600, int(os.getenv("NED_JOB_RETENTION_SECONDS", "86400")))
MAX_PENDING_RENDER_JOBS = max(1, int(os.getenv("NED_MAX_PENDING_RENDER_JOBS", "5")))


def _cleanup_expired_jobs():
    for item in JOB_STORE.prune_expired(JOB_RETENTION_SECONDS):
        job_dir = Path(item["input_path"]).resolve().parent
        try:
            job_dir.relative_to(JOB_ROOT.resolve())
        except ValueError:
            continue
        shutil.rmtree(job_dir, ignore_errors=True)
    removed = cleanup_orphan_workdirs(
        JOB_ROOT, JOB_STORE.all_media_paths(), min_age_seconds=3600
    )
    if removed:
        logger.info("Removed %s abandoned job directory/directories", len(removed))


def _public_job(job):
    if job is None:
        return None
    return {
        "id": job["id"], "kind": job["kind"], "state": job["state"],
        "progress": job["progress"], "created_at": job["created_at"],
        "updated_at": job["updated_at"], "started_at": job["started_at"],
        "finished_at": job["finished_at"], "error_code": job["error_code"],
        "cancel_requested": job["cancel_requested"],
        "download_url": f"/api/jobs/{job['id']}/download" if job["state"] == "succeeded" and job["kind"] == "render" else None,
    }


def _subtitle_srt_content(segments, clip_start, clip_end):
    """Build clip-relative SRT captions from timestamped source transcript segments."""
    if not isinstance(segments, list) or len(segments) > 5000:
        raise ValueError("Invalid subtitle segment list")

    def srt_time(seconds):
        millis = max(0, int(round(seconds * 1000)))
        hours, remainder = divmod(millis, 3600000)
        minutes, remainder = divmod(remainder, 60000)
        secs, millis = divmod(remainder, 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

    lines = []
    index = 1
    for item in segments:
        if not isinstance(item, dict):
            continue
        try:
            seg_start = float(item.get("start", 0))
            seg_end = float(item.get("end", 0))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(seg_start) or not math.isfinite(seg_end):
            continue
        caption = str(item.get("text", "")).replace("-->", "→")
        caption = caption.replace("\r", " ").replace("\n", " ")
        caption = caption.replace("{", "(").replace("}", ")").strip()[:300]
        start = max(seg_start, clip_start)
        end = min(seg_end, clip_end)
        if not caption or end <= start:
            continue
        lines.extend([
            str(index),
            f"{srt_time(start - clip_start)} --> {srt_time(end - clip_start)}",
            caption,
            "",
        ])
        index += 1
    return "\n".join(lines)


def _subtitle_video_filter(subtitle_path):
    escaped = str(subtitle_path).replace("\\\\", "\\\\\\\\").replace(":", "\\\\:").replace("'", "\\\\'")
    return (
        f"subtitles='{escaped}':force_style='FontName=Arial,FontSize=18,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,"
        "Outline=2,Shadow=1,Alignment=2,MarginV=100'"
    )


async def _execute_analysis_job(job):
    """Extract audio and run Whisper as a durable, cancellable background job."""
    source_path = Path(job["input_path"])
    workdir = source_path.parent
    audio_path = workdir / "audio.wav"
    output_path = Path(job["output_path"])
    process = None
    try:
        if JOB_STORE.cancel_requested(job["id"]):
            JOB_STORE.finish(job["id"], "cancelled")
            return
        JOB_STORE.update_progress(job["id"], 5)
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source_path), "-vn", "-ac", "1", "-ar", "16000",
            str(audio_path),
        ]
        process = await asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
        )
        _ACTIVE_JOB_PROCESSES[job["id"]] = process
        try:
            await asyncio.wait_for(process.wait(), timeout=240)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            JOB_STORE.finish(job["id"], "failed", "ANALYSIS_TIMEOUT")
            return
        if JOB_STORE.cancel_requested(job["id"]):
            JOB_STORE.finish(job["id"], "cancelled")
            return
        if process.returncode != 0 or not audio_path.is_file():
            JOB_STORE.finish(job["id"], "failed", "AUDIO_EXTRACTION_FAILED")
            return
        JOB_STORE.update_progress(job["id"], 30)
        async with _TRANSCRIPTION_SEMAPHORE:
            segments, language = await await_with_heartbeat(
                run_in_threadpool(
                    _transcribe_audio, str(audio_path), job["params"].get("model", "tiny")
                ),
                lambda: JOB_STORE.touch(job["id"]),
                interval_seconds=5,
            )
        if JOB_STORE.cancel_requested(job["id"]):
            JOB_STORE.finish(job["id"], "cancelled")
            return
        if not segments:
            JOB_STORE.finish(job["id"], "failed", "NO_SPEECH_DETECTED")
            return
        result = {
            "status": "analysis_ready",
            "language": language,
            "segments": segments,
            "candidates": rank_clip_candidates(segments),
            "message": "Transkripsi selesai. Skor kandidat adalah heuristik, bukan jaminan viral.",
        }
        temporary = output_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        temporary.replace(output_path)
        JOB_STORE.finish(job["id"], "succeeded")
    except asyncio.CancelledError:
        if process is not None and process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        JOB_STORE.requeue_after_shutdown(job["id"])
        raise
    except Exception:
        logger.exception("Analysis job failed: %s", job["id"])
        JOB_STORE.finish(job["id"], "failed", "ANALYSIS_WORKER_ERROR")
    finally:
        _ACTIVE_JOB_PROCESSES.pop(job["id"], None)


async def _execute_render_job(job):
    params = job["params"]
    duration = float(params["end_seconds"]) - float(params["start_seconds"])
    subtitle_segments = params.get("subtitles", [])
    subtitle_path = Path(job["input_path"]).parent / "captions.srt"
    subtitle_content = _subtitle_srt_content(
        subtitle_segments, float(params["start_seconds"]), float(params["end_seconds"])
    )
    video_filter = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"
    if subtitle_content:
        subtitle_path.write_text(subtitle_content, encoding="utf-8")
        video_filter += "," + _subtitle_video_filter(subtitle_path)
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostats",
        "-progress", "pipe:1", "-y", "-ss", str(params["start_seconds"]),
        "-i", job["input_path"], "-t", str(duration),
        "-map", "0:v:0", "-map", "0:a?", "-vf", video_filter,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        job["output_path"],
    ]
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
        )
        _ACTIVE_JOB_PROCESSES[job["id"]] = process
        while True:
            if JOB_STORE.cancel_requested(job["id"]):
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
                await process.wait()
                JOB_STORE.finish(job["id"], "cancelled")
                return
            try:
                line = await asyncio.wait_for(process.stdout.readline(), timeout=1.0)
            except asyncio.TimeoutError:
                if process.returncode is not None:
                    break
                JOB_STORE.touch(job["id"])
                continue
            if not line:
                break
            decoded = line.decode("utf-8", errors="ignore").strip()
            if decoded.startswith("out_time_ms="):
                try:
                    elapsed = int(decoded.split("=", 1)[1]) / 1_000_000
                    JOB_STORE.update_progress(job["id"], int(elapsed / max(duration, 0.1) * 95))
                except ValueError:
                    pass
        await process.wait()
        if JOB_STORE.cancel_requested(job["id"]):
            JOB_STORE.finish(job["id"], "cancelled")
        elif process.returncode == 0 and Path(job["output_path"]).is_file() and Path(job["output_path"]).stat().st_size > 1000:
            JOB_STORE.finish(job["id"], "succeeded")
        else:
            JOB_STORE.finish(job["id"], "failed", "RENDER_FAILED")
    except asyncio.CancelledError:
        if process is not None and process.returncode is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        JOB_STORE.requeue_after_shutdown(job["id"])
        raise
    except Exception:
        if process is not None and process.returncode is None:
            process.kill()
            await process.wait()
        JOB_STORE.finish(job["id"], "failed", "WORKER_ERROR")
    finally:
        _ACTIVE_JOB_PROCESSES.pop(job["id"], None)


logger = logging.getLogger("ned_clip_ai.worker")


async def _job_worker():
    last_cleanup = 0.0
    last_recovery = 0.0
    while True:
        now = asyncio.get_running_loop().time()
        if now - last_recovery >= 5:
            JOB_STORE.recover_interrupted()
            last_recovery = now
        if now - last_cleanup >= 3600:
            _cleanup_expired_jobs()
            last_cleanup = now
        job = JOB_STORE.claim_next()
        if job is None:
            await asyncio.sleep(0.5)
            continue
        if job["kind"] == "analysis":
            await _execute_analysis_job(job)
        elif job["kind"] == "render":
            await _execute_render_job(job)
        else:
            JOB_STORE.finish(job["id"], "failed", "UNKNOWN_JOB_KIND")


async def _supervise_job_worker():
    """Restart the queue loop after unexpected failures instead of silently losing it."""
    retry_delay = 1
    while True:
        try:
            await _job_worker()
            raise RuntimeError("Render worker exited unexpectedly")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Render worker crashed; restarting in %s second(s)", retry_delay)
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 30)


@app.on_event("startup")
async def _start_job_worker():
    JOB_STORE.recover_interrupted()
    _cleanup_expired_jobs()
    app.state.job_worker_task = asyncio.create_task(_supervise_job_worker())


@app.on_event("shutdown")
async def _stop_job_worker():
    task = getattr(app.state, "job_worker_task", None)
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


@app.post("/api/jobs/render")
async def enqueue_render_job(
    video: UploadFile = File(None),
    start_seconds: float = Form(...),
    end_seconds: float = Form(...),
    rights_confirmed: bool = Form(...),
    subtitles_json: str = Form("[]"),
    analysis_job_id: str = Form(""),
):
    if not rights_confirmed:
        raise HTTPException(400, "Konfirmasikan bahwa kamu memiliki hak atau izin untuk memproses video ini.")
    analysis_job = None
    if analysis_job_id:
        analysis_job = JOB_STORE.get(analysis_job_id)
        if analysis_job is None or analysis_job.get("kind") != "analysis" or analysis_job.get("state") != "succeeded":
            raise HTTPException(404, "Hasil analisis tidak ditemukan atau belum selesai. Jalankan analisis kembali.")
        source_path = Path(analysis_job["input_path"]).resolve()
        try:
            source_path.relative_to(JOB_ROOT.resolve())
        except ValueError:
            raise HTTPException(400, "Lokasi sumber analisis tidak valid.") from None
        if not source_path.is_file():
            raise HTTPException(410, "File sumber analisis sudah tidak tersedia. Unggah dan analisis video kembali.")
        suffix = source_path.suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(415, "Format video sumber tidak didukung.")
    else:
        if video is None:
            raise HTTPException(400, "Pilih video atau gunakan hasil analisis yang masih tersimpan.")
        suffix = Path(video.filename or "").suffix.lower()
        if suffix not in ALLOWED_SUFFIXES or (video.content_type and video.content_type not in ALLOWED_VIDEO_TYPES):
            raise HTTPException(415, "Format video tidak didukung.")
    if (not math.isfinite(start_seconds) or not math.isfinite(end_seconds)
            or start_seconds < 0 or end_seconds <= start_seconds or end_seconds - start_seconds > MAX_CLIP_SECONDS):
        raise HTTPException(400, "Rentang waktu klip tidak valid.")
    if shutil.which("ffmpeg") is None:
        raise HTTPException(503, "Mesin FFmpeg belum tersedia.")
    JOB_ROOT.mkdir(parents=True, exist_ok=True)
    if JOB_STORE.pending_count() >= MAX_PENDING_RENDER_JOBS:
        raise HTTPException(429, "Antrean render sedang penuh. Tunggu pekerjaan sebelumnya selesai.",
                            headers={"Retry-After": "30"})
    job_id = __import__("uuid").uuid4().hex
    workdir = JOB_ROOT / job_id
    workdir.mkdir(parents=True, exist_ok=False)
    source_path = workdir / f"source{suffix}"
    output_path = workdir / "NED-Clip-AI.mp4"
    total = 0
    try:
        if analysis_job is not None:
            analysis_source = Path(analysis_job["input_path"])
            source_size = analysis_source.stat().st_size
            _ensure_disk_space(source_size, JOB_ROOT)
            await run_in_threadpool(shutil.copy2, analysis_source, source_path)
            total = source_size
        else:
            _ensure_disk_space(MAX_UPLOAD_BYTES, JOB_ROOT)
            with source_path.open("wb") as target:
                while True:
                    chunk = await video.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    _write_upload_chunk(target, chunk, total, JOB_ROOT)
            if total == 0:
                raise HTTPException(400, "File video kosong.")
        try:
            subtitle_segments = json.loads(subtitles_json or "[]")
        except json.JSONDecodeError:
            raise HTTPException(400, "Data subtitle tidak valid.") from None
        if not isinstance(subtitle_segments, list) or len(subtitle_segments) > 5000:
            raise HTTPException(400, "Data subtitle tidak valid atau terlalu banyak.")
        source_duration = await run_in_threadpool(_probe_duration, source_path)
        if source_duration > MAX_SOURCE_SECONDS or end_seconds > source_duration + 0.25:
            raise HTTPException(400, "Rentang klip melebihi durasi sumber atau video terlalu panjang.")
        try:
            job = JOB_STORE.enqueue("render", source_path, output_path, {
                "start_seconds": start_seconds, "end_seconds": end_seconds,
                "subtitles": subtitle_segments,
            }, max_pending=MAX_PENDING_RENDER_JOBS)
        except QueueFullError:
            raise HTTPException(429, "Antrean render sedang penuh. Tunggu pekerjaan sebelumnya selesai.",
                                headers={"Retry-After": "30"}) from None
        return {"status": "queued", "job": _public_job(job)}
    except Exception:
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    finally:
        if video is not None:
            await video.close()


@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str):
    job = JOB_STORE.get(job_id)
    if job is None:
        raise HTTPException(404, "Pekerjaan tidak ditemukan.")
    payload = {"job": _public_job(job)}
    if job["kind"] == "analysis" and job["state"] == "succeeded":
        try:
            payload["result"] = json.loads(Path(job["output_path"]).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise HTTPException(500, "Hasil analisis tidak dapat dibaca.") from None
    return payload


@app.post("/api/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    job = JOB_STORE.request_cancel(job_id)
    if job is None:
        raise HTTPException(404, "Pekerjaan tidak ditemukan.")
    process = _ACTIVE_JOB_PROCESSES.get(job_id)
    if process and process.returncode is None:
        try:
            process.terminate()
        except ProcessLookupError:
            pass
    return {"job": _public_job(JOB_STORE.get(job_id))}


@app.get("/api/jobs/{job_id}/download")
def download_job(job_id: str):
    job = JOB_STORE.get(job_id)
    if job is None:
        raise HTTPException(404, "Pekerjaan tidak ditemukan.")
    if job["kind"] != "render":
        raise HTTPException(400, "Pekerjaan ini tidak menghasilkan file MP4.")
    if job["state"] != "succeeded" or not Path(job["output_path"]).is_file():
        raise HTTPException(409, "Hasil video belum siap diunduh.")
    return FileResponse(job["output_path"], media_type="video/mp4", filename="NED-Clip-AI.mp4")
app.mount("/vendor", StaticFiles(directory=ROOT / "web" / "vendor"), name="vendor")
_cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip() and origin.strip() != "*"]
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
    _capacity: None = Depends(_render_capacity),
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
    _ensure_disk_space(MAX_UPLOAD_BYTES)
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
                _write_upload_chunk(target, chunk, total)
        if total == 0:
            raise HTTPException(400, "File video kosong.")
        source_duration = await run_in_threadpool(_probe_duration, source_path)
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


@app.post("/api/jobs/analyze")
async def enqueue_analysis_job(video: UploadFile = File(...), rights_confirmed: bool = Form(...)):
    """Persist an authorized source upload and queue transcription for background processing."""
    if not rights_confirmed:
        raise HTTPException(400, "Konfirmasikan bahwa kamu memiliki hak atau izin untuk memproses video ini.")
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES or (video.content_type and video.content_type not in ALLOWED_VIDEO_TYPES):
        raise HTTPException(415, "Format video tidak didukung.")
    if shutil.which("ffmpeg") is None:
        raise HTTPException(503, "FFmpeg belum tersedia pada server ini.")
    JOB_ROOT.mkdir(parents=True, exist_ok=True)
    if JOB_STORE.pending_count() >= MAX_PENDING_RENDER_JOBS:
        raise HTTPException(429, "Antrean pemrosesan sedang penuh. Tunggu pekerjaan sebelumnya selesai.",
                            headers={"Retry-After": "30"})
    _ensure_disk_space(MAX_UPLOAD_BYTES, JOB_ROOT)
    workdir = JOB_ROOT / ("analysis-" + __import__("uuid").uuid4().hex)
    workdir.mkdir(parents=True, exist_ok=False)
    source_path = workdir / f"source{suffix}"
    output_path = workdir / "analysis.json"
    total = 0
    try:
        with source_path.open("wb") as target:
            while True:
                chunk = await video.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                _write_upload_chunk(target, chunk, total, JOB_ROOT)
        if total == 0:
            raise HTTPException(400, "File video kosong.")
        duration = await run_in_threadpool(_probe_duration, source_path)
        if duration > MAX_SOURCE_SECONDS:
            raise HTTPException(413, f"Durasi video sumber maksimal {MAX_SOURCE_SECONDS} detik.")
        try:
            job = JOB_STORE.enqueue("analysis", source_path, output_path, {
                "model": os.getenv("WHISPER_MODEL", "tiny"),
                "source_duration": duration,
            }, max_pending=MAX_PENDING_RENDER_JOBS)
        except QueueFullError:
            raise HTTPException(429, "Antrean pemrosesan sedang penuh. Coba lagi nanti.",
                                headers={"Retry-After": "30"}) from None
        return {"status": "queued", "job": _public_job(job)}
    except Exception:
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    finally:
        await video.close()


