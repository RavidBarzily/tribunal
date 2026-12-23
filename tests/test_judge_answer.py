"""J1 to J3. The JSON rules for both roles are in test_advocate_answer.py."""

import json
from typing import Any

import pytest

from answers import (
    JUDGE_GROUPS,
    JUDGE_TEXTS,
    WRONG_TYPES,
    FieldPath,
    judge_answer,
    with_value,
    without_field,
)
from tribunal.validation import InvalidAnswer, check_judge

FACT_IDS = {"F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"}


def assert_invalid(answer: dict[str, Any]) -> None:
    with pytest.raises(InvalidAnswer):
        check_judge(json.dumps(answer), FACT_IDS)


@pytest.mark.parametrize("verdict", ["JUSTIFIED", "NOT JUSTIFIED"])
def test_allowed_verdicts(verdict: str) -> None:
    answer = judge_answer(verdict=verdict)
    assert check_judge(json.dumps(answer), FACT_IDS) == answer


@pytest.mark.parametrize(
    "verdict",
    [
        "GUILTY",
        "justified",
        "Not Justified",
        "UNJUSTIFIED",
        "JUSTIFIED.",
        " JUSTIFIED",
        "NOT  JUSTIFIED",
        "JUSTIFIED or NOT JUSTIFIED",
    ],
)
def test_other_verdicts(verdict: str) -> None:
    assert_invalid(judge_answer(verdict=verdict))


@pytest.mark.parametrize("path", JUDGE_TEXTS + JUDGE_GROUPS)
def test_judge_missing_field(path: FieldPath) -> None:
    assert_invalid(without_field(judge_answer(), path))


@pytest.mark.parametrize("path", JUDGE_TEXTS)
def test_judge_empty_field(path: FieldPath) -> None:
    assert_invalid(with_value(judge_answer(), path, ""))


@pytest.mark.parametrize("path", JUDGE_TEXTS)
def test_blank_field(path: FieldPath) -> None:
    assert_invalid(with_value(judge_answer(), path, "   "))


@pytest.mark.parametrize("value", WRONG_TYPES)
@pytest.mark.parametrize("path", JUDGE_TEXTS)
def test_judge_text_type(path: FieldPath, value: Any) -> None:
    assert_invalid(with_value(judge_answer(), path, value))


@pytest.mark.parametrize("num_reasons", [2, 3])
def test_reason_count(num_reasons: int) -> None:
    reason = {"reason": "text", "facts": ["F1"]}
    answer = with_value(judge_answer(), ("reasons",), [reason] * num_reasons)
    assert check_judge(json.dumps(answer), FACT_IDS) == answer

    assert_invalid(with_value(judge_answer(), ("reasons",), [reason]))


@pytest.mark.parametrize("idx", [0, 1])
@pytest.mark.parametrize("facts", [[], ["F99"], ["F1", "F99"]])
def test_judge_bad_facts(facts: list[str], idx: int) -> None:
    assert_invalid(with_value(judge_answer(), ("reasons", idx, "facts"), facts))
