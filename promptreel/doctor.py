"""`promptreel doctor`: check every dependency and say how to fix what is missing."""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess


def _run(cmd: list[str], timeout: int = 180) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def checks(cfg: dict, network: bool = True) -> list[tuple[str, bool, str, str]]:
    """(name, ok, detail, how to fix). `required` items are marked in the name."""
    out = []
    for tool in ("ffmpeg", "ffprobe"):
        ok = bool(shutil.which(tool))
        out.append((f"{tool} (required)", ok, shutil.which(tool) or "not found", "sudo apt install ffmpeg   (macOS: brew install ffmpeg)"))
    node = shutil.which("node")
    ver = _run(["node", "--version"])[1] if node else ""
    m = re.match(r"v(\d+)", ver)
    out.append(("Node.js 18+ (required)", bool(m and int(m.group(1)) >= 18), ver or "not found", "install Node 18+ from https://nodejs.org or with nvm"))
    hf = cfg["render"]["hyperframes_version"]
    if node and network:
        ok, txt = _run(["npx", "--yes", f"hyperframes@{hf}", "--version"])
        out.append((f"HyperFrames {hf} (required)", ok, txt.splitlines()[-1] if txt else "", f"npx --yes hyperframes@{hf} --version   (needs internet once; it also downloads headless Chrome on first render)"))
    has_kokoro = importlib.util.find_spec("kokoro") is not None
    out.append(("Kokoro TTS (default voice)", has_kokoro, "installed" if has_kokoro else "not installed", 'pip install "promptreel[kokoro]"   (CPU is fine; first run downloads the ~330 MB model)'))
    espeak = shutil.which("espeak-ng")
    out.append(("espeak-ng (optional, Kokoro fallback for rare words)", bool(espeak), espeak or "not found", "sudo apt install espeak-ng"))
    b = cfg["llm"]["backend"]
    if b == "anthropic":
        ok = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
        out.append(("Anthropic API key (llm.backend = anthropic)", ok, "set" if ok else "ANTHROPIC_API_KEY not set",
                    "export ANTHROPIC_API_KEY=...  (or use --llm openai for Ollama, --llm claude-cli, or --script my.txt)"))
    elif b == "claude-cli":
        out.append(("claude CLI (llm.backend = claude-cli)", bool(shutil.which("claude")), shutil.which("claude") or "not found", "install Claude Code: https://claude.com/claude-code"))
    else:
        url = cfg["llm"]["base_url"]
        ok, txt = _run(["curl", "-sf", "-m", "5", url.rstrip("/") + "/models"]) if shutil.which("curl") else (False, "curl missing")
        out.append((f"OpenAI-compatible endpoint {url}", ok, "reachable" if ok else "not reachable", "start it, e.g. `ollama serve` and `ollama pull llama3.1`"))
    eleven = bool(os.environ.get("ELEVENLABS_API_KEY"))
    out.append(("ElevenLabs key (optional, only for eleven:<voice>)", eleven, "set" if eleven else "not set", "export ELEVENLABS_API_KEY=...   (not needed for the free kokoro voice)"))
    return out


def main(cfg: dict, network: bool = True) -> int:
    bad = 0
    for name, ok, detail, fix in checks(cfg, network):
        optional = "optional" in name
        print(f"[{'ok' if ok else '--' if optional else '!!'}] {name}: {detail}")
        if not ok:
            print(f"      fix: {fix}")
            bad += not optional
    print("\nAll set." if not bad else f"\n{bad} problem(s) to fix before a full run (the --script and fake options still work offline).")
    return 1 if bad else 0
