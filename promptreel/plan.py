"""Stage 2: the LLM turns the script into a scene plan (JSON), validated against SCHEMA.
Bad JSON gets one retry with the errors shown to the model, then a clear PlanError."""
from __future__ import annotations

import json
import re

import jsonschema

from .timing import norm_words

SETTINGS = ["field", "camp", "town", "desert", "beach", "snow", "forest", "harbour"]
DRESSING = ["trees", "pines", "palms", "cactus", "rocks", "houses", "tents", "flags", "fences", "hay", "barrels", "crates", "carts", "lamps", "boats", "flowers"]
PROPS = ["table", "cannon", "campfire", "sign", "bell", "crops", "chest", "throne", "crate", "barrel", "cart", "tent", "flag", "fence", "hay", "rock", "tree", "lamp", "boat"]
HATS = ["none", "slouch", "officer", "bicorne", "bun", "cap", "kerchief", "top_hat", "helmet", "crown", "bearskin"]
HOLDING = ["none", "rifle", "whip", "briefcase", "sword", "flag", "lantern", "book"]
ANIMALS = ["emu", "rabbit", "horse", "pig", "chicken", "dog", "sheep", "cow"]
ACTIONS = ["stand", "talk", "walk", "run", "march", "cheer", "celebrate", "panic", "point", "fight", "sit", "fall", "sleep", "sad"]
MOODS = ["normal", "smile", "shock", "sad"]
SPOTS = ["center", "left", "right", "back_left", "back_right", "front"]
HERD_ACTIONS = ["stand", "graze", "run", "chase", "swarm", "flee"]
CAMERAS = ["establishing", "wide", "medium", "closeup", "low_hero", "overhead", "over_shoulder"]
MOVES = ["static", "push_in", "pull_out", "pan_left", "pan_right", "orbit", "shake"]
EFFECTS = ["none", "flash", "sepia", "dusk", "night", "smoke", "explosion", "rain", "snow", "confetti"]
SFX = ["none", "whoosh", "thud", "pop", "boing", "bell", "drum"]
EXTRAS = ["villagers", "townsfolk", "soldiers", "sailors"]

HEX = {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
ID = {"type": "string", "pattern": "^[a-z][a-z0-9_]{0,23}$"}
SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "promptreel scene plan",
    "type": "object",
    "required": ["title", "world", "characters", "shots"],
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "minLength": 1, "maxLength": 80},
        "music": {"enum": ["playful", "tense", "epic", "somber"]},
        "world": {
            "type": "object", "required": ["setting"], "additionalProperties": False,
            "properties": {
                "setting": {"enum": SETTINGS},
                "dressing": {"type": "array", "items": {"enum": DRESSING}, "maxItems": 8},
                "extras": {"type": "integer", "minimum": 0, "maximum": 30},
                "extras_style": {"enum": EXTRAS},
                "extras_color": HEX,
                "clouds": {"type": "boolean"}, "birds": {"type": "boolean"},
            },
        },
        "characters": {
            "type": "array", "minItems": 1, "maxItems": 8,
            "items": {
                "type": "object", "required": ["id", "name", "skin", "hair", "shirt", "pants"], "additionalProperties": False,
                "properties": {
                    "id": ID, "name": {"type": "string", "maxLength": 40},
                    "skin": HEX, "hair": HEX, "shirt": HEX, "pants": HEX, "collar": HEX, "shoes": HEX, "belt": HEX,
                    "hat": {"enum": HATS}, "hat_color": HEX, "beard": HEX, "glasses": {"type": "boolean"},
                    "dress": HEX, "apron": HEX, "holding": {"enum": HOLDING},
                    "scale": {"type": "number", "minimum": 0.5, "maximum": 1.4},
                },
            },
        },
        "animals": {
            "type": "array", "maxItems": 4,
            "items": {"type": "object", "required": ["id", "kind"], "additionalProperties": False,
                      "properties": {"id": ID, "kind": {"enum": ANIMALS}, "color": HEX}},
        },
        "shots": {
            "type": "array", "minItems": 1, "maxItems": 30,
            "items": {
                "type": "object", "required": ["say", "camera"], "additionalProperties": False,
                "properties": {
                    "say": {"type": "string", "minLength": 1},
                    "location": {"type": "integer", "minimum": 0, "maximum": 5},
                    "camera": {"enum": CAMERAS},
                    "move": {"enum": MOVES},
                    "cast": {"type": "array", "maxItems": 4, "items": {
                        "type": "object", "required": ["who", "action"], "additionalProperties": False,
                        "properties": {"who": ID, "action": {"enum": ACTIONS}, "mood": {"enum": MOODS}, "spot": {"enum": SPOTS}}}},
                    "herd": {"type": "object", "required": ["animal", "action"], "additionalProperties": False,
                             "properties": {"animal": ID, "action": {"enum": HERD_ACTIONS}, "count": {"type": "integer", "minimum": 1, "maximum": 140}}},
                    "props": {"type": "array", "items": {"enum": PROPS}, "maxItems": 8},
                    "effect": {"enum": EFFECTS},
                    "stamp": {"type": "object", "required": ["text"], "additionalProperties": False,
                              "properties": {"text": {"type": "string", "minLength": 1, "maxLength": 22},
                                             "sub": {"type": "string", "maxLength": 26},
                                             "style": {"enum": ["big", "mid", "white"]}}},
                    "emphasis": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
                    "sfx": {"enum": SFX},
                },
            },
        },
    },
}


class PlanError(ValueError):
    def __init__(self, errors: list[str], raw: str = ""):
        self.errors, self.raw = errors, raw
        super().__init__("the scene plan is invalid:\n  - " + "\n  - ".join(errors))


def extract_json(text: str):
    """The model may wrap JSON in prose or ``` fences; take the outermost {...}."""
    text = re.sub(r"```(?:json)?", "", text)
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        raise PlanError(["the reply contains no JSON object"], text)
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError as e:
        raise PlanError([f"not valid JSON: {e.msg} at line {e.lineno} column {e.colno}"], text) from e


def validate(plan, script: str | None = None) -> list[str]:
    """Return a list of human-readable problems (empty = valid)."""
    v = jsonschema.Draft202012Validator(SCHEMA)
    errs = []
    for e in sorted(v.iter_errors(plan), key=lambda e: list(e.absolute_path)):
        where = "/".join(str(p) for p in e.absolute_path) or "(top level)"
        errs.append(f"{where}: {e.message}")
    if errs or not isinstance(plan, dict):
        return errs
    chars = {c["id"] for c in plan["characters"]}
    animals = {a["id"] for a in plan.get("animals", [])}
    if len(chars) != len(plan["characters"]):
        errs.append("characters: ids must be unique")
    for i, s in enumerate(plan["shots"]):
        for c in s.get("cast", []):
            if c["who"] not in chars:
                errs.append(f"shots/{i}/cast: unknown character '{c['who']}' (known: {', '.join(sorted(chars))})")
        if s.get("herd") and s["herd"]["animal"] not in animals:
            errs.append(f"shots/{i}/herd: unknown animal '{s['herd']['animal']}' (declare it in 'animals')")
    if script is not None:
        said = norm_words(" ".join(s["say"] for s in plan["shots"]))
        want = norm_words(script)
        if said != want:
            n = next((k for k, (a, b) in enumerate(zip(said, want)) if a != b), min(len(said), len(want)))
            got = " ".join(said[max(0, n - 3):n + 4])
            exp = " ".join(want[max(0, n - 3):n + 4])
            errs.append(f"shots: the 'say' parts must add up to the script word for word; they differ at word {n}: got '{got}', expected '{exp}'")
    return errs


SYSTEM = """You are a storyboard artist for short vertical videos made with a blocky 3D toy-like engine.
You turn a narration script into a scene plan: JSON that follows the given JSON Schema exactly.

How the engine works:
- One world (setting + dressing + background extras) for the whole video. Make it busy: 4-8 dressing items and 8-20 extras.
- Characters are rounded block people. Pick period-appropriate colours (hex) and hats. Give the main character something recognisable.
- Each shot is one piece of narration ("say") with a camera framing, an optional move, the cast doing actions, an optional animal herd, props and one effect.
- "location" (0-5) picks where in the world the shot is staged. Keep the same location for shots in the same scene; change it when the story moves.

Rules:
- The "say" fields, read in order, must be the script word for word: no words added, dropped or changed. Split at natural pauses.
- 8-16 shots. Each shot 6-16 words (about 2-5 seconds). Never a shot of only one or two words.
- Vary the framing: start with a striking hook shot, use establishing/wide for context, closeups for reactions, low_hero for big moments.
- Gentle editing: at most 2 shots with "shake" and at most 2 with "flash" or "explosion".
- "stamp" is a short on-screen title (max 22 characters) for key beats (names, dates, numbers, the twist). Use it on 4-8 shots.
- "emphasis" lists 1-3 words from that shot's "say" to highlight in the captions.
- "sfx" is optional and sparse: at most 3 shots in the whole plan, never on consecutive shots.
- "music" picks the mood: playful, tense, epic or somber.
- Output only the JSON object."""


def prompt(script: str, title_hint: str = "") -> str:
    return (f"JSON Schema:\n{json.dumps(SCHEMA)}\n\n"
            + (f"Working title: {title_hint}\n\n" if title_hint else "")
            + f"Script:\n{script}\n\nReturn the scene plan JSON.")


def make_plan(llm, script: str, title_hint: str = "", retries: int = 1) -> dict:
    p = prompt(script, title_hint)
    raw = ""
    for attempt in range(retries + 1):
        raw = llm.complete(SYSTEM, p)
        try:
            plan = extract_json(raw)
            errs = validate(plan, script)
        except PlanError as e:
            errs = e.errors
        if not errs:
            return plan
        if attempt < retries:
            p = (prompt(script, title_hint) + "\n\nYour previous answer had these problems. Fix all of them and return the full corrected JSON:\n- "
                 + "\n- ".join(errs[:20]))
    raise PlanError(errs, raw)
