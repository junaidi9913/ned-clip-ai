"""Lightweight transcript-based clip candidate ranking for NED Clip AI.

Scores are heuristic relevance signals, not predictions of virality.
"""
import math
import re

HOOK_WORDS = {
    "lucu", "haha", "hahaha", "serius", "ternyata", "gila", "astaga",
    "wow", "kenapa", "bagaimana", "rahasia", "jangan", "salah", "benar",
    "mengejutkan", "unik", "aneh", "bahaya", "penting", "percaya",
    "impossible", "amazing", "funny", "secret", "why", "how", "wait", "what",
}
REACTION_WORDS = {"haha", "hahaha", "waduh", "aduh", "loh", "lho", "kok", "wow"}
FILLER_WORDS = {"eee", "em", "anu", "jadi", "nah", "oke", "okay", "ya", "kan"}


def _valid_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def rank_clip_candidates(segments, target_seconds=35, max_candidates=5):
    """Rank non-overlapping transcript windows; safely ignore malformed segments."""
    target_seconds = _valid_number(target_seconds)
    if target_seconds is None or not 12 <= target_seconds <= 180:
        raise ValueError("target_seconds must be between 12 and 180")

    try:
        max_candidates = int(max_candidates)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("max_candidates must be an integer") from None
    if not 1 <= max_candidates <= 20:
        raise ValueError("max_candidates must be between 1 and 20")

    if not isinstance(segments, (list, tuple)):
        return []

    clean = []
    for item in segments:
        if not isinstance(item, dict):
            continue
        start = _valid_number(item.get("start", 0))
        end = _valid_number(item.get("end", 0))
        if start is None or end is None or start < 0 or end <= start:
            continue
        text = re.sub(r"\\s+", " ", str(item.get("text", ""))).strip()
        if text:
            clean.append({"start": start, "end": end, "text": text})

    clean.sort(key=lambda item: (item["start"], item["end"]))
    candidates = []
    for first in range(len(clean)):
        start = clean[first]["start"]
        window = []
        for segment in clean[first:]:
            if segment["end"] - start > target_seconds:
                break
            window.append(segment)
        if not window:
            continue

        end = max(item["end"] for item in window)
        if end - start < min(12, target_seconds * 0.45):
            continue
        transcript = " ".join(item["text"] for item in window)
        words = re.findall(r"\\w+", transcript.lower())
        if len(words) < 12:
            continue

        unique_ratio = len(set(words)) / len(words)
        hooks = sum(word in HOOK_WORDS for word in words)
        reactions = sum(word in REACTION_WORDS for word in words)
        fillers = sum(word in FILLER_WORDS for word in words)
        duration_minutes = max((end - start) / 60, 0.1)
        density = min(len(words) / duration_minutes, 180) / 180
        score = round(min(100, max(0, 38 + hooks * 5 + reactions * 3
                                  + unique_ratio * 12 + density * 12 - fillers * 1.5)))

        candidates.append({
            "start": round(start, 2),
            "end": round(end, 2),
            "duration": round(end - start, 2),
            "score": score,
            "score_type": "transcript_heuristic",
            "reason": "Kepadatan percakapan, variasi kata, dan kata pemancing perhatian.",
            "transcript": transcript[:1200],
        })

    candidates.sort(key=lambda item: (-item["score"], item["start"]))
    selected = []
    for candidate in candidates:
        if all(candidate["end"] <= chosen["start"]
               or candidate["start"] >= chosen["end"] for chosen in selected):
            selected.append(candidate)
        if len(selected) >= max_candidates:
            break
    return selected
