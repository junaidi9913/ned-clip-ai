import os
import tempfile
import threading
import time
from pathlib import Path

import gradio as gr
import soundfile as sf
import torch
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
from chatterbox.tts import ChatterboxTTS

MODEL_REPO = os.getenv("NED_MODEL_REPO", "grandhigh/Chatterbox-TTS-Indonesian")
CHECKPOINT_FILE = os.getenv("NED_CHECKPOINT_FILE", "t3_cfg.safetensors")
MAX_TEXT_CHARS = 500
MAX_AUDIO_BYTES = 15 * 1024 * 1024
MAX_REFERENCE_SECONDS = 30
OUTPUT_DIR = Path(tempfile.gettempdir()) / "ned_voice_ai_outputs"
OUTPUT_RETENTION_SECONDS = 2 * 60 * 60

_model = None
_model_lock = threading.Lock()
_generation_lock = threading.Lock()


def load_model():
    """Load once per worker. CPU is selected to avoid requiring paid GPU hardware."""
    global _model
    if _model is not None:
        return _model

    with _model_lock:
        if _model is not None:
            return _model

        torch.set_num_threads(max(1, min(4, os.cpu_count() or 2)))
        model = ChatterboxTTS.from_pretrained(device="cpu")
        checkpoint_path = hf_hub_download(
            repo_id=MODEL_REPO,
            filename=CHECKPOINT_FILE,
        )
        state = load_file(checkpoint_path, device="cpu")
        model.t3.load_state_dict(state)
        model.t3.eval()
        _model = model
        return _model


def validate_reference(audio_path):
    if not audio_path:
        raise gr.Error("Unggah rekaman suara milikmu terlebih dahulu.")
    path = Path(audio_path)
    if not path.is_file():
        raise gr.Error("File audio tidak ditemukan. Unggah ulang rekaman.")
    if path.stat().st_size > MAX_AUDIO_BYTES:
        raise gr.Error("Ukuran rekaman maksimal 15 MB.")
    try:
        info = sf.info(str(path))
    except Exception as exc:
        raise gr.Error("Audio tidak dapat dibaca. Coba WAV atau MP3 yang valid.") from exc
    if info.duration <= 0 or info.duration > MAX_REFERENCE_SECONDS:
        raise gr.Error("Durasi rekaman harus antara 1 dan 30 detik.")
    if info.channels > 2:
        raise gr.Error("Gunakan audio mono atau stereo.")
    return str(path)


def cleanup_old_outputs():
    """Best-effort cleanup of generated WAVs older than two hours."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = time.time() - OUTPUT_RETENTION_SECONDS
    for item in OUTPUT_DIR.glob("ned-voice-ai-*.wav"):
        try:
            if item.is_file() and item.stat().st_mtime < cutoff:
                item.unlink(missing_ok=True)
        except OSError:
            pass


def generate_voice(reference_audio, narration, consent):
    if not consent:
        raise gr.Error("Konfirmasi bahwa suara ini milikmu atau kamu memiliki izin tertulis.")
    if not narration or not narration.strip():
        raise gr.Error("Masukkan teks narasi terlebih dahulu.")
    narration = narration.strip()
    if len(narration) > MAX_TEXT_CHARS:
        raise gr.Error(f"Teks terlalu panjang. Maksimal {MAX_TEXT_CHARS} karakter per generasi.")

    reference_path = validate_reference(reference_audio)
    try:
        cleanup_old_outputs()
        with _generation_lock:
            model = load_model()
            wav = model.generate(narration, audio_prompt_path=reference_path)
            audio = wav.detach().cpu().squeeze().numpy()
            if audio.ndim != 1 or audio.size == 0:
                raise RuntimeError("Model mengembalikan audio kosong atau format yang tidak didukung.")
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            fd, output_path = tempfile.mkstemp(prefix="ned-voice-ai-", suffix=".wav", dir=str(OUTPUT_DIR))
            os.close(fd)
            sf.write(output_path, audio, model.sr, subtype="PCM_16")
        return output_path, output_path, "Selesai. Dengarkan hasilnya dan unduh WAV."
    except gr.Error:
        raise
    except Exception as exc:
        # Avoid returning secrets, paths, or full stack traces to the public UI.
        print(f"NED Voice AI generation error: {type(exc).__name__}: {exc}")
        raise gr.Error(
            "Generasi gagal. Model mungkin belum selesai dimuat atau kapasitas CPU/RAM hosting gratis tidak cukup. "
            "Periksa log Space untuk detail teknis."
        ) from exc


with gr.Blocks(title="NED Voice AI", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # NED Voice AI
        **Studio narasi Bahasa Indonesia dengan referensi suara milik sendiri.**

        Versi beta: pemrosesan berjalan di server hosting, bukan di RAM HP.
        """
    )
    with gr.Row():
        with gr.Column():
            reference = gr.Audio(
                label="Rekaman suara referensi (1–30 detik)",
                type="filepath",
                sources=["upload", "microphone"],
            )
            narration = gr.Textbox(
                label="Teks narasi Bahasa Indonesia",
                placeholder="Masukkan naskah yang ingin dibacakan...",
                lines=7,
                max_lines=10,
                max_length=MAX_TEXT_CHARS,
            )
            consent = gr.Checkbox(
                label="Saya pemilik suara ini atau memiliki izin untuk menggunakannya.",
                value=False,
            )
            generate = gr.Button("Buat narasi suara", variant="primary")
        with gr.Column():
            preview = gr.Audio(label="Pratinjau hasil", type="filepath")
            download = gr.File(label="Unduh hasil WAV")
            status = gr.Textbox(label="Status", interactive=False)
    generate.click(
        fn=generate_voice,
        inputs=[reference, narration, consent],
        outputs=[preview, download, status],
    )
    gr.Markdown(
        """
        **Privasi:** Jangan unggah suara orang lain tanpa izin. File referensi diproses untuk permintaan ini;
        jangan gunakan aplikasi publik untuk rekaman rahasia. Hindari menyimpan audio pribadi di repositori GitHub.
        """
    )

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=1).launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("PORT", "7860")),
    )
