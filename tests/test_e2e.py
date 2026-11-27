"""End to end with a fake LLM and fake TTS: render a ~5 s clip with HyperFrames and measure it.
Needs ffmpeg, Node 18+ and network access the first time (npx downloads HyperFrames and headless Chrome).
Software WebGL is slow, so this renders at 10 fps; it takes a few minutes. Skip with: pytest -m "not e2e"."""
import json
import shutil
import subprocess

import pytest

from promptreel import config, pipeline
from promptreel.llm import FakeBackend

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("npx")), reason="needs ffmpeg and Node")]

SCRIPT = "In eighteen fifty nine, a pig nearly started a war. The farmer shot it."


def test_renders_a_short_clip(tmp_path, plan):
    plan["shots"] = [dict(plan["shots"][0], say="In eighteen fifty nine, a pig nearly started a war."),
                     dict(plan["shots"][1], say="The farmer shot it.", emphasis=["shot"])]
    cfg = config.load(None, {"video": {"fps": 10}, "render": {"quality": "draft"}}, warn=False)
    job = pipeline.Job.new("pig test", 5, "fake:x", tmp_path, "clip")
    (tmp_path / "s.txt").write_text(SCRIPT)
    pipeline.run_script(job, None, cfg, str(tmp_path / "s.txt"))
    pipeline.run_plan(job, FakeBackend(["```json\n" + json.dumps(plan) + "\n```"]), cfg)
    pipeline.run_voice(job, cfg)
    rep = pipeline.run_build(job, cfg)
    mp4 = pipeline.run_render(job, cfg, quiet=True)

    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                                      capture_output=True, text=True, check=True).stdout)
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1080, 1920)
    assert any(s["codec_type"] == "audio" for s in probe["streams"])
    assert float(probe["format"]["duration"]) == pytest.approx(rep["duration"], abs=0.25)
    assert 3.5 < rep["duration"] < 7

    # audio levels measured on the rendered file
    m = pipeline.levels(job, mp4)
    assert m["speech_over_pause_db"] is not None and 10.0 <= m["speech_over_pause_db"] <= 15.0
    assert all(s["gap_db"] >= 18.0 for s in rep["sfx"])
