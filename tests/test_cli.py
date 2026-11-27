import json

from promptreel import cli, doctor, pipeline
from promptreel.build import captions_html, index_html, timeline


def test_bare_topic_routes_to_make(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli.parser().__class__, "parse_args", lambda self, argv: seen.setdefault("argv", argv) and (_ for _ in ()).throw(SystemExit(0)))
    try:
        cli.main(["The Emu War", "--seconds", "50"])
    except SystemExit:
        pass
    assert seen["argv"][:2] == ["make", "The Emu War"]


def test_schema_command_prints_json(capsys):
    assert cli.main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out)["title"] == "promptreel scene plan"


def test_doctor_offline_runs(cfg, capsys):
    doctor.main(cfg, network=False)
    out = capsys.readouterr().out
    assert "ffmpeg" in out and "Kokoro" in out


def test_missing_stage_gives_a_hint(tmp_path, capsys):
    job = pipeline.Job.new("x", 5, "fake:x", tmp_path, "x")
    assert cli.main(["voice", str(job.dir)]) == 2
    assert "run `promptreel script" in capsys.readouterr().err


def test_slugify():
    assert pipeline.slugify("The Pig War of 1859!") == "the-pig-war-of-1859"


def test_built_html_has_one_timeline_per_composition(plan, cfg):
    words = [{"id": f"w{i}", "text": w, "start": 0.1 + i * 0.35, "end": 0.4 + i * 0.35} for i, w in enumerate(" ".join(s["say"] for s in plan["shots"]).split())]
    dur, shots = timeline(plan, words, cfg)
    main = index_html(plan, shots, words, dur, cfg)
    cap = captions_html(words, shots, dur)
    assert 'window.__timelines["main"]' in main and 'data-composition-id="main"' in main
    assert 'window.__timelines["captions"]' in cap and 'data-composition-id="captions"' in cap
    assert "crossorigin" not in main and '<audio id="mix"' in main
    assert 'class="w em"' in cap  # "furious" is emphasised
    assert "@font-face" in main and "@font-face" in cap
