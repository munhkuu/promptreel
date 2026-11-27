"""Stage 5: render the HyperFrames project to MP4 (headless Chrome, driven by the hyperframes CLI)."""
from __future__ import annotations

import pathlib
import shutil
import subprocess


class RenderError(RuntimeError):
    pass


def hyperframes_cmd(cfg: dict) -> list[str]:
    if not shutil.which("npx"):
        raise RenderError("npx not found: install Node.js 18+ (see `promptreel doctor`)")
    return ["npx", "--yes", f"hyperframes@{cfg['render']['hyperframes_version']}"]


def render(project: str | pathlib.Path, out_mp4: str | pathlib.Path, cfg: dict, start: float | None = None, end: float | None = None,
           quiet: bool = False) -> pathlib.Path:
    out = pathlib.Path(out_mp4).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = hyperframes_cmd(cfg) + ["render", str(pathlib.Path(project).resolve()), "-o", str(out),
                                  "--fps", str(cfg["video"]["fps"]), "--quality", cfg["render"]["quality"],
                                  "--workers", str(cfg["render"]["workers"])]
    if start is not None:
        cmd += ["--start", str(start)]
    if end is not None:
        cmd += ["--end", str(end)]
    if quiet:
        cmd.append("--quiet")
    r = subprocess.run(cmd, capture_output=quiet, text=True)
    if r.returncode != 0 or not out.exists():
        tail = ((r.stderr or "") + (r.stdout or ""))[-1500:] if quiet else ""
        raise RenderError(f"hyperframes render failed (exit {r.returncode}). {tail}")
    return out


def check(project: str | pathlib.Path, cfg: dict) -> subprocess.CompletedProcess:
    return subprocess.run(hyperframes_cmd(cfg) + ["check", str(pathlib.Path(project).resolve())], capture_output=True, text=True)
