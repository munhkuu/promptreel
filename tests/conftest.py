import json
import pathlib

import pytest

FIX = pathlib.Path(__file__).parent / "fixtures"


@pytest.fixture
def plan():
    return json.loads((FIX / "plan.json").read_text())


@pytest.fixture
def script(plan):
    return " ".join(s["say"] for s in plan["shots"])


@pytest.fixture
def cfg():
    from promptreel import config
    return config.load(None, warn=False)
