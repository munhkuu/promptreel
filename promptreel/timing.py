"""Timing math: align narration words to TTS word timings, time each shot, and group captions."""
from __future__ import annotations

import difflib
import re


def norm_words(text: str) -> list[str]:
    """Lowercase word tokens without punctuation; 'fifty-nine' -> ['fifty', 'nine'], "didn't" -> ['didnt']."""
    text = text.lower().replace("’", "'").replace("'", "")
    return re.findall(r"[a-z0-9]+", text)


def merge_punct(tokens: list[dict]) -> list[dict]:
    """Kokoro gives punctuation as separate tokens; glue them onto the previous word.
    tokens: [{text, start, end}] -> words: [{id, text, start, end}]"""
    words: list[dict] = []
    for t in tokens:
        txt = t["text"]
        if not txt:
            continue
        if not re.search(r"[A-Za-z0-9]", txt):
            if words:
                words[-1]["text"] += txt
            continue
        s = t["start"] if t["start"] is not None else (words[-1]["end"] if words else 0.0)
        e = t["end"] if t["end"] is not None else s + 0.25
        words.append({"text": txt, "start": float(s), "end": float(e)})
    return [{"id": f"w{i}", "text": w["text"], "start": round(w["start"], 3), "end": round(max(w["end"], w["start"] + 0.05), 3)} for i, w in enumerate(words)]


def token_times(words: list[dict]) -> list[tuple[str, float, float]]:
    """Flatten TTS words into normalized tokens, each carrying its word's start/end."""
    out = []
    for w in words:
        for tok in norm_words(w["text"]):
            out.append((tok, w["start"], w["end"]))
    return out


def align_starts(script_tokens: list[str], words: list[dict]) -> list[float]:
    """Start time for every script token. Matched tokens take the TTS time; unmatched ones are interpolated."""
    tt = token_times(words)
    sm = difflib.SequenceMatcher(a=script_tokens, b=[t[0] for t in tt], autojunk=False)
    times: list[float | None] = [None] * len(script_tokens)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            times[a + k] = tt[b + k][1]
    # interpolate gaps between known times
    known = [(i, t) for i, t in enumerate(times) if t is not None]
    end = words[-1]["end"] if words else 0.0
    if not known:
        n = max(1, len(script_tokens))
        return [end * i / n for i in range(len(script_tokens))]
    for i in range(len(times)):
        if times[i] is None:
            prev = max(((j, t) for j, t in known if j < i), default=(-1, 0.0))
            nxt = min(((j, t) for j, t in known if j > i), default=(len(times), end))
            f = (i - prev[0]) / (nxt[0] - prev[0])
            times[i] = prev[1] + (nxt[1] - prev[1]) * f
    for i in range(1, len(times)):  # monotonic
        times[i] = max(times[i], times[i - 1])
    return times  # type: ignore[return-value]


def duration(words: list[dict], tail: float) -> float:
    return round((words[-1]["end"] if words else 0.0) + tail, 2)


def shot_times(shots: list[dict], words: list[dict], dur: float) -> list[tuple[float, float]]:
    """(t0, t1) per shot: a shot starts when its first word is spoken; the first starts at 0, the last ends at dur."""
    counts = [len(norm_words(s["say"])) for s in shots]
    tokens = norm_words(" ".join(s["say"] for s in shots))
    starts = align_starts(tokens, words)
    out, k = [], 0
    for c in counts:
        out.append(starts[k] if k < len(starts) else dur)
        k += c
    out[0] = 0.0
    bounds = out + [dur]
    return [(round(bounds[i], 3), round(max(bounds[i + 1], bounds[i]), 3)) for i in range(len(shots))]


def merge_short(shots: list[dict], min_len: float) -> list[dict]:
    """Gentle editing: fold any shot shorter than min_len into its neighbour (the earlier one when possible)."""
    shots = [dict(s) for s in shots]
    changed = True
    while changed and len(shots) > 1:
        changed = False
        for i, s in enumerate(shots):
            if s["t1"] - s["t0"] < min_len:
                j = i - 1 if i > 0 else i + 1
                keep, drop = (shots[j], s)
                keep["t0"], keep["t1"] = min(keep["t0"], drop["t0"]), max(keep["t1"], drop["t1"])
                keep["say"] = (keep["say"] + " " + drop["say"]) if j < i else (drop["say"] + " " + keep["say"])
                keep["emphasis"] = list(dict.fromkeys(keep.get("emphasis", []) + drop.get("emphasis", [])))
                if not keep.get("stamp") and drop.get("stamp"):
                    keep["stamp"] = drop["stamp"]
                shots.pop(i)
                changed = True
                break
    return shots


def caption_groups(words: list[dict], max_words: int = 3) -> list[list[dict]]:
    """Up to 3 words per caption, breaking early after punctuation (the original episode style)."""
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.,!?;:…]$", w["text"]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def caption_windows(groups: list[list[dict]], dur: float) -> list[tuple[float, float]]:
    """Each group shows from its first word until the next group starts (or 0.6 s after its last word)."""
    out = []
    for i, g in enumerate(groups):
        t0 = max(0.05, g[0]["start"])
        nxt = groups[i + 1][0]["start"] if i + 1 < len(groups) else dur
        t1 = min(nxt - 0.02, g[-1]["end"] + 0.6)
        out.append((round(t0, 3), round(max(t1, t0 + 0.1), 3)))
    return out


def caption_size(text: str) -> int:
    """Font size so a caption fits the 650 px box: 48-92 px."""
    return max(48, min(92, int(650 / (max(1, len(text)) * 0.74))))
