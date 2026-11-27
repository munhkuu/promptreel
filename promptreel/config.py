"""Settings with safe defaults. Override them in a promptreel.toml (see promptreel.example.toml)."""
from __future__ import annotations

import copy
import pathlib
import sys
import tomllib

DEFAULTS: dict = {
    "llm": {
        "backend": "anthropic",          # anthropic | openai | claude-cli
        "model": "claude-sonnet-5-5",    # for openai: the endpoint's model name, e.g. llama3.1
        "base_url": "http://localhost:11434/v1",  # openai backend only (default: local Ollama)
        "api_key_env": "OPENAI_API_KEY",  # openai backend only; may be unset for Ollama
        "max_tokens": 16000,
    },
    "script": {
        "chars_per_second": 14,          # ~700 characters for 50 s at normal speaking speed
        "outro": "",                     # e.g. "Follow for more history that sounds fake."
    },
    "voice": {
        "default": "kokoro:am_michael",
        "speed": 1.0,                    # narration is never sped up
    },
    # Audio rules: the narration must always be clearly intelligible.
    "audio": {
        "sample_rate": 48000,
        "voice_rms_dbfs": -18.0,         # loudness target for speech
        "music_db_under_voice": 12.0,    # music sits about 12 dB under the voice
        "sfx_db_under_voice": 18.0,      # every sound effect at least 18 dB under the voice
        "sfx_min_gap_seconds": 8.0,      # sparse: at most one effect every 8 s
        "sfx_max_seconds": 1.2,          # effects are short hits, never beds
        "allow_beds_over_speech": False,  # no laugh, crowd or ambience beds under speech
        "music_fade_seconds": 1.5,
        "music": "synth",                # synth (generated, no licence issues) | none | path/to/your.wav
    },
    "video": {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "min_shot_seconds": 1.6,         # gentle editing: no shot shorter than this
        "cut_dip_seconds": 0.2,          # soft dip at each cut instead of a hard flash
        "cut_dip_opacity": 0.3,
        "tail_seconds": 1.2,             # picture holds after the last word
    },
    "render": {
        "hyperframes_version": "0.9.102",
        "quality": "standard",
        "workers": "auto",
    },
}

# Values that keep the narration understandable. Breaking them prints a warning.
RULES = [
    ("voice", "speed", lambda v: v <= 1.0, "voice.speed above 1.0 speeds up the narration"),
    ("audio", "music_db_under_voice", lambda v: v >= 10.0, "music closer than 10 dB to the voice makes speech hard to follow"),
    ("audio", "sfx_db_under_voice", lambda v: v >= 18.0, "sound effects must be at least 18 dB under the voice"),
    ("audio", "sfx_min_gap_seconds", lambda v: v >= 4.0, "sound effects closer than 4 s apart are not sparse"),
    ("audio", "allow_beds_over_speech", lambda v: v is False, "beds (laughs, crowds) over speech bury the narration"),
    ("video", "min_shot_seconds", lambda v: v >= 1.0, "shots under 1 s make the edit frantic"),
]


class ConfigError(ValueError):
    pass


def _merge(base: dict, over: dict, path: str = "") -> dict:
    for k, v in over.items():
        if k not in base:
            raise ConfigError(f"unknown setting '{path}{k}'")
        if isinstance(base[k], dict):
            if not isinstance(v, dict):
                raise ConfigError(f"'{path}{k}' must be a table")
            _merge(base[k], v, f"{path}{k}.")
        else:
            base[k] = v
    return base


def load(path: str | pathlib.Path | None = None, overrides: dict | None = None, warn: bool = True) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    p = pathlib.Path(path) if path else pathlib.Path("promptreel.toml")
    if path and not p.exists():
        raise ConfigError(f"config file not found: {p}")
    if p.exists():
        _merge(cfg, tomllib.loads(p.read_text()))
    if overrides:
        _merge(cfg, overrides)
    if warn:
        for w in check(cfg):
            print(f"warning: {w}", file=sys.stderr)
    return cfg


def check(cfg: dict) -> list[str]:
    return [msg for sec, key, ok, msg in RULES if not ok(cfg[sec][key])]
