"""The five stages, each reading and writing files in out/<slug>/ so you can edit anything in between:

    meta.json  script.txt  plan.json  voice/voice.wav  voice/words.json
    timeline.json  mix.wav  audio_report.json  project/ (HyperFrames)  <slug>.mp4
"""
from __future__ import annotations

import json
import pathlib
import re

from . import audio, build
from . import plan as planmod
from . import render as rendermod
from . import script as scriptmod
from . import voice as voicemod


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:48].rstrip("-") or "reel"


class Job:
    def __init__(self, out_dir: str | pathlib.Path):
        self.dir = pathlib.Path(out_dir).resolve()

    @classmethod
    def new(cls, topic: str, seconds: float, voice: str, out_root="out", slug: str | None = None) -> "Job":
        j = cls(pathlib.Path(out_root) / (slug or slugify(topic)))
        j.dir.mkdir(parents=True, exist_ok=True)
        j.meta = {"topic": topic, "seconds": seconds, "voice": voice, "slug": j.dir.name}
        return j

    @property
    def meta(self) -> dict:
        p = self.dir / "meta.json"
        if not p.exists():
            raise FileNotFoundError(f"{self.dir} is not a promptreel job (no meta.json). Start with `promptreel script \"topic\"`.")
        return json.loads(p.read_text())

    @meta.setter
    def meta(self, value: dict):
        (self.dir / "meta.json").write_text(json.dumps(value, indent=1))

    def path(self, name: str) -> pathlib.Path:
        return self.dir / name

    def need(self, name: str, stage: str) -> pathlib.Path:
        p = self.path(name)
        if not p.exists():
            raise FileNotFoundError(f"{p} is missing; run `promptreel {stage} {self.dir}` first")
        return p


def run_script(job: Job, llm, cfg: dict, script_file: str | None = None) -> str:
    if script_file:
        text = scriptmod.clean(pathlib.Path(script_file).read_text())
    else:
        m = job.meta
        text = scriptmod.write_script(llm, m["topic"], m["seconds"], cfg)
    job.path("script.txt").write_text(text + "\n")
    return text


def run_plan(job: Job, llm, cfg: dict) -> dict:
    text = job.need("script.txt", "script").read_text().strip()
    try:
        p = planmod.make_plan(llm, text, job.meta["topic"])
    except planmod.PlanError as e:
        job.path("plan.rejected.txt").write_text(e.raw or "")
        raise planmod.PlanError(e.errors + [f"the model's last answer is saved in {job.path('plan.rejected.txt')}"], e.raw) from None
    job.path("plan.json").write_text(json.dumps(p, indent=1))
    return p


def run_voice(job: Job, cfg: dict, voice: str | None = None) -> list[dict]:
    text = job.need("script.txt", "script").read_text().strip()
    v = voice or job.meta.get("voice") or cfg["voice"]["default"]
    _, words = voicemod.synthesize(text, v, job.path("voice"), cfg["voice"]["speed"])
    return words


def run_build(job: Job, cfg: dict) -> dict:
    plan_ = json.loads(job.need("plan.json", "plan").read_text())
    script_text = job.need("script.txt", "script").read_text().strip()
    errs = planmod.validate(plan_, script_text)
    if errs:
        raise planmod.PlanError(errs + ["(plan.json was edited by hand? fix the lines above, or re-run `promptreel plan`)"])
    words = json.loads(job.need("voice/words.json", "voice").read_text())
    dur, shots = build.timeline(plan_, words, cfg)
    job.path("timeline.json").write_text(json.dumps({"duration": dur, "shots": shots}, indent=1))
    report = audio.mix(job.path("voice/voice.wav"), words, dur, cfg, job.dir, plan_.get("music", "playful"), build.sfx_requests(shots))
    build.write_project(job.path("project"), plan_, shots, words, dur, job.path("mix.wav"), cfg)
    return report


def run_render(job: Job, cfg: dict, start=None, end=None, quiet=False) -> pathlib.Path:
    job.need("project/index.html", "build")
    name = job.dir.name + (f"-{start or 0:g}-{end:g}s" if end is not None else "")
    return rendermod.render(job.path("project"), job.path(f"{name}.mp4"), cfg, start, end, quiet)


def levels(job: Job, mp4: str | pathlib.Path | None = None) -> dict:
    words = json.loads(job.need("voice/words.json", "voice").read_text())
    tl = json.loads(job.need("timeline.json", "build").read_text())
    rep = json.loads(job.need("audio_report.json", "build").read_text())
    f = pathlib.Path(mp4) if mp4 else job.path(f"{job.dir.name}.mp4")
    return {"file": str(f), **audio.measure(f, words, tl["duration"], [s["t"] for s in rep["sfx"]]), "mix_report": rep}
