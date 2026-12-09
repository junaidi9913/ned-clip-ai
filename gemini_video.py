"""Optional Gemini multimodal video analysis for NED Clip AI.

The API key is read only on the server. Uploaded source files are temporary and
remote Gemini files are deleted after analysis whenever possible.
"""
import json
import os
import time
from pathlib import Path


def analyze_video_with_gemini(video_path: str, mime_type: str = "video/mp4") -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Gemini belum diaktifkan. Tambahkan GEMINI_API_KEY pada environment server.")

    from google import genai
    from google.genai import types

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    client = genai.Client(api_key=api_key)
    uploaded = None
    try:
        uploaded = client.files.upload(
            file=str(Path(video_path)),
            config=types.UploadFileConfig(mime_type=mime_type),
        )
        deadline = time.monotonic() + int(os.getenv("GEMINI_FILE_TIMEOUT_SECONDS", "240"))
        while getattr(uploaded, "state", None) and uploaded.state.name == "PROCESSING":
            if time.monotonic() >= deadline:
                raise TimeoutError("Gemini terlalu lama memproses file video.")
            time.sleep(3)
            uploaded = client.files.get(name=uploaded.name)

        state = getattr(uploaded, "state", None)
        if state and state.name == "FAILED":
            raise RuntimeError("Gemini gagal memproses file video.")

        prompt = """
Kamu adalah analis video untuk aplikasi clipping short-form NED Clip AI.
Analisis video yang diberikan secara visual dan audio. Cari maksimal 5 momen
yang layak dijadikan klip pendek karena lucu, mengejutkan, emosional,
informatif, inspiratif, atau memiliki payoff yang jelas.
Jangan mengarang kejadian. Timestamp harus mengacu pada waktu asli video.
Setiap momen harus memiliki konteks yang cukup, hook, payoff, dan akhir yang
tidak terpotong. Hindari bagian kosong, intro panjang, dan kalimat yang
kehilangan konteks. Jika tidak ada momen kuat, kembalikan candidates kosong.
Balas HANYA JSON sesuai skema:
{
 "summary": "ringkasan singkat video",
 "candidates": [
  {
   "start": 12.5,
   "end": 42.0,
   "category": "humor|informative|emotional|surprising|inspiring|other",
   "score": 0,
   "hook": "alasan pembuka menarik",
   "payoff": "apa hasil atau inti momennya",
   "reason": "alasan memilih momen",
   "visual_evidence": "hal yang benar-benar terlihat atau terdengar"
  }
 ]
}
Skor 0-100 adalah penilaian editorial, bukan prediksi viral. Maksimum durasi
setiap kandidat 90 detik. Pastikan start >= 0 dan end > start.
"""
        response = client.models.generate_content(
            model=model,
            contents=[uploaded, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        raw = getattr(response, "text", "") or ""
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("candidates", []), list):
            raise ValueError("Format jawaban Gemini tidak sesuai.")
        clean = []
        for item in data.get("candidates", [])[:5]:
            if not isinstance(item, dict):
                continue
            try:
                start, end = float(item.get("start")), float(item.get("end"))
                score = max(0, min(100, int(float(item.get("score", 0)))))
            except (TypeError, ValueError, OverflowError):
                continue
            if start < 0 or end <= start or end - start > 90:
                continue
            clean.append({
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": round(end - start, 2),
                "score": score,
                "category": str(item.get("category", "other"))[:40],
                "hook": str(item.get("hook", ""))[:300],
                "payoff": str(item.get("payoff", ""))[:500],
                "reason": str(item.get("reason", ""))[:700],
                "visual_evidence": str(item.get("visual_evidence", ""))[:700],
                "score_type": "gemini_multimodal_editorial",
            })
        return {
            "status": "gemini_analysis_ready",
            "model": model,
            "summary": str(data.get("summary", ""))[:1200],
            "candidates": clean,
            "message": "Analisis multimodal Gemini selesai. Skor adalah penilaian editorial, bukan jaminan viral.",
        }
    finally:
        if uploaded is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                # Remote cleanup is best-effort; never mask the analysis result.
                pass
