"""Stage 3: narration audio + word timings.
Voices are written as "<backend>:<voice>", e.g. kokoro:am_michael (default, free, local) or eleven:<voice_id>."""
from __future__ import annotations

import base64
import json
import os
import pathlib
import re
import subprocess
import urllib.error
import urllib.request

import numpy as np
import soundfile as sf

from .timing import merge_punct


class VoiceError(RuntimeError):
    pass


ESPEAK_MAX_PATH = 150  # espeak-ng keeps its data path in a 160-byte buffer and exits if it is longer


def short_espeak_path() -> None:
    """When the venv lives in a deep folder, espeak-ng (Kokoro's fallback) can't open its data and exits the process.
    Use a copy (~19 MB, made once) in ~/.cache/promptreel instead; a symlink doesn't work because phonemizer resolves it."""
    try:
        import espeakng_loader
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
    except ImportError:
        return
    real = pathlib.Path(espeakng_loader.get_data_path())
    if len(str(real)) < ESPEAK_MAX_PATH:
        return
    import shutil
    copy = pathlib.Path.home() / ".cache" / "promptreel" / f"espeak-ng-data-{getattr(espeakng_loader, '__version__', 'x')}"
    if len(str(copy)) >= ESPEAK_MAX_PATH:
        raise VoiceError(f"espeak-ng can't use data paths this long ({real}); install promptreel in a shorter folder")
    if not (copy / "phontab").exists():
        tmp = copy.with_name(copy.name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(real, tmp)
        shutil.rmtree(copy, ignore_errors=True)
        tmp.rename(copy)
    EspeakWrapper.set_data_path(str(copy))


def kokoro_tts(text: str, voice: str, speed: float = 1.0):
    try:
        import misaki.espeak  # noqa: F401  (sets espeak's data path on import; we may override it below)
        from kokoro import KPipeline
    except ImportError as e:
        raise VoiceError('Kokoro is not installed. Run: pip install "promptreel[kokoro]"  (see `promptreel doctor`)') from e
    short_espeak_path()
    lang = voice[0] if voice[:1] in "abefhijpz" else "a"  # am_/af_ = American English, bm_/bf_ = British
    pipe = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    chunks, tokens, offset, sr = [], [], 0.0, 24000
    for r in pipe(text, voice=voice, speed=speed):
        audio = r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio)
        for t in r.tokens or []:
            tokens.append({"text": t.text, "start": None if t.start_ts is None else offset + t.start_ts,
                           "end": None if t.end_ts is None else offset + t.end_ts})
        chunks.append(audio)
        offset += len(audio) / sr
    if not chunks:
        raise VoiceError("Kokoro produced no audio")
    return np.concatenate(chunks).astype(np.float32), sr, merge_punct(tokens)


def eleven_words(al: dict) -> list[dict]:
    words, cur, start, end = [], "", None, None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append({"text": cur, "start": start, "end": end})
            cur, start = "", None
            continue
        if start is None:
            start = s
        cur += ch
        end = e
    if cur:
        words.append({"text": cur, "start": start, "end": end})
    return merge_punct(words)


def eleven_tts(text: str, voice_id: str, out_dir: pathlib.Path):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise VoiceError("ELEVENLABS_API_KEY is not set (ElevenLabs is optional; the default kokoro voice is free)")
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128",
        data=json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                         "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.35, "speed": 1.0}}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json"})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=180).read())
    except urllib.error.HTTPError as e:
        raise VoiceError(f"ElevenLabs answered {e.code}: {e.read()[:300].decode(errors='replace')}") from e
    mp3 = out_dir / "voice.mp3"
    mp3.write_bytes(base64.b64decode(d["audio_base64"]))
    wav = out_dir / "voice-eleven.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", str(wav)], check=True)
    audio, sr = sf.read(wav, dtype="float32")
    return audio, sr, eleven_words(d["alignment"])


def fake_tts(text: str, sr: int = 24000):
    """Deterministic stand-in for tests: voice-like noise bursts, one per word, with real pauses at punctuation."""
    rng = np.random.default_rng(7)
    parts, words, t = [], [], 0.15
    parts.append(np.zeros(int(0.15 * sr), np.float32))
    for i, w in enumerate(text.split()):
        d = 0.12 + 0.045 * len(re.sub(r"\W", "", w))
        n = int(d * sr)
        env = np.sin(np.linspace(0, np.pi, n)) ** 0.5
        tone = np.sin(2 * np.pi * (140 + 20 * (i % 5)) * np.arange(n) / sr)
        burst = (0.6 * tone + 0.4 * rng.standard_normal(n)) * env * 0.18
        parts.append(burst.astype(np.float32))
        words.append({"text": w, "start": t, "end": t + d})
        t += d
        gap = 0.45 if re.search(r"[.!?]$", w) else 0.14 if re.search(r"[,;:]$", w) else 0.06
        parts.append(np.zeros(int(gap * sr), np.float32))
        t += gap
    return np.concatenate(parts), sr, merge_punct(words)


def synthesize(text: str, voice: str, out_dir: str | pathlib.Path, speed: float = 1.0) -> tuple[pathlib.Path, list[dict]]:
    """Write out_dir/voice.wav and out_dir/words.json; return (wav path, words)."""
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    backend, _, name = voice.partition(":")
    if backend == "kokoro":
        audio, sr, words = kokoro_tts(text, name or "am_michael", speed)
    elif backend in ("eleven", "elevenlabs"):
        audio, sr, words = eleven_tts(text, name, out)
    elif backend == "fake":
        audio, sr, words = fake_tts(text)
    else:
        raise VoiceError(f"unknown voice '{voice}': use kokoro:<voice> (e.g. kokoro:am_michael) or eleven:<voice_id>")
    if not words:
        raise VoiceError("the voice returned no word timings")
    wav = out / "voice.wav"
    sf.write(wav, audio, sr)
    (out / "words.json").write_text(json.dumps(words, indent=1))
    return wav, words
