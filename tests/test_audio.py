"""The audio rules: voice never sped up, music ~12 dB under, sound effects >= 18 dB under and sparse, no beds."""
import json

import numpy as np
import pytest
import soundfile as sf

from promptreel import audio, config
from promptreel.voice import fake_tts

pytestmark = pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="needs ffmpeg")


def test_defaults_are_the_intelligibility_rules():
    a = config.DEFAULTS["audio"]
    assert config.DEFAULTS["voice"]["speed"] == 1.0
    assert a["music_db_under_voice"] == 12.0 and a["sfx_db_under_voice"] == 18.0
    assert a["allow_beds_over_speech"] is False
    assert config.check(config.load(None, warn=False)) == []


def test_breaking_a_rule_warns():
    cfg = config.load(None, {"voice": {"speed": 1.1}, "audio": {"sfx_db_under_voice": 6.0}}, warn=False)
    w = config.check(cfg)
    assert any("speeds up" in x for x in w) and any("18 dB" in x for x in w)


def test_unknown_setting_is_an_error():
    with pytest.raises(config.ConfigError):
        config.load(None, {"audio": {"laugh_track": True}}, warn=False)


@pytest.fixture
def mixed(tmp_path, cfg):
    text = "In eighteen fifty nine, a pig nearly started a war. The farmer shot it. The British were furious, and the Americans sent soldiers."
    a, sr, words = fake_tts(text)
    sf.write(tmp_path / "voice.wav", a, sr)
    dur = round(words[-1]["end"] + 1.2, 2)
    sfx = [(0.05, "boing"), (2.0, "thud"), (9.0, "bell")]  # 2.0 is too close to 0.05 and must be dropped
    rep = audio.mix(tmp_path / "voice.wav", words, dur, cfg, tmp_path, "playful", sfx)
    return tmp_path, words, dur, rep, (a, sr)


def test_mix_report_levels(mixed, cfg):
    _, _, _, rep, _ = mixed
    assert abs(rep["music_gap_db"] - 12.0) < 0.5
    assert rep["sfx"] and all(s["gap_db"] >= 18.0 for s in rep["sfx"])
    assert [s["kind"] for s in rep["sfx"]] == ["boing", "bell"]
    assert rep["sfx_dropped"][0]["kind"] == "thud"
    assert rep["voice_time_stretch"] == 1.0 and rep["beds_over_speech"] == 0
    assert rep["peak_dbfs"] <= -0.9


def test_voice_is_not_sped_up(mixed):
    _, _, dur, rep, (a, sr) = mixed
    assert rep["voice_seconds"] == pytest.approx(len(a) / sr, abs=0.01)
    x, msr = sf.read(mixed[0] / "mix.wav")
    assert len(x) / msr == pytest.approx(dur, abs=0.01)


def test_measured_music_gap_on_the_mix(mixed):
    d, words, dur, rep, _ = mixed
    m = audio.measure(d / "mix.wav", words, dur, [s["t"] for s in rep["sfx"]])
    # speech windows hold voice + music; pauses hold music only: (Pv + Pm) / Pm with Pv/Pm = 12 dB -> ~12.3 dB
    assert m["pause_seconds"] > 0.3
    assert 10.5 <= m["speech_over_pause_db"] <= 14.5


def test_sfx_are_short_hits(cfg):
    for k in ("whoosh", "thud", "pop", "boing", "bell", "drum"):
        x = audio.synth_sfx(k)
        assert np.max(np.abs(x)) <= 1.0 and len(x) / 48000 <= 1.3


def test_synth_music_is_deterministic():
    a = audio.synth_music(3.0, mood="tense")
    b = audio.synth_music(3.0, mood="tense")
    assert np.array_equal(a, b) and len(a) == 3 * 48000


def test_report_is_json(mixed):
    assert json.loads((mixed[0] / "audio_report.json").read_text())["music"] == "synth"
