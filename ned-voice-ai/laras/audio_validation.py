"""Strict validation for WAV files returned by the synthesis engine."""
from array import array
from io import BytesIO
import math
import sys
import wave


def validate_generated_wav(data: bytes) -> dict:
    """Accept only non-silent mono PCM16/24 kHz WAV output from Laras."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 44:
        raise ValueError("Audio terlalu kecil atau bukan WAV yang valid.")
    try:
        with wave.open(BytesIO(data), "rb") as wav:
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            sample_rate = wav.getframerate()
            frames = wav.getnframes()
            compression = wav.getcomptype()
            raw = wav.readframes(frames)
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError("Header atau data WAV rusak.") from exc

    if compression != "NONE":
        raise ValueError("WAV harus menggunakan PCM tanpa kompresi.")
    if channels != 1 or sample_width != 2 or sample_rate != 24000:
        raise ValueError("Format audio tidak sesuai: wajib mono PCM16 24 kHz.")
    if frames < 2400 or frames > 24_000 * 900:
        raise ValueError("Durasi audio di luar batas 0,1 detik sampai 15 menit.")
    if len(raw) != frames * sample_width * channels:
        raise ValueError("Data WAV terpotong.")

    samples = array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        raise ValueError("Audio tidak berisi sampel.")

    peak = max(abs(value) for value in samples)
    square_sum = sum(value * value for value in samples)
    rms = math.sqrt(square_sum / len(samples))
    if peak < 50 or rms < 10:
        raise ValueError("Hasil sintesis hening atau terlalu pelan; audio ditolak.")
    clipped = sum(1 for value in samples if abs(value) >= 32760)
    if clipped / len(samples) > 0.001:
        raise ValueError("Hasil sintesis mengalami clipping berlebihan.")

    return {
        "duration_seconds": round(frames / sample_rate, 2),
        "sample_rate": sample_rate,
        "channels": channels,
        "sample_width_bits": sample_width * 8,
        "peak_dbfs": round(20 * math.log10(max(peak, 1) / 32767), 2),
        "rms_dbfs": round(20 * math.log10(max(rms, 1) / 32767), 2),
        "clipped_sample_ratio": round(clipped / len(samples), 6),
    }
