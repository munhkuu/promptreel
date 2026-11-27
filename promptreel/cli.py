"""promptreel command line.

    promptreel "The Pig War of 1859" --seconds 50 --voice kokoro:am_michael
    promptreel script "topic"  ->  plan out/<slug>  ->  voice out/<slug>  ->  build out/<slug>  ->  render out/<slug>
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from . import __version__, config, doctor, pipeline
from . import llm as llmmod
from .plan import SCHEMA, PlanError

COMMANDS = {"make", "script", "plan", "voice", "build", "render", "doctor", "levels", "schema"}


def _common(p: argparse.ArgumentParser):
    p.add_argument("--config", help="path to a promptreel.toml (default: ./promptreel.toml if present)")
    p.add_argument("--llm", choices=["anthropic", "openai", "claude-cli"], help="text backend (default: anthropic)")
    p.add_argument("--model", help="model name for the text backend (default: claude-sonnet-5-5)")
    p.add_argument("--base-url", help="OpenAI-compatible endpoint, e.g. http://localhost:11434/v1 for Ollama")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="promptreel", description="Prompt to finished 1080x1920 short video: script, scene plan, voice, blocky 3D set, render.")
    ap.add_argument("--version", action="version", version=f"promptreel {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="run every stage (this is what `promptreel \"topic\"` does)")
    mk.add_argument("topic")
    mk.add_argument("--seconds", type=float, default=50)
    mk.add_argument("--voice", help="kokoro:<voice> (default kokoro:am_michael) or eleven:<voice_id>")
    mk.add_argument("--script", dest="script_file", help="use this narration text instead of asking the LLM")
    mk.add_argument("--out", default="out", help="output root (default: out/)")
    mk.add_argument("--slug", help="folder name under out/ (default: from the topic)")
    mk.add_argument("--no-render", action="store_true", help="stop after building the HyperFrames project")
    _common(mk)
    s = sub.add_parser("script", help="stage 1: write the narration")
    s.add_argument("topic")
    s.add_argument("--seconds", type=float, default=50)
    s.add_argument("--voice")
    s.add_argument("--script", dest="script_file")
    s.add_argument("--out", default="out")
    s.add_argument("--slug")
    _common(s)
    for name, hlp in [("plan", "stage 2: script -> scene plan JSON"), ("voice", "stage 3: narration audio + word timings"),
                      ("build", "stage 4: mix audio and write the HyperFrames project"), ("render", "stage 5: render the MP4"),
                      ("levels", "measure the audio levels of a rendered MP4")]:
        p = sub.add_parser(name, help=hlp)
        p.add_argument("job", help="the job folder, e.g. out/the-pig-war")
        _common(p)
        if name == "voice":
            p.add_argument("--voice")
        if name == "render":
            p.add_argument("--start", type=float)
            p.add_argument("--end", type=float, help="render only up to this second (quick preview)")
        if name == "levels":
            p.add_argument("--file", help="MP4 to measure (default: the job's render)")
    d = sub.add_parser("doctor", help="check ffmpeg, Node, HyperFrames, Kokoro and API keys")
    d.add_argument("--offline", action="store_true", help="skip the HyperFrames download check")
    _common(d)
    sub.add_parser("schema", help="print the scene plan JSON Schema")
    return ap


def load_cfg(a) -> dict:
    over: dict = {"llm": {}}
    if a.llm:
        over["llm"]["backend"] = a.llm
        if a.llm == "openai" and not a.model:
            over["llm"]["model"] = "llama3.1"
    if a.model:
        over["llm"]["model"] = a.model
    if a.base_url:
        over["llm"]["base_url"] = a.base_url
    return config.load(a.config, over)


def step(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in COMMANDS and not argv[0].startswith("-"):
        argv.insert(0, "make")
    a = parser().parse_args(argv)
    if a.cmd == "schema":
        print(json.dumps(SCHEMA, indent=1))
        return 0
    try:
        cfg = load_cfg(a)
        if a.cmd == "doctor":
            return doctor.main(cfg, network=not a.offline)
        if a.cmd in ("make", "script"):
            voice = a.voice or cfg["voice"]["default"]
            job = pipeline.Job.new(a.topic, a.seconds, voice, a.out, a.slug)
            llm = None if a.script_file and a.cmd == "script" else llmmod.get_backend(cfg)
            step(f"script -> {job.path('script.txt')}")
            text = pipeline.run_script(job, llm, cfg, a.script_file)
            print(f"  {len(text)} characters: {text[:110]}...")
            if a.cmd == "script":
                return 0
            step(f"plan -> {job.path('plan.json')}")
            pl = pipeline.run_plan(job, llm, cfg)
            print(f"  {len(pl['shots'])} shots, setting: {pl['world']['setting']}")
            step(f"voice ({voice})")
            words = pipeline.run_voice(job, cfg)
            print(f"  {len(words)} words, {words[-1]['end']:.1f} s")
            step("build")
            rep = pipeline.run_build(job, cfg)
            print(f"  music {rep['music_gap_db']} dB under the voice, {len(rep['sfx'])} sound effect(s)")
            if a.no_render:
                print(f"project ready: {job.path('project')}")
                return 0
            step("render (HyperFrames)")
            mp4 = pipeline.run_render(job, cfg)
            print(f"\ndone: {mp4}\nWhen you post it, switch on the platform's \"AI-generated\" label.")
            return 0
        job = pipeline.Job(a.job)
        if a.cmd == "plan":
            pl = pipeline.run_plan(job, llmmod.get_backend(cfg), cfg)
            print(f"{len(pl['shots'])} shots -> {job.path('plan.json')}")
        elif a.cmd == "voice":
            words = pipeline.run_voice(job, cfg, a.voice)
            print(f"{len(words)} words, {words[-1]['end']:.1f} s -> {job.path('voice')}")
        elif a.cmd == "build":
            rep = pipeline.run_build(job, cfg)
            print(json.dumps({k: rep[k] for k in ("duration", "voice_db", "music_gap_db", "sfx", "sfx_dropped")}, indent=1))
            print(f"project -> {job.path('project')}  (preview: cd {job.path('project')} && npm run dev)")
        elif a.cmd == "render":
            print(pipeline.run_render(job, cfg, a.start, a.end))
        elif a.cmd == "levels":
            print(json.dumps(pipeline.levels(job, a.file), indent=1))
        return 0
    except (PlanError, llmmod.LLMError, config.ConfigError, FileNotFoundError, RuntimeError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
