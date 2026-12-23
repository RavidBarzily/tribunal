"""A1 to A3, and the JSON rules that both roles share."""

import json
from collections.abc import Callable
from typing import Any

import pytest

from answers import (
    ADVOCATE_GROUPS,
    ADVOCATE_TEXTS,
    BROKEN_JSON,
    PROSE,
    WRONG_TYPES,
    FieldPath,
    advocate_answer,
    judge_answer,
    with_value,
    without_field,
)
from tribunal.validation import InvalidAnswer, check_advocate, check_judge

FACT_IDS = {"F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"}
CheckAnswer = Callable[[str, set[str]], dict[str, Any]]

both_roles = pytest.mark.parametrize(
    ("check", "answer", "list_name", "objection_name"),
    [
        (check_advocate, advocate_answer(), "argument", "strongest_point_against"),
        (check_judge, judge_answer(), "reasons", "strongest_objection"),
    ],
    ids=["advocate", "judge"],
)


def assert_invalid(check: CheckAnswer, raw_text: str) -> None:
    with pytest.raises(InvalidAnswer):
        check(raw_text, FACT_IDS)


def test_advocate_valid_answer() -> None:
    answer = advocate_answer()
    assert check_advocate(json.dumps(answer), FACT_IDS) == answer


@pytest.mark.parametrize("path", ADVOCATE_TEXTS + ADVOCATE_GROUPS)
def test_advocate_missing_field(path: FieldPath) -> None:
    answer = without_field(advocate_answer(), path)
    assert_invalid(check_advocate, json.dumps(answer))


@pytest.mark.parametrize("path", ADVOCATE_TEXTS)
def test_advocate_empty_field(path: FieldPath) -> None:
    answer = with_value(advocate_answer(), path, "")
    assert_invalid(check_advocate, json.dumps(answer))


@pytest.mark.parametrize("path", ADVOCATE_TEXTS)
def test_blank_field(path: FieldPath) -> None:
    answer = with_value(advocate_answer(), path, "   ")
    assert_invalid(check_advocate, json.dumps(answer))


@pytest.mark.parametrize("value", WRONG_TYPES)
@pytest.mark.parametrize("path", ADVOCATE_TEXTS)
def test_advocate_text_type(path: FieldPath, value: Any) -> None:
    answer = with_value(advocate_answer(), path, value)
    assert_invalid(check_advocate, json.dumps(answer))


@pytest.mark.parametrize("num_points", [0, 2, 4])
def test_advocate_point_count(num_points: int) -> None:
    points = [{"point": "text", "facts": ["F1"]}] * num_points
    answer = with_value(advocate_answer(), ("argument",), points)
    assert_invalid(check_advocate, json.dumps(answer))


@pytest.mark.parametrize("idx", [0, 1, 2])
@pytest.mark.parametrize("facts", [[], ["F99"], ["F1", "F99"]])
def test_advocate_bad_facts(facts: list[str], idx: int) -> None:
    answer = with_value(advocate_answer(), ("argument", idx, "facts"), facts)
    assert_invalid(check_advocate, json.dumps(answer))


def test_closing_limit() -> None:
    longest = with_value(advocate_answer(), ("closing",), " ".join(["word"] * 120))
    assert check_advocate(json.dumps(longest), FACT_IDS) == longest

    too_long = with_value(advocate_answer(), ("closing",), " ".join(["word"] * 121))
    assert_invalid(check_advocate, json.dumps(too_long))


@both_roles
def test_unreadable_answer(
    check: CheckAnswer, answer: dict[str, Any], list_name: str, objection_name: str
) -> None:
    for raw_text in (PROSE, BROKEN_JSON, ""):
        assert_invalid(check, raw_text)


@both_roles
def test_wrong_json_type(
    check: CheckAnswer, answer: dict[str, Any], list_name: str, objection_name: str
) -> None:
    wrong_answers = [
        [answer],
        "text",
        None,
        with_value(answer, (list_name,), "text"),
        with_value(answer, (list_name,), ["one", "two", "three"]),
        with_value(answer, (list_name, 0, "facts"), "F1"),
        with_value(answer, (list_name, 0, "facts"), [["F1"]]),
        with_value(answer, (objection_name,), "text"),
    ]
    for wrong_answer in wrong_answers:
        assert_invalid(check, json.dumps(wrong_answer))


@both_roles
def test_extra_field(
    check: CheckAnswer, answer: dict[str, Any], list_name: str, objection_name: str
) -> None:
    extra_paths = [
        ("confidence",),
        (list_name, 0, "confidence"),
        (objection_name, "confidence"),
    ]
    for path in extra_paths:
        assert_invalid(check, json.dumps(with_value(answer, path, "high")))


@both_roles
def test_text_around_json(
    check: CheckAnswer, answer: dict[str, Any], list_name: str, objection_name: str
) -> None:
    raw_text = json.dumps(answer)
    assert_invalid(check, f"Here is my answer.\n{raw_text}")
    assert_invalid(check, f"{raw_text}\nI hope this helps.")
    assert_invalid(check, f"Here is my answer.\n```json\n{raw_text}\n```")
    assert_invalid(check, f"```json\n{raw_text}\n```\nI hope this helps.")


@both_roles
def test_code_fence(
    check: CheckAnswer, answer: dict[str, Any], list_name: str, objection_name: str
) -> None:
    raw_text = json.dumps(answer, indent=2)
    assert check(f"```json\n{raw_text}\n```", FACT_IDS) == answer
    assert check(f"```\n{raw_text}\n```", FACT_IDS) == answer

    invalid_text = json.dumps(without_field(answer, ("doubt",)))
    assert_invalid(check, f"```json\n{invalid_text}\n```")
