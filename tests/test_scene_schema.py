"""Structural rules for config.scene. Rules that compare a scene with its key or with other steps live in the backend."""

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schemas" / "activity-content.v2.schema.json").read_text(encoding="utf-8"))
DOC = json.loads((ROOT / "test-vectors" / "activity-v2" / "scene-practice.stored.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
SCENE_STEPS = {s["config"]["scene"]["template"]: i for i, s in enumerate(DOC["steps"]) if "scene" in s["config"]}
ALLOWED = {
    "count_and_tap": "numeric_input",
    "tap_to_choose": "single_choice",
    "pick_all": "multi_choice",
    "sort_into_groups": "multi_choice",
    "drag_to_target": "match_pairs",
    "put_in_order": "sequence_order",
    "story_math": "numeric_input",
    "word_search": "short_text",
}
ACTOR_TEMPLATES = [t for t in ALLOWED if t != "word_search"]


def valid(change=None, template=None):
    doc = copy.deepcopy(DOC)
    if change:
        change(doc["steps"][SCENE_STEPS[template]]["config"]["scene"])
    return VALIDATOR.is_valid(doc)


def test_schema_is_well_formed():
    Draft202012Validator.check_schema(SCHEMA)


def test_examples_cover_every_template_and_validate():
    assert set(SCENE_STEPS) == set(ALLOWED)
    assert not list(VALIDATOR.iter_errors(DOC))


@pytest.mark.parametrize("template", ALLOWED)
@pytest.mark.parametrize("field", ["scene_version", "template"])
def test_required_scene_fields(template, field):
    assert not valid(lambda s: s.pop(field), template)


@pytest.mark.parametrize("template", ALLOWED)
@pytest.mark.parametrize(
    "field,value",
    [("scene_version", 2), ("scene_version", "1"), ("template", "hopscotch"), ("layout", "spiral"),
     ("key", {"correct": ["a"]}), ("goal", {"rule": "selection_equals_set"}), ("correct", ["a"]), ("answer", 5),
     ("motions", {"enter": "explode"}), ("motions", {"on_exit": "bounce"}),
     ("background", {"image": {"asset": "not-an-id", "alt": "x"}}),
     ("background", {"asset": "00000000-0000-0000-0000-000000000099", "alt": "x"}), ("background", {})],
)
def test_bad_common_fields_rejected(template, field, value):
    assert not valid(lambda s: s.__setitem__(field, value), template)


@pytest.mark.parametrize("template", ALLOWED)
def test_background_is_optional_and_accepted(template):
    bg = {"image": {"asset": "00000000-0000-0000-0000-000000000099", "alt": "a farm"}}
    assert valid(lambda s: s.__setitem__("background", bg), template)


@pytest.mark.parametrize("template", ALLOWED)
@pytest.mark.parametrize("step_type", sorted(set(ALLOWED.values())))
def test_template_only_on_its_step_type(template, step_type):
    doc = copy.deepcopy(DOC)
    scene = doc["steps"][SCENE_STEPS[template]]["config"]["scene"]
    target = next(s for s in doc["steps"] if s["type"] == step_type)
    target["config"]["scene"] = scene
    assert VALIDATOR.is_valid(doc) is (ALLOWED[template] == step_type)


@pytest.mark.parametrize("template", ACTOR_TEMPLATES)
def test_actors_required(template):
    assert not valid(lambda s: s.pop("actors"), template)
    assert not valid(lambda s: s.__setitem__("actors", []), template)


@pytest.mark.parametrize("template", ACTOR_TEMPLATES)
@pytest.mark.parametrize("field", ["id", "role", "label"])
def test_actor_required_fields(template, field):
    assert not valid(lambda s: s["actors"][0].pop(field), template)


@pytest.mark.parametrize("template", ACTOR_TEMPLATES)
@pytest.mark.parametrize(
    "field,value",
    [("id", "A B"), ("id", "x" * 33), ("role", "bin"), ("label", ""), ("label", "x" * 201), ("ref", "A B"),
     ("picture_brief", ""), ("picture_brief", "x" * 301), ("url", "http://example.com/a.png"),
     ("image", {"asset": "00000000-0000-0000-0000-000000000001"})],
)
def test_bad_actor_fields_rejected(template, field, value):
    assert not valid(lambda s: s["actors"][0].__setitem__(field, value), template)


@pytest.mark.parametrize("count,ok", [(1, False), (2, True), (12, True), (13, False), (0, False), (2.5, False)])
def test_counted_count_limits(count, ok):
    assert valid(lambda s: s["actors"][0].__setitem__("count", count), "count_and_tap") is ok


def test_counted_needs_count_and_others_must_not_have_it():
    assert not valid(lambda s: s["actors"][0].pop("count"), "count_and_tap")
    assert not valid(lambda s: s["actors"][0].__setitem__("count", 3), "tap_to_choose")


@pytest.mark.parametrize("n,ok", [(16, True), (17, False)])
def test_actor_maximum(n, ok):
    def change(s):
        s["actors"] = [{**s["actors"][0], "id": f"a{i}"} for i in range(n)]

    assert valid(change, "tap_to_choose") is ok


@pytest.mark.parametrize("field", ["bins", "select_bin"])
def test_sort_needs_bins(field):
    assert not valid(lambda s: s.pop(field), "sort_into_groups")


@pytest.mark.parametrize("n", [0, 1, 3])
def test_sort_needs_exactly_two_bins(n):
    assert not valid(lambda s: s.__setitem__("bins", [{"id": f"b{i}", "label": "x"} for i in range(n)]),
                     "sort_into_groups")


@pytest.mark.parametrize("template", [t for t in ALLOWED if t != "sort_into_groups"])
def test_bins_only_for_sorting(template):
    assert not valid(lambda s: s.__setitem__("select_bin", "yes"), template)
    assert not valid(lambda s: s.__setitem__("bins", [{"id": "a", "label": "a"}, {"id": "b", "label": "b"}]), template)


@pytest.mark.parametrize("field", ["grid", "words"])
def test_word_search_needs_grid_and_words(field):
    assert not valid(lambda s: s.pop(field), "word_search")


def test_word_search_has_no_actors():
    assert not valid(lambda s: s.__setitem__("actors", [{"id": "a", "role": "choice", "label": "a"}]), "word_search")


@pytest.mark.parametrize("template", ACTOR_TEMPLATES)
def test_grid_only_for_word_search(template):
    assert not valid(lambda s: s.__setitem__("grid", {"cells": [["a"] * 4] * 4}), template)


@pytest.mark.parametrize("rows,cols,ok", [(3, 4, False), (4, 3, False), (4, 4, True), (10, 10, True),
                                          (11, 4, False), (4, 11, False)])
def test_grid_size(rows, cols, ok):
    assert valid(lambda s: s["grid"].__setitem__("cells", [["a"] * cols] * rows), "word_search") is ok


def test_hindi_cells_allowed():
    assert valid(lambda s: s["grid"].__setitem__("cells", [["गा", "य", "दू", "ध"]] * 4), "word_search")


@pytest.mark.parametrize(
    "field,value",
    [("word", "A"), ("word", "x" * 41), ("row", -1), ("row", 10), ("col", -1), ("col", 10), ("direction", "left"),
     ("direction", "up"), ("step_id", "A B")],
)
def test_bad_word_fields(field, value):
    assert not valid(lambda s: s["words"][0].__setitem__(field, value), "word_search")


@pytest.mark.parametrize("field", ["step_id", "word", "row", "col", "direction"])
def test_word_required_fields(field):
    assert not valid(lambda s: s["words"][0].pop(field), "word_search")


@pytest.mark.parametrize("n,ok", [(0, False), (1, True), (8, True), (9, False)])
def test_word_count(n, ok):
    assert valid(lambda s: s.__setitem__("words", [s["words"][0]] * n), "word_search") is ok


def test_activity_without_scenes_still_valid():
    doc = json.loads((ROOT / "test-vectors" / "activity-v2" / "mixed-practice.stored.json").read_text(encoding="utf-8"))
    assert not list(VALIDATOR.iter_errors(doc))


@pytest.mark.parametrize("story,ok", [
    ({"operation": "add"}, True), ({"operation": "take_away", "take": 2}, True),
    ({"operation": "equal_groups", "groups": 3}, True), ({"operation": "take_away"}, False),
    ({"operation": "equal_groups"}, False), ({"operation": "add", "take": 1}, False),
    ({"operation": "add", "groups": 2}, False), ({"operation": "divide"}, False), ({}, False),
    ({"operation": "take_away", "take": 0}, False), ({"operation": "equal_groups", "groups": 1}, False),
    ({"operation": "equal_groups", "groups": 7}, False), ({"operation": "add", "answer": 5}, False),
])
def test_story_shapes(story, ok):
    assert valid(lambda s: s.__setitem__("story", story), "story_math") is ok


def test_story_is_required_and_only_for_story_math():
    assert not valid(lambda s: s.pop("story"), "story_math")
    assert not valid(lambda s: s.__setitem__("story", {"operation": "add"}), "count_and_tap")


def test_one_picture_is_allowed_in_a_story_but_not_in_counting():
    assert valid(lambda s: s["actors"][1].__setitem__("count", 1), "story_math")
    assert not valid(lambda s: s["actors"][0].__setitem__("count", 1), "count_and_tap")


@pytest.mark.parametrize("template", [t for t in ALLOWED if t != "put_in_order"])
def test_number_line_only_for_ordering(template):
    assert not valid(lambda s: s.__setitem__("layout", "number_line"), template)
    assert not valid(lambda s: s.__setitem__("line", {"start": "a", "end": "b"}), template)


@pytest.mark.parametrize("line,ok", [({"start": "a", "end": "b"}, True), ({"start": "a"}, False),
                                     ({"start": "", "end": "b"}, False), ({"start": "x" * 41, "end": "b"}, False)])
def test_line_labels(line, ok):
    assert valid(lambda s: s.__setitem__("line", line), "put_in_order") is ok


def test_line_labels_need_the_number_line_layout():
    assert not valid(lambda s: s.__setitem__("layout", "row"), "put_in_order")
