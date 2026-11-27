"""Audio: generated music and sound effects (no third-party samples), a mixer that enforces the
intelligibility rules from the config, and level measurement used by the mixer, the tests and `promptreel levels`.

Levels are mean power in dBFS. The voice level is measured over the spoken words only (from words.json), so
"music 12 dB under the voice" means: music power over the whole clip is 12 dB below speech power."""
from __future__ import annotations

import json
import pathlib
import subprocess

import numpy as np
import soundfile as sf

EPS = 1e-12


def db(power: float) -> float:
    return float(10 * np.log10(max(power, EPS)))


def power(x: np.ndarray) -> float:
    return float(np.mean(np.square(x, dtype=np.float64))) if len(x) else 0.0


def decode(path: str | pathlib.Path, sr: int = 48000) -> np.ndarray:
    """Any audio/video file -> mono float32 at sr, via ffmpeg."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def windows_mask(n: int, sr: int, spans: list[tuple[float, float]]) -> np.ndarray:
    m = np.zeros(n, bool)
    for a, b in spans:
        m[max(0, int(a * sr)):max(0, min(n, int(b * sr)))] = True
    return m


def speech_spans(words: list[dict]) -> list[tuple[float, float]]:
    return [(w["start"], w["end"]) for w in words]


def pause_spans(words: list[dict], dur: float, min_gap: float = 0.25, avoid: list[tuple[float, float]] = (), edge: float = 2.0) -> list[tuple[float, float]]:
    """Gaps between words (at least min_gap long), skipping the fade-in/out edges and any spans in `avoid`."""
    out = []
    for a, b in zip(words, words[1:]):
        s, e = a["end"] + 0.05, b["start"] - 0.05
        if e - s >= min_gap and s > edge and e < dur - edge and not any(s < y and e > x for x, y in avoid):
            out.append((s, e))
    return out


# ---------------------------------------------------------------- synthesis
NOTE = lambda midi: 440.0 * 2 ** ((midi - 69) / 12)  # noqa: E731
MOODS = {  # root (MIDI), bpm, chords as semitone offsets from root, rhythm
    "playful": (60, 104, [[0, 4, 7], [9, 12, 16], [5, 9, 12], [7, 11, 14]], "pluck"),
    "tense": (57, 92, [[0, 3, 7], [8, 12, 15], [3, 7, 10], [10, 14, 17]], "pulse"),
    "epic": (50, 84, [[0, 3, 7], [8, 12, 15], [10, 14, 17], [0, 3, 7]], "drums"),
    "somber": (52, 70, [[0, 3, 7], [5, 8, 12], [8, 12, 15], [7, 10, 14]], "sparse"),
}


def _pad(freqs, n, sr, t0):
    t = (np.arange(n) + t0) / sr
    s = np.zeros(n)
    for f in freqs:
        for det in (0.997, 1.003):
            s += np.sin(2 * np.pi * f * det * t) + 0.25 * np.sin(4 * np.pi * f * det * t) + 0.08 * np.sin(6 * np.pi * f * det * t)
    a = np.minimum(1, np.arange(n) / (0.35 * sr)) * np.minimum(1, (n - np.arange(n)) / (0.35 * sr))
    return s * a / (len(freqs) * 2.6)


def _pluck(f, n, sr):
    t = np.arange(n) / sr
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 7)


def _kick(n, sr):
    t = np.arange(n) / sr
    return np.sin(2 * np.pi * (45 + 75 * np.exp(-t * 30)) * t) * np.exp(-t * 9)


def synth_music(dur: float, sr: int = 48000, mood: str = "playful") -> np.ndarray:
    """Original procedural music: chord pad + mood-specific rhythm. Deterministic, so it is ours to license (CC0)."""
    root, bpm, chords, rhythm = MOODS.get(mood, MOODS["playful"])
    beat = 60 / bpm
    bar = 4 * beat
    n = int(dur * sr) + 1
    out = np.zeros(n)
    nbars = int(np.ceil(dur / bar))
    for b in range(nbars):
        ch = chords[b % len(chords)]
        s0 = int(b * bar * sr)
        L = min(int(bar * sr), n - s0)
        if L <= 0:
            break
        out[s0:s0 + L] += 0.55 * _pad([NOTE(root - 12 + c) for c in ch], L, sr, s0)
        for k in range(8):  # eighth notes
            t = s0 + int(k * beat / 2 * sr)
            if t >= n:
                break
            m = min(int(0.6 * sr), n - t)
            if rhythm == "pluck":
                out[t:t + m] += 0.30 * _pluck(NOTE(root + 12 + ch[(k * 2 + b) % 3]), m, sr)
            elif rhythm == "pulse":
                out[t:t + m] += 0.22 * _pluck(NOTE(root - 12 + ch[0]), m, sr) * (1.0 if k % 2 == 0 else 0.6)
                if k in (0, 4):
                    out[t:t + m] += 0.35 * _kick(m, sr)
            elif rhythm == "drums":
                if k in (0, 3, 4):
                    out[t:t + m] += 0.45 * _kick(m, sr)
                if k % 2 == 0:
                    out[t:t + m] += 0.18 * _pluck(NOTE(root + ch[(k // 2) % 3]), m, sr)
            elif rhythm == "sparse" and k in (0, 3, 6):
                out[t:t + m] += 0.25 * _pluck(NOTE(root + 12 + ch[(k + b) % 3]), m, sr)
    # gentle low-pass (one-pole) so it sits behind the voice
    a = np.exp(-2 * np.pi * 3500 / sr)
    kernel = (1 - a) * a ** np.arange(64)
    y = np.convolve(out, kernel)[:n]
    return (y / (np.max(np.abs(y)) + EPS) * 0.8).astype(np.float32)[: int(dur * sr)]


def synth_sfx(kind: str, sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(sum(map(ord, kind)))  # deterministic per effect
    if kind == "whoosh":
        n = int(0.6 * sr)
        t = np.arange(n) / sr
        noise = rng.standard_normal(n)
        k = np.exp(-2 * np.pi * (300 + 2500 * np.sin(np.pi * t / 0.6)) / sr)  # sweeping low-pass
        y, acc = np.empty(n), 0.0
        for i in range(n):
            acc = (1 - k[i]) * noise[i] + k[i] * acc
            y[i] = acc
        x = y * np.sin(np.pi * t / 0.6) ** 2
    elif kind == "thud":
        n = int(0.45 * sr)
        x = _kick(n, sr)
    elif kind == "pop":
        n = int(0.12 * sr)
        t = np.arange(n) / sr
        x = np.sin(2 * np.pi * (900 - 2500 * t) * t) * np.exp(-t * 40)
    elif kind == "boing":
        n = int(0.7 * sr)
        t = np.arange(n) / sr
        x = np.sin(2 * np.pi * (220 + 120 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 3)) * t) * np.exp(-t * 4)
    elif kind == "bell":
        n = int(1.2 * sr)
        t = np.arange(n) / sr
        x = sum(a * np.sin(2 * np.pi * 660 * r * t) * np.exp(-t * d) for a, r, d in [(1, 1, 3), (0.5, 2.76, 5), (0.3, 5.4, 8)])
    elif kind == "drum":
        n = int(0.5 * sr)
        t = np.arange(n) / sr
        x = 0.8 * _kick(n, sr) + 0.3 * rng.standard_normal(n) * np.exp(-t * 25)
    else:
        raise ValueError(f"unknown sound effect '{kind}'")
    return (x / (np.max(np.abs(x)) + EPS)).astype(np.float32)


# ---------------------------------------------------------------- mixing
def choose_sfx(requests: list[tuple[float, str]], cfg: dict, dur: float) -> tuple[list[tuple[float, str]], list[tuple[float, str, str]]]:
    """Keep effects sparse: at least sfx_min_gap_seconds apart and inside the clip. Returns (kept, dropped-with-reason)."""
    a = cfg["audio"]
    kept, dropped, last = [], [], -1e9
    for t, kind in sorted(requests):
        if kind in (None, "", "none"):
            continue
        if t < 0 or t > dur - 0.3:
            dropped.append((t, kind, "outside the clip"))
        elif t - last < a["sfx_min_gap_seconds"]:
            dropped.append((t, kind, f"closer than {a['sfx_min_gap_seconds']} s to the previous effect"))
        else:
            kept.append((t, kind))
            last = t
    return kept, dropped


def fade(x: np.ndarray, sr: int, fin: float, fout: float) -> np.ndarray:
    x = x.copy()
    a, b = int(fin * sr), int(fout * sr)
    if a:
        x[:a] *= np.linspace(0, 1, min(a, len(x)))[: len(x[:a])]
    if b:
        x[-b:] *= np.linspace(1, 0, min(b, len(x)))[-len(x[-b:]):]
    return x


def soft_limit(x: np.ndarray, knee: float = 0.5, ceiling: float = 0.8) -> np.ndarray:
    """Samples above `knee` are bent smoothly towards `ceiling` (tanh); below the knee nothing changes."""
    y = x.copy()
    m = np.abs(y) > knee
    room = ceiling - knee
    y[m] = np.sign(y[m]) * (knee + room * np.tanh((np.abs(y[m]) - knee) / room))
    return y.astype(np.float32)


def mix(voice_wav: str | pathlib.Path, words: list[dict], dur: float, cfg: dict, out_dir: str | pathlib.Path,
        mood: str = "playful", sfx: list[tuple[float, str]] = ()) -> dict:
    """Write out_dir/mix.wav (stereo) and out_dir/audio_report.json. The voice is never time-stretched."""
    a = cfg["audio"]
    sr = a["sample_rate"]
    out = pathlib.Path(out_dir)
    n = int(round(dur * sr))
    voice = decode(voice_wav, sr)
    voice_len = len(voice) / sr
    v = np.zeros(n, np.float32)
    v[: min(n, len(voice))] = voice[:n]
    speech = windows_mask(n, sr, speech_spans(words))
    for _ in range(3):  # gain to target, then soft-limit the voice's rare peaks so the whole mix needn't be turned down
        v *= 10 ** ((a["voice_rms_dbfs"] - db(power(v[speech]))) / 20)
        v = soft_limit(v)
    v_db = db(power(v[speech]))

    music = np.zeros(n, np.float32)
    msrc = a["music"]
    if msrc == "synth":
        music = synth_music(dur, sr, mood)
    elif msrc and msrc != "none":
        src = decode(msrc, sr)
        reps = int(np.ceil(n / max(1, len(src))))
        music = np.tile(src, reps)[:n]
    music = np.pad(music, (0, max(0, n - len(music))))[:n]
    m_db = None
    if np.any(music):
        target = v_db - a["music_db_under_voice"]
        music *= 10 ** ((target - db(power(music))) / 20)
        music = fade(music, sr, a["music_fade_seconds"], a["music_fade_seconds"])
        m_db = db(power(music[int(a["music_fade_seconds"] * sr): n - int(a["music_fade_seconds"] * sr)]))

    kept, dropped = choose_sfx(list(sfx), cfg, dur)
    fx = np.zeros(n, np.float32)
    fx_report = []
    for t, kind in kept:
        hit = synth_sfx(kind, sr)[: int(a["sfx_max_seconds"] * sr)]
        active = hit[np.abs(hit) > 0.05 * np.max(np.abs(hit))]
        hit = hit * 10 ** ((v_db - a["sfx_db_under_voice"] - 0.2 - db(power(active))) / 20)  # 0.2 dB safety margin
        hit = fade(hit, sr, 0.005, 0.05)
        s0 = int(t * sr)
        L = min(len(hit), n - s0)
        fx[s0:s0 + L] += hit[:L]
        fx_report.append({"t": round(t, 3), "kind": kind, "seconds": round(L / sr, 3), "db": round(db(power(hit[np.abs(hit) > 0.05 * np.max(np.abs(hit))])), 2)})

    total = v + music + fx
    peak = float(np.max(np.abs(total))) if n else 0.0
    trim = 1.0
    if peak > 0.89:  # keep 1 dB headroom by scaling everything together (ratios unchanged)
        trim = 0.89 / peak
        total *= trim
    sf.write(out / "mix.wav", np.stack([total, total], axis=1), sr, subtype="PCM_16")
    report = {
        "duration": round(dur, 3), "voice_seconds": round(voice_len, 3), "voice_time_stretch": 1.0,
        "voice_db": round(v_db + 20 * np.log10(trim), 2),
        "music": msrc if msrc in ("synth", "none") else "file", "mood": mood,
        "music_db": None if m_db is None else round(m_db + 20 * np.log10(trim), 2),
        "music_gap_db": None if m_db is None else round(v_db - m_db, 2),
        "sfx": [dict(r, gap_db=round(v_db - r["db"], 2), db=round(r["db"] + 20 * np.log10(trim), 2)) for r in fx_report],
        "sfx_dropped": [{"t": round(t, 3), "kind": k, "reason": why} for t, k, why in dropped],
        "beds_over_speech": 0,
        "peak_dbfs": round(20 * np.log10(max(peak * trim, EPS)), 2),
    }
    (out / "audio_report.json").write_text(json.dumps(report, indent=1))
    return report


def measure(path: str | pathlib.Path, words: list[dict], dur: float, sfx_times: list[float] = (), sr: int = 48000) -> dict:
    """Measure a rendered file: speech power vs. the power in pauses between words (music only).
    With music 12 dB under the voice, the speech/pause gap comes out a little above 12 dB."""
    x = decode(path, sr)
    n = len(x)
    avoid = [(t - 0.1, t + 1.3) for t in sfx_times]
    sp = windows_mask(n, sr, speech_spans(words))
    pz = windows_mask(n, sr, pause_spans(words, dur, avoid=avoid))
    s_db, p_db = db(power(x[sp])), db(power(x[pz])) if pz.any() else None
    return {"seconds": round(n / sr, 3), "speech_db": round(s_db, 2), "pause_db": None if p_db is None else round(p_db, 2),
            "speech_over_pause_db": None if p_db is None else round(s_db - p_db, 2), "pause_seconds": round(pz.sum() / sr, 2)}
