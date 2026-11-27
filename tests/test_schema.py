import copy
import json

import pytest

from promptreel.llm import FakeBackend
from promptreel.plan import PlanError, extract_json, make_plan, validate


def test_fixture_plan_is_valid(plan, script):
    assert validate(plan, script) == []


@pytest.mark.parametrize("mutate, needle", [
    (lambda p: p.pop("shots"), "'shots' is a required property"),
    (lambda p: p["world"].update(setting="moon"), "world/setting"),
    (lambda p: p["shots"][0].update(camera="drone"), "shots/0/camera"),
    (lambda p: p["characters"][0].update(skin="red"), "characters/0/skin"),
    (lambda p: p["shots"][0]["cast"][0].update(who="napoleon"), "unknown character 'napoleon'"),
    (lambda p: p["shots"][0]["herd"].update(animal="emu"), "unknown animal 'emu'"),
    (lambda p: p["shots"][0].update(stamp={"text": "X" * 30}), "shots/0/stamp/text"),
    (lambda p: p["shots"][0].update(extra=1), "Additional properties"),
])
def test_invalid_plans_explain_the_problem(plan, script, mutate, needle):
    p = copy.deepcopy(plan)
    mutate(p)
    errs = validate(p, script)
    assert errs and any(needle in e for e in errs), errs


def test_say_must_match_script_word_for_word(plan, script):
    p = copy.deepcopy(plan)
    p["shots"][1]["say"] = p["shots"][1]["say"].replace("furious", "angry")
    errs = validate(p, script)
    assert any("word for word" in e and "angry" in e for e in errs)


def test_punctuation_and_case_do_not_matter(plan, script):
    assert validate(plan, script.upper().replace(",", "").replace(".", "!")) == []


def test_extract_json_from_fenced_reply(plan):
    raw = "Here you go:\n```json\n" + json.dumps(plan) + "\n```\nEnjoy."
    assert extract_json(raw) == plan


def test_bad_json_gets_one_retry_then_succeeds(plan, script):
    llm = FakeBackend(["{not json}", json.dumps(plan)])
    assert make_plan(llm, script) == plan
    assert len(llm.calls) == 2
    assert "not valid JSON" in llm.calls[1][1]  # the retry tells the model what was wrong


def test_bad_twice_raises_clear_error(script):
    llm = FakeBackend(["nope", '{"title": "x"}'])
    with pytest.raises(PlanError) as e:
        make_plan(llm, script)
    assert "'world' is a required property" in str(e.value)
    assert e.value.raw == '{"title": "x"}'
