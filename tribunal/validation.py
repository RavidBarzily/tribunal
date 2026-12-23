"""Checks the format of a model's answer.

An error text goes back to the model as a retry note. It names the broken rule
and never quotes the answer, so it cannot steer the content.
"""

import json
import re
from typing import Any

ADVOCATE_FIELDS = (
    "position",
    "argument",
    "strongest_point_against",
    "doubt",
    "closing",
)
JUDGE_FIELDS = (
    "verdict",
    "main_principle",
    "reasons",
    "strongest_objection",
    "doubt",
)
VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")
NUM_POINTS = 3
MIN_REASONS = 2
MAX_CLOSING_WORDS = 120
CODE_FENCE = re.compile(
    r"```(?:json)?[ \t]*\n(.*)\n[ \t]*```", re.DOTALL | re.IGNORECASE
)


class InvalidAnswer(Exception):
    """The answer breaks a format rule, which the error text names."""


def check_advocate(raw_text: str, fact_ids: set[str]) -> dict[str, Any]:
    """Return the advocate's answer, or raise InvalidAnswer."""
    answer = read_json(raw_text)
    check_fields(answer, ADVOCATE_FIELDS, "The answer")
    for name in ("position", "doubt", "closing"):
        check_text(answer[name], name)
    point_against = answer["strongest_point_against"]
    check_text_group(point_against, ("point", "answer"), "strongest_point_against")

    points = answer["argument"]
    if not isinstance(points, list) or len(points) != NUM_POINTS:
        raise InvalidAnswer(f'"argument" must be a list of {NUM_POINTS} points.')
    check_cited_items(points, "point", "argument", fact_ids)

    if len(answer["closing"].split()) > MAX_CLOSING_WORDS:
        raise InvalidAnswer(f'"closing" must have {MAX_CLOSING_WORDS} words or fewer.')
    return answer


def check_judge(raw_text: str, fact_ids: set[str]) -> dict[str, Any]:
    """Return the judge's answer, or raise InvalidAnswer."""
    answer = read_json(raw_text)
    check_fields(answer, JUDGE_FIELDS, "The answer")
    if answer["verdict"] not in VERDICTS:
        # Both verdicts are always named, so the note favors neither.
        raise InvalidAnswer(f'"verdict" must be exactly {" or ".join(VERDICTS)}.')
    for name in ("main_principle", "doubt"):
        check_text(answer[name], name)
    check_text_group(
        answer["strongest_objection"], ("objection", "answer"), "strongest_objection"
    )

    reasons = answer["reasons"]
    if not isinstance(reasons, list) or len(reasons) < MIN_REASONS:
        raise InvalidAnswer(f'"reasons" must be a list of {MIN_REASONS} or more.')
    check_cited_items(reasons, "reason", "reasons", fact_ids)
    return answer


def read_json(raw_text: str) -> Any:
    """Return the parsed JSON, after removing a code fence around it."""
    text = raw_text.strip()
    fence = CODE_FENCE.fullmatch(text)
    if fence is not None:
        text = fence.group(1)

    try:
        return json.loads(text, object_pairs_hook=build_object)
    except (ValueError, RecursionError) as error:
        raise InvalidAnswer(
            "The answer must be one valid JSON object with no text around it."
        ) from error


def build_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object, refusing a field that appears twice."""
    fields = dict(pairs)
    # Python would silently keep the last value, which could be a second verdict.
    if len(fields) != len(pairs):
        raise InvalidAnswer("Each field must appear only once.")
    return fields


def check_fields(value: Any, names: tuple[str, ...], place: str) -> None:
    """Check that the value is an object with exactly the named fields."""
    if not isinstance(value, dict):
        raise InvalidAnswer(f"{place} must be a JSON object.")

    for name in names:
        if name not in value:
            raise InvalidAnswer(f'{place} must have the field "{name}".')
    if len(value) != len(names):
        raise InvalidAnswer(f"{place} must have only these fields: {', '.join(names)}.")


def check_text(value: Any, name: str) -> None:
    if not isinstance(value, str) or value.strip() == "":
        raise InvalidAnswer(f'"{name}" must be text and must not be empty.')


def check_text_group(value: Any, names: tuple[str, ...], place: str) -> None:
    """Check an object that holds only texts."""
    check_fields(value, names, f'"{place}"')
    for name in names:
        check_text(value[name], f"{place}.{name}")


def check_cited_items(
    items: list[Any], text_name: str, place: str, fact_ids: set[str]
) -> None:
    """Check that each item has a text and cites only facts that exist."""
    for item in items:
        check_fields(item, (text_name, "facts"), f'Each item in "{place}"')
        check_text(item[text_name], f"{place}.{text_name}")
        check_facts(item["facts"], place, fact_ids)


def check_facts(facts: Any, place: str, fact_ids: set[str]) -> None:
    if not isinstance(facts, list) or not facts:
        raise InvalidAnswer(f'Each item in "{place}" must cite at least one fact ID.')

    for fact_id in facts:
        if not isinstance(fact_id, str) or fact_id not in fact_ids:
            raise InvalidAnswer(
                f'Every fact ID cited in "{place}" must exist in the charge sheet.'
            )
