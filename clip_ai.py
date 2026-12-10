"""Transcript-based clip candidate ranking for NED Clip AI.

Scores are explainable heuristic signals, not predictions of virality.
"""
import math
import re

HOOK_WORDS = {
    "lucu", "haha", "hahaha", "serius", "ternyata", "gila", "astaga",
    "wow", "kenapa", "bagaimana", "rahasia", "jangan", "salah", "benar",
    "mengejutkan", "unik", "aneh", "bahaya", "penting", "percaya",
    "impossible", "amazing", "funny", "secret", "why", "how", "wait", "what",
}
REACTION_WORDS = {
    "haha", "hahaha", "waduh", "aduh", "loh", "lho", "kok", "wow",
    "astaga", "gila", "serius",
}
FILLER_WORDS = {"eee", "em", "anu", "jadi", "nah", "oke", "okay", "ya", "kan"}
END_PUNCTUATION = (".", "!", "?", "…")


def _valid_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _normalise_segments(segments):
    """Return chronologically ordered, safe transcript segments."""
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
        text = re.sub(r"\s+", " ", str(item.get("text", ""))).strip()
        if text:
            clean.append({"start": start, "end": end, "text": text})
    clean.sort(key=lambda item: (item["start"], item["end"]))
    return clean


def _score_window(window):
    transcript = " ".join(item["text"] for item in window).strip()
    words = re.findall(r"\w+", transcript.lower())
    if len(words) < 12:
        return None

    start = window[0]["start"]
    end = max(item["end"] for item in window)
    duration = end - start
    if duration <= 0:
        return None

    unique_ratio = len(set(words)) / len(words)
    hooks = sum(word in HOOK_WORDS for word in words)
    reactions = sum(word in REACTION_WORDS for word in words)
    fillers = sum(word in FILLER_WORDS for word in words)
    opening_words = words[:8]
    opening_hook = any(word in HOOK_WORDS for word in opening_words)
    opening_question = "?" in window[0]["text"] or any(
        word in {"kenapa", "mengapa", "bagaimana", "why", "how"} for word in opening_words
    )
    closing_text = window[-1]["text"].rstrip()
    closing_reaction = any(word in REACTION_WORDS for word in words[-8:])
    complete_ending = closing_text.endswith(END_PUNCTUATION)
    words_per_minute = len(words) / max(duration / 60, 0.1)
    density = min(words_per_minute / 180, 1)

    score = (
        30
        + min(hooks, 5) * 3.5
        + min(reactions, 3) * 4
        + unique_ratio * 10
        + density * 8
        + (7 if opening_hook else 0)
        + (5 if opening_question else 0)
        + (7 if closing_reaction else 0)
        + (5 if complete_ending else 0)
        - min(fillers, 8) * 1.25
    )
    score = round(min(100, max(0, score)))

    signals = []
    if opening_hook or opening_question:
        signals.append("pembuka menarik")
    if reactions:
        signals.append("ada respons/reaksi")
    if complete_ending:
        signals.append("ujung kalimat utuh")
    if not signals:
        signals.append("percakapan cukup padat dan bervariasi")

    return {
        "start": round(start, 2),
        "end": round(end, 2),
        "duration": round(duration, 2),
        "score": score,
        "score_type": "transcript_heuristic",
        "reason": "Kandidat dipilih karena " + ", ".join(signals) + ".",
        "transcript": transcript[:1200],
    }


def rank_clip_candidates(segments, target_seconds=35, max_candidates=5):
    """Rank non-overlapping windows while retaining nearby setup and payoff context."""
    target_seconds = _valid_number(target_seconds)
    if target_seconds is None or not 12 <= target_seconds <= 180:
        raise ValueError("target_seconds must be between 12 and 180")

    try:
        max_candidates = int(max_candidates)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("max_candidates must be an integer") from None
    if not 1 <= max_candidates <= 20:
        raise ValueError("max_candidates must be between 1 and 20")

    clean = _normalise_segments(segments)
    if not clean:
        return []

    min_duration = min(12, target_seconds * 0.45)
    candidates = []
    seen = set()

    for first in range(len(clean)):
        # If a window begins on a reaction/punchline, also evaluate a version
        # that includes up to two nearby setup segments.
        possible_firsts = [first]
        earlier = first - 1
        while earlier >= 0 and len(possible_firsts) < 3:
            gap = clean[earlier + 1]["start"] - clean[earlier]["end"]
            if gap > 2.0:
                break
            possible_firsts.append(earlier)
            earlier -= 1

        for actual_first in possible_firsts:
            start = clean[actual_first]["start"]
            window = []
            for segment in clean[actual_first:]:
                if segment["end"] - start > target_seconds:
                    break
                window.append(segment)
                end = max(item["end"] for item in window)
                if end - start < min_duration:
                    continue
                candidate = _score_window(window)
                if candidate is None:
                    continue
                identity = (candidate["start"], candidate["end"])
                if identity not in seen:
                    seen.add(identity)
                    candidates.append(candidate)

    candidates.sort(key=lambda item: (-item["score"], item["start"], -item["duration"]))
    selected = []
    for candidate in candidates:
        # Suggestions must be strictly non-overlapping so the owner can review
        # each moment independently and the legacy API contract remains intact.
        overlaps = any(
            min(candidate["end"], chosen["end"]) > max(candidate["start"], chosen["start"])
            for chosen in selected
        )
        if not overlaps:
            selected.append(candidate)
        if len(selected) >= max_candidates:
            break
    return selected
