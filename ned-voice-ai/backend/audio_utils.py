"""Audio input validation and normalization helpers for NED Voice AI."""

import numbers

import numpy as np


def normalize_reference_audio(sample_rate, samples, max_seconds=30):
    """Return (sample_rate, mono_float32) or raise ValueError for invalid audio."""
    if not isinstance(sample_rate, numbers.Integral) or sample_rate <= 0:
        raise ValueError("Sample rate audio tidak valid.")
    sample_rate = int(sample_rate)
    samples = np.asarray(samples)
    if samples.ndim not in (1, 2) or samples.size == 0:
        raise ValueError("Audio kosong atau memiliki format kanal yang tidak didukung.")
    if samples.ndim == 2 and samples.shape[1] not in (1, 2):
        raise ValueError("Gunakan audio mono atau stereo.")
    if not np.issubdtype(samples.dtype, np.number) or not np.isfinite(samples).all():
        raise ValueError("Audio berisi data yang tidak valid.")
    duration = samples.shape[0] / sample_rate
    if duration < 1 or duration > max_seconds:
        raise ValueError(f"Durasi rekaman harus antara 1 dan {max_seconds} detik.")
    if samples.ndim == 2:
        if samples.shape[1] == 2:
            samples = samples.mean(axis=1)
        else:
            samples = samples[:, 0]
    if np.issubdtype(samples.dtype, np.integer):
        info = np.iinfo(samples.dtype)
        scale = float(max(abs(info.min), abs(info.max)))
        samples = samples.astype(np.float32) / scale
    else:
        samples = samples.astype(np.float32, copy=False)
    return sample_rate, np.clip(samples, -1.0, 1.0)
