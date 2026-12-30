import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as gateway


def test_plan_accepts_allowlisted_steps():
    plan = gateway._extract_plan(
        '{"steps":[{"tool":"read_file","description":"Inspect entry point","arguments":{"path":"main.py"}},'
        '{"tool":"run_tests","description":"Run unit tests","arguments":{"command":"pytest"}}]}'
    )
    assert [step["tool"] for step in plan] == ["read_file", "run_tests"]


@pytest.mark.parametrize("raw", [
    "not json",
    '{"steps":[]}',
    '{"steps":[{"tool":"unknown","description":"do anything"}]}',
    '{"steps":[{"tool":"read_file","description":"inspect","arguments":{}}]}',
    '{"steps":[{"tool":"unknown","description":"do anything","arguments":{}}]}',
])
def test_plan_rejects_invalid_or_unapproved_steps(raw):
    with pytest.raises(HTTPException):
        gateway._extract_plan(raw)


def test_plan_caps_step_count():
    raw = '{"steps":[' + ",".join(
        '{"tool":"list_files","description":"inspect","arguments":{}}' for _ in range(13)
    ) + ']}'
    with pytest.raises(HTTPException):
        gateway._extract_plan(raw)
