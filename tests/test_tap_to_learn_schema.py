"""Structural rules for the tap_to_learn scene on an instruction step."""

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schemas" / "activity-content.v2.schema.json").read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "test-vectors" / "activity-v2" / "scene-practice.stored.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)


def sticker(i, **extra):
    return {"id": f"s{i}", "role": "sticker", "label": f"Place {i}", "info": "It helps us.", **extra}


def doc(change=None):
    d = copy.deepcopy(BASE)
    step = {
        "id": "n1",
        "type": "instruction",
        "prompt": "Tap a picture.",
        "config": {"scene": {"scene_version": 1, "template": "tap_to_learn", "actors": [sticker(1, x=0.5, y=0.25), sticker(2)]}},
    }
    d["steps"].insert(0, step)
    if change:
        change(step)
    return d


def valid(change=None):
    return VALIDATOR.is_valid(doc(change))


def test_a_tap_to_learn_instruction_step_is_valid():
    assert not list(VALIDATOR.iter_errors(doc()))


def test_other_templates_are_not_allowed_on_an_instruction_step():
    assert not valid(lambda s: s["config"]["scene"].__setitem__("template", "count_and_tap"))


def test_tap_to_learn_is_not_allowed_on_other_steps():
    d = copy.deepcopy(BASE)
    step = next(s for s in d["steps"] if s["type"] == "single_choice")
    step["config"]["scene"] = doc()["steps"][0]["config"]["scene"]
    assert not VALIDATOR.is_valid(d)


def test_position_is_a_fraction():
    assert not valid(lambda s: s["config"]["scene"]["actors"][0].__setitem__("x", 1.5))
    assert not valid(lambda s: s["config"]["scene"]["actors"][0].__setitem__("y", -0.1))


def test_info_cannot_be_empty():
    assert not valid(lambda s: s["config"]["scene"]["actors"][0].__setitem__("info", ""))
