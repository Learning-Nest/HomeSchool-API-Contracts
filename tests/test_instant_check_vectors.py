"""The shared examples decode exactly as docs/client-guide.md describes."""

import base64
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CASES = json.loads((ROOT / "test-vectors" / "instant-check" / "check-vectors.json").read_text(encoding="utf-8"))["cases"]
FIELDS = {
    "single_choice": {"correct"},
    "multi_choice": {"correct"},
    "numeric_input": {"answer"},
    "short_text": {"accepted"},
    "sequence_order": {"correct_order"},
    "match_pairs": {"pairs"},
}


def decode(check):
    data = base64.b64decode(check["data"], validate=True)
    stream = b""
    block = 0
    while len(stream) < len(data):
        stream += hashlib.sha256(f"{check['salt']}:{block}".encode()).digest()
        block += 1
    return json.loads(bytes(a ^ b for a, b in zip(data, stream)).decode("utf-8"))


def test_every_checked_step_type_has_an_example():
    assert {c["type"] for c in CASES} == set(FIELDS)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_example_decodes_to_its_key(case):
    assert case["check"]["v"] == 1
    key = decode(case["check"])
    assert key == case["key"]
    assert FIELDS[case["type"]] <= set(key)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_the_key_is_not_readable_in_the_data(case):
    plain = base64.b64decode(case["check"]["data"])
    assert b"correct" not in plain and b"answer" not in plain and b"accepted" not in plain and b"pairs" not in plain


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_every_example_has_right_and_wrong_answers(case):
    assert case["right"] and case["wrong"]
    assert all(answer not in case["wrong"] for answer in case["right"])
