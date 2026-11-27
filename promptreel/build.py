"""Stage 4: write a HyperFrames project (index.html + captions sub-composition + the blocky 3D runtime)."""
from __future__ import annotations

import html
import json
import pathlib
import shutil

from .timing import caption_groups, caption_size, caption_windows, duration, merge_short, norm_words, shot_times

ASSETS = pathlib.Path(__file__).parent / "assets"
FONT_CSS = """@font-face { font-family: 'Archivo Black'; src: url('fonts/ArchivoBlack-Regular.ttf') format('truetype'); }
@font-face { font-family: 'League Gothic'; src: url('fonts/LeagueGothic.ttf') format('truetype'); }"""


def timeline(plan: dict, words: list[dict], cfg: dict) -> tuple[float, list[dict]]:
    """Give every shot t0/t1 (seconds) and a location; fold too-short shots into their neighbours."""
    dur = duration(words, cfg["video"]["tail_seconds"])
    shots = [dict(s) for s in plan["shots"]]
    for i, (s, (t0, t1)) in enumerate(zip(shots, shot_times(shots, words, dur))):
        s["t0"], s["t1"] = t0, t1
        s.setdefault("location", (i // 2) % 6)
    shots = merge_short(shots, cfg["video"]["min_shot_seconds"])
    shots[0]["t0"], shots[-1]["t1"] = 0.0, dur
    return dur, shots


def sfx_requests(shots: list[dict]) -> list[tuple[float, str]]:
    return [(s["t0"] + 0.05, s["sfx"]) for s in shots if s.get("sfx") not in (None, "none")]


def captions_html(words: list[dict], shots: list[dict], dur: float) -> str:
    emph = set()
    for s in shots:  # emphasised word = its normalized form inside that shot's time window
        for e in s.get("emphasis", []):
            for tok in norm_words(e):
                emph.add((tok, s["t0"], s["t1"]))

    def is_em(w):
        return any(tok in norm_words(w["text"]) and a <= w["start"] < b for tok, a, b in emph)

    groups = caption_groups(words)
    wins = caption_windows(groups, dur)
    rows, js = [], []
    for i, (g, (t0, t1)) in enumerate(zip(groups, wins)):
        text = " ".join(w["text"] for w in g).upper()
        spans = " ".join(f'<span id="cw{w["id"][1:]}" class="w{" em" if is_em(w) else ""}">{html.escape(w["text"].upper())}</span>' for w in g)
        rows.append(f'<div id="cg{i}" class="grp" style="font-size:{caption_size(text)}px">{spans}</div>')
        js.append(f'tl.set("#cg{i}", {{ opacity: 1, visibility: "visible" }}, {t0:.3f}); tl.fromTo("#cg{i}", {{ scale: 0.92 }}, {{ scale: 1, duration: 0.14, ease: "power3.out", immediateRender: false }}, {t0:.3f});')
        for w in g:
            wid = w["id"][1:]
            if not is_em(w):
                js.append(f'tl.set("#cw{wid}", {{ color: "#FFD21F" }}, {max(t0, w["start"]):.3f}); tl.set("#cw{wid}", {{ color: "#FFFFFF" }}, {w["end"]:.3f});')
        js.append(f'tl.to("#cg{i}", {{ opacity: 0, duration: 0.08 }}, {t1 - 0.08:.3f}); tl.set("#cg{i}", {{ opacity: 0, visibility: "hidden" }}, {t1:.3f});')
    nl = "\n"
    return f"""<template id="captions-template">
<style>
{FONT_CSS}
#captions-root {{ position:absolute; inset:0; }}
#captions-root .grp {{ position:absolute; left:125px; width:650px; top:988px; height:170px; display:flex; flex-wrap:wrap; align-items:flex-end; justify-content:center;
  text-align:center; font-family:'Archivo Black', sans-serif; color:#FFFFFF; -webkit-text-stroke:10px #111; paint-order:stroke fill; line-height:1; opacity:0; visibility:hidden; overflow:visible; }}
#captions-root .w {{ margin:0 0.12em; }}
#captions-root .em {{ color:#FFD21F; }}
</style>
<div id="captions-root" data-composition-id="captions" data-width="1080" data-height="1920">
{nl.join(rows)}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{nl.join(js)}
tl.to({{}}, {{ duration: 0 }}, {dur});
window.__timelines["captions"] = tl;
</script>
</template>
"""


def index_html(plan: dict, shots: list[dict], words: list[dict], dur: float, cfg: dict) -> str:
    v = cfg["video"]
    stamps_html, stamps_js, fx_js = [], [], []
    for i, s in enumerate(shots):
        st = s.get("stamp")
        if st:
            a, b = s["t0"] + 0.05, min(s["t1"], s["t0"] + 2.8)
            cls = {"big": "big", "mid": "mid", "white": "white"}.get(st.get("style", ""), "")
            sub = f"<small>{html.escape(st['sub'])}</small>" if st.get("sub") else ""
            stamps_html.append(f'      <div id="st{i}" class="stamp {cls} clip" data-start="{max(0, a - 0.1):.2f}" data-duration="{b - a + 0.2:.2f}" data-track-index="4">{html.escape(st["text"].upper())}{sub}</div>')
            stamps_js.append(f'      stamp("#st{i}", {a:.3f}, {b:.3f});')
        ef = s.get("effect", "none")
        if ef in ("flash", "explosion"):
            fx_js.append(f'      flash({s["t0"] + 0.02:.3f}, {0.55 if ef == "flash" else 0.7});')
        if ef == "sepia":
            fx_js.append(f'      tl.fromTo("#stage", {{ filter: "sepia(0) contrast(1)" }}, {{ filter: "sepia(0.75) contrast(1.05)", duration: 0.2, immediateRender: false }}, {s["t0"]:.3f});'
                         f' tl.to("#stage", {{ filter: "sepia(0) contrast(1)", duration: 0.2 }}, {max(s["t0"] + 0.2, s["t1"] - 0.2):.3f});')
        if i > 0 and v["cut_dip_seconds"] > 0:
            h = v["cut_dip_seconds"] / 2
            fx_js.append(f'      dip({s["t0"] - h:.3f}, {h:.3f}, {v["cut_dip_opacity"]});')
    reel = {"dur": dur, "world": plan["world"], "characters": plan["characters"], "animals": plan.get("animals", []),
            "shots": [{k: s[k] for k in ("t0", "t1", "location", "camera", "move", "cast", "herd", "props", "effect") if k in s} for s in shots]}
    nl = "\n"
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={v['width']}, height={v['height']}" />
    <title>{html.escape(plan['title'])}</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      {FONT_CSS}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {v['width']}px; height: {v['height']}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
      #stage {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%; }}
      .fx {{ position: absolute; inset: 0; pointer-events: none; }}
      #flash {{ background: #fffaf0; opacity: 0; }}
      #dip {{ background: #000; opacity: 0; }}
      #vig {{ background: radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.45) 100%); }}
      .stamp {{ position: absolute; left: 120px; width: 840px; top: 330px; text-align: center; font-family: 'League Gothic', sans-serif;
        font-size: 190px; line-height: 0.88; color: #FFD21F; -webkit-text-stroke: 11px #111; paint-order: stroke fill; opacity: 0; }}
      .stamp.white {{ color: #fff; }} .stamp.mid {{ font-size: 130px; }} .stamp.big {{ font-size: 240px; }}
      .stamp small {{ display: block; font-size: 0.42em; color: #fff; margin-top: 14px; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="{v['width']}" data-height="{v['height']}">
      <canvas id="stage" class="clip" data-layout-allow-overflow data-start="0" data-duration="{dur}" data-track-index="1" width="{v['width']}" height="{v['height']}"></canvas>
      <div id="vig" class="fx clip" data-start="0" data-duration="{dur}" data-track-index="2" data-layout-ignore></div>
      <div id="dip" class="fx clip" data-start="0" data-duration="{dur}" data-track-index="3" data-layout-ignore></div>
      <div id="flash" class="fx clip" data-start="0" data-duration="{dur}" data-track-index="3" data-layout-ignore></div>
{nl.join(stamps_html)}
      <div id="captions" class="clip" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{dur}" data-track-index="5" data-track-kind="captions" data-width="{v['width']}" data-height="{v['height']}" style="z-index:5"></div>
      <audio id="mix" class="clip" src="assets/mix.wav" data-start="0" data-duration="{dur}" data-track-index="6" data-volume="1"></audio>
    </div>
    <script>
      window.REEL = {json.dumps(reel, separators=(",", ":"))};
      const tl = gsap.timeline({{ paused: true }});
      gsap.set(".stamp", {{ opacity: 0 }});
      const stamp = (id, a, b) => {{ tl.fromTo(id, {{ opacity: 0, scale: 1.25 }}, {{ opacity: 1, scale: 1, duration: 0.18, ease: "power3.out", immediateRender: false }}, a); tl.to(id, {{ opacity: 0, duration: 0.15 }}, b - 0.15); }};
      const flash = (t, peak) => {{ tl.fromTo("#flash", {{ opacity: 0 }}, {{ opacity: peak, duration: 0.06, immediateRender: false }}, t); tl.to("#flash", {{ opacity: 0, duration: 0.35, ease: "power2.in" }}, t + 0.1); }};
      const dip = (t, h, op) => {{ tl.fromTo("#dip", {{ opacity: 0 }}, {{ opacity: op, duration: h, ease: "sine.in", immediateRender: false }}, Math.max(0, t)); tl.to("#dip", {{ opacity: 0, duration: h, ease: "sine.out" }}, Math.max(0, t) + h); }};
{nl.join(stamps_js)}
{nl.join(fx_js)}
      tl.to({{}}, {{ duration: 0 }}, {dur});
      window.__timelines["main"] = tl;
    </script>
    <script type="module" src="lib/reel.js"></script>
  </body>
</html>
"""


def write_project(project: str | pathlib.Path, plan: dict, shots: list[dict], words: list[dict], dur: float, mix_wav: str | pathlib.Path, cfg: dict) -> pathlib.Path:
    p = pathlib.Path(project)
    (p / "compositions").mkdir(parents=True, exist_ok=True)
    (p / "assets").mkdir(exist_ok=True)
    for sub in ("lib", "fonts"):
        if (p / sub).exists():
            shutil.rmtree(p / sub)
        shutil.copytree(ASSETS / sub, p / sub)
    shutil.copyfile(mix_wav, p / "assets" / "mix.wav")
    (p / "compositions" / "captions.html").write_text(captions_html(words, shots, dur))
    (p / "index.html").write_text(index_html(plan, shots, words, dur, cfg))
    (p / "hyperframes.json").write_text(json.dumps({"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                                                    "paths": {"blocks": "compositions", "assets": "assets"}, "authoringSkill": "hyperframes"}, indent=2))
    ver = cfg["render"]["hyperframes_version"]
    (p / "package.json").write_text(json.dumps({"name": "promptreel-project", "private": True, "type": "module", "scripts": {
        "dev": f"npx --yes hyperframes@{ver} preview", "check": f"npx --yes hyperframes@{ver} check", "render": f"npx --yes hyperframes@{ver} render"}}, indent=2))
    return p
