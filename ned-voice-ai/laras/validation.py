"""Small, testable validation helpers for the NED Voice AI web layer."""

import uuid

MAX_TEXT_CHARS = 6000


def validate_narration(text: str) -> str:
    if not isinstance(text, str):
        raise ValueError("Teks narasi harus berupa teks.")
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Masukkan teks narasi terlebih dahulu.")
    if len(cleaned) > MAX_TEXT_CHARS:
        raise ValueError(f"Teks maksimal {MAX_TEXT_CHARS} karakter per proses.")
    return cleaned


def validate_file_id(file_id: str) -> str:
    try:
        return str(uuid.UUID(file_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("ID file tidak valid.") from exc
