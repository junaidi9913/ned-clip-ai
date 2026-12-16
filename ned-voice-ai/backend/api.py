"""Private ElevenLabs-style REST API for NED Voice AI.

Run with:
    NED_API_TOKEN='long-random-secret' uvicorn api:app --host 0.0.0.0 --port 7860

The model is loaded lazily on the first synthesis request. Voice files remain on
the server's persistent NED_VOICE_DIR and are never written to the source repo.
"""
import hmac
import io
import os
import re
import threading
import uuid
from pathlib import Path
from typing import Optional

import soundfile as sf
import torch
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

from audio_utils import normalize_reference_audio

MODEL_REPO = os.getenv("NED_MODEL_REPO", "grandhigh/Chatterbox-TTS-Indonesian")
CHECKPOINT_FILE = os.getenv("NED_CHECKPOINT_FILE", "t3_cfg.safetensors")
VOICE_DIR = Path(os.getenv("NED_VOICE_DIR", "data/voices"))
MAX_TEXT_CHARS = 1000
MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_REFERENCE_SECONDS = 30
MIN_REFERENCE_SECONDS = 1
VOICE_ID_RE = re.compile(r"^[0-9a-f]{32}$")

app = FastAPI(
    title="NED Voice API",
    version="1.0.0",
    description="Private Indonesian voice-cloning and text-to-speech API.",
)
_model = None
_model_lock = threading.Lock()
_generation_lock = threading.Lock()


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    # Optional natural-language direction, retained for future model adapters.
    # The current Chatterbox Indonesian checkpoint does not expose a verified
    # equivalent of ElevenLabs' full style-control API, so this is not applied.
    style: Optional[str] = Field(default=None, max_length=200)


def _require_auth(authorization: Optional[str]) -> None:
    expected = os.getenv("NED_API_TOKEN", "").strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="API belum dikonfigurasi. Atur NED_API_TOKEN di lingkungan server.",
        )
    supplied = authorization or ""
    if not supplied.startswith("Bearer ") or not hmac.compare_digest(
        supplied[7:].strip(), expected
    ):
        raise HTTPException(status_code=401, detail="Token API tidak valid.")


def _voice_path(voice_id: str) -> Path:
    if not VOICE_ID_RE.fullmatch(voice_id):
        raise HTTPException(status_code=404, detail="Profil suara tidak ditemukan.")
    return VOICE_DIR / f"{voice_id}.wav"


def _load_model():
    global _model
    if _model is not None:
        return _model
    with _model_lock:
        if _model is not None:
            return _model
        from chatterbox.tts import ChatterboxTTS

        requested = os.getenv("NED_DEVICE", "auto").lower()
        if requested == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        elif requested == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("NED_DEVICE=cuda tetapi CUDA tidak tersedia.")
        else:
            device = requested
        torch.set_num_threads(max(1, min(4, os.cpu_count() or 2)))
        model = ChatterboxTTS.from_pretrained(device=device)
        checkpoint = hf_hub_download(
            repo_id=MODEL_REPO,
            filename=CHECKPOINT_FILE,
        )
        state = load_file(checkpoint, device="cpu")
        model.t3.load_state_dict(state)
        model.t3.eval()
        _model = model
        return _model


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": _model is not None, "api_version": "1.0.0"}


@app.post("/v1/voices", status_code=201)
async def create_voice(
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(default=None),
):
    _require_auth(authorization)
    raw = await file.read(MAX_AUDIO_BYTES + 1)
    if not raw or len(raw) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio kosong atau melebihi batas 20 MB.")
    try:
        samples, sample_rate = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        duration = samples.shape[0] / sample_rate
        if duration < MIN_REFERENCE_SECONDS or duration > MAX_REFERENCE_SECONDS:
            raise ValueError(
                f"Durasi rekaman harus {MIN_REFERENCE_SECONDS}-{MAX_REFERENCE_SECONDS} detik."
            )
        rate, mono = normalize_reference_audio(
            sample_rate, samples, max_seconds=MAX_REFERENCE_SECONDS
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="File harus berupa audio WAV yang valid dengan durasi 1-30 detik.",
        ) from exc

    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    voice_id = uuid.uuid4().hex
    destination = _voice_path(voice_id)
    sf.write(destination, mono, rate, subtype="PCM_16")
    return {
        "voice_id": voice_id,
        "name": (Path(file.filename or "voice.wav").stem[:64] or "voice"),
        "sample_rate": rate,
        "duration_seconds": round(len(mono) / rate, 2),
        "status": "created",
    }


@app.get("/v1/voices")
def list_voices(authorization: Optional[str] = Header(default=None)):
    _require_auth(authorization)
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    voices = []
    for path in sorted(VOICE_DIR.glob("*.wav")):
        voice_id = path.stem
        if VOICE_ID_RE.fullmatch(voice_id) and path.is_file():
            info = sf.info(path)
            voices.append({
                "voice_id": voice_id,
                "sample_rate": info.samplerate,
                "duration_seconds": round(info.duration, 2),
                "status": "ready",
            })
    return {"voices": voices}


@app.get("/v1/voices/{voice_id}")
def get_voice(voice_id: str, authorization: Optional[str] = Header(default=None)):
    _require_auth(authorization)
    path = _voice_path(voice_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Profil suara tidak ditemukan.")
    info = sf.info(path)
    return {
        "voice_id": voice_id,
        "sample_rate": info.samplerate,
        "duration_seconds": round(info.duration, 2),
        "status": "ready",
    }


@app.delete("/v1/voices/{voice_id}")
def delete_voice(voice_id: str, authorization: Optional[str] = Header(default=None)):
    _require_auth(authorization)
    path = _voice_path(voice_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Profil suara tidak ditemukan.")
    path.unlink()
    return {"voice_id": voice_id, "status": "deleted"}


@app.post("/v1/text-to-speech/{voice_id}")
def text_to_speech(
    voice_id: str,
    request: SpeechRequest,
    authorization: Optional[str] = Header(default=None),
):
    _require_auth(authorization)
    voice_path = _voice_path(voice_id)
    if not voice_path.is_file():
        raise HTTPException(status_code=404, detail="Profil suara tidak ditemukan.")
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Teks tidak boleh kosong.")
    if request.style:
        # Do not pretend unsupported style controls are implemented.
        raise HTTPException(
            status_code=422,
            detail="Kontrol style belum didukung oleh adapter Chatterbox Indonesia saat ini.",
        )
    try:
        with _generation_lock:
            model = _load_model()
            generated = model.generate(text, audio_prompt_path=str(voice_path))
            audio = generated.detach().cpu().squeeze().numpy()
            if audio.ndim != 1 or audio.size == 0:
                raise RuntimeError("Model mengembalikan audio kosong atau format tidak valid.")
            buffer = io.BytesIO()
            sf.write(buffer, audio, model.sr, format="WAV", subtype="PCM_16")
            wav_bytes = buffer.getvalue()
    except HTTPException:
        raise
    except Exception as exc:
        print(f"NED Voice API generation error: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=503,
            detail="Generasi gagal. Periksa kapasitas RAM/GPU dan log server.",
        ) from exc
    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={"Content-Disposition": 'attachment; filename="ned-speech.wav"'},
    )
