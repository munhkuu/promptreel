"""Stage 1: an LLM writes the narration (hook -> context -> escalation -> twist -> punchline)."""
from __future__ import annotations

import re

SYSTEM = """You write narration for vertical short videos (TikTok, YouTube Shorts) about true stories that sound fake.
Every script follows this arc:
1. HOOK (first sentence): the most surprising true claim, said plainly. No "Did you know".
2. CONTEXT: who, where, when, and why it mattered to them.
3. ESCALATION: two or three beats where things get worse or stranger.
4. TWIST: the detail that changes how the story reads.
5. PUNCHLINE: one short, dry closing line that calls back to the hook.

Rules:
- Spoken English for a narrator at normal speed. Short sentences. No lists, no headings, no emojis, no hashtags.
- No stage directions, no speaker labels, no quotes around the whole text.
- Only well-documented facts. If a detail is disputed or legend, say so ("some say", "legend has it").
- Write numbers the way they are spoken when it helps ("eighteen fifty-nine" is fine, "1859" is also fine).
- Output only the narration text."""


def prompt(topic: str, seconds: float, chars: int, outro: str = "") -> str:
    p = (f"Topic: {topic}\n\nWrite the narration for a {seconds:.0f}-second video: about {chars} characters "
         f"(between {int(chars * 0.9)} and {int(chars * 1.1)}).")
    if outro:
        p += f'\nEnd with this exact line: "{outro}"'
    return p


def clean(text: str) -> str:
    text = re.sub(r"^```\w*|```$", "", text.strip(), flags=re.M).strip()
    text = re.sub(r"^(narration|script)\s*:\s*", "", text, flags=re.I)
    text = re.sub(r"\[[^\]]*\]|\([^)]*(music|sfx|pause|beat)[^)]*\)", "", text, flags=re.I)  # stage directions
    text = text.replace("*", "").strip().strip('"').strip()
    return re.sub(r"\s+", " ", text)


def write_script(llm, topic: str, seconds: float, cfg: dict) -> str:
    chars = int(seconds * cfg["script"]["chars_per_second"])
    text = clean(llm.complete(SYSTEM, prompt(topic, seconds, chars, cfg["script"]["outro"])))
    if len(text) < 40:
        raise ValueError(f"the script came back too short ({len(text)} characters): {text!r}")
    return text
