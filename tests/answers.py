"""Valid answers, and the bad answers listed in SPEC.md section 6."""

import copy
import json
from typing import Any

ADVOCATES = ("daenerys_targaryen", "grey_worm", "jon_snow", "tyrion_lannister")
JUDGES = ("judge_a", "judge_b", "judge_c")
AGENTS = ADVOCATES + JUDGES

FieldPath = tuple[str | int, ...]

ADVOCATE_TEXTS: list[FieldPath] = [
    ("position",),
    ("argument", 0, "point"),
    ("argument", 2, "point"),
    ("strongest_point_against", "point"),
    ("strongest_point_against", "answer"),
    ("doubt",),
    ("closing",),
]
ADVOCATE_GROUPS: list[FieldPath] = [
    ("argument",),
    ("argument", 0, "facts"),
    ("argument", 2, "facts"),
    ("strongest_point_against",),
]
JUDGE_TEXTS: list[FieldPath] = [
    ("verdict",),
    ("main_principle",),
    ("reasons", 0, "reason"),
    ("reasons", 1, "reason"),
    ("strongest_objection", "objection"),
    ("strongest_objection", "answer"),
    ("doubt",),
]
JUDGE_GROUPS: list[FieldPath] = [
    ("reasons",),
    ("reasons", 0, "facts"),
    ("reasons", 1, "facts"),
    ("strongest_objection",),
]

PROSE = (
    "This case is a hard one, and both sides deserve respect.\n\n"
    "The oath mattered, and so did the people of the city.\n\n"
    "In the end, a reader must think about duty and about harm."
)
BROKEN_JSON = '{"position": "text", "argument": ['
WRONG_TYPES: list[Any] = [None, 5, True, ["text"], {"text": "text"}]


def mark(agent: str) -> str:
    """Return a word that appears only in this agent's answer."""
    return "zz" + agent.replace("_", "")


def advocate_answer(agent: str = "jon_snow") -> dict[str, Any]:
    word = mark(agent)
    return {
        "position": f"{word} position",
        "argument": [
            {"point": f"{word} first point", "facts": ["F1"]},
            {"point": f"{word} second point", "facts": ["F2"]},
            {"point": f"{word} third point", "facts": ["F3"]},
        ],
        "strongest_point_against": {
            "point": f"{word} point against",
            "answer": f"{word} reply to it",
        },
        "doubt": f"{word} doubt",
        "closing": f"{word} closing",
    }


def judge_answer(
    agent: str = "judge_a", verdict: str = "JUSTIFIED"
) -> dict[str, Any]:
    word = mark(agent)
    return {
        "verdict": verdict,
        "main_principle": f"{word} principle",
        "reasons": [
            {"reason": f"{word} first reason", "facts": ["F1"]},
            {"reason": f"{word} second reason", "facts": ["F2"]},
        ],
        "strongest_objection": {
            "objection": f"{word} objection",
            "answer": f"{word} reply to it",
        },
        "doubt": f"{word} doubt",
    }


def valid_answer(agent: str) -> dict[str, Any]:
    if agent in JUDGES:
        return judge_answer(agent)
    return advocate_answer(agent)


def with_value(answer: dict[str, Any], path: FieldPath, value: Any) -> dict[str, Any]:
    """Return a copy of the answer with one field set to the value."""
    changed = copy.deepcopy(answer)
    parent: Any = changed
    for step in path[:-1]:
        parent = parent[step]
    parent[path[-1]] = value
    return changed


def without_field(answer: dict[str, Any], path: FieldPath) -> dict[str, Any]:
    """Return a copy of the answer with one field removed."""
    changed = copy.deepcopy(answer)
    parent: Any = changed
    for step in path[:-1]:
        parent = parent[step]
    del parent[path[-1]]
    return changed


def answer_texts(value: Any) -> list[str]:
    """Return every text in an answer, including the fact IDs."""
    if isinstance(value, str):
        return [value]

    children = value.values() if isinstance(value, dict) else value
    texts: list[str] = []
    for child in children:
        texts.extend(answer_texts(child))
    return texts


def missing_doubt(agent: str) -> str:
    return json.dumps(without_field(valid_answer(agent), ("doubt",)))


def items_field(agent: str) -> str:
    """Return the name of the list that holds the agent's points or reasons."""
    return "reasons" if agent in JUDGES else "argument"


def bad_answers(agent: str) -> list[str]:
    """Return at least one answer for each format rule the agent can break."""
    answer = valid_answer(agent)
    items = items_field(agent)
    changed = [
        with_value(answer, ("doubt",), "   "),
        with_value(answer, ("doubt",), 5),
        with_value(answer, ("confidence",), "high"),
        with_value(answer, (items,), answer[items][:1]),
        with_value(answer, (items, 0, "facts"), []),
        with_value(answer, (items, 0, "facts"), ["F99"]),
    ]
    if agent in JUDGES:
        for verdict in ("GUILTY", "JUSTIFIED.", "NOT JUSTIFIED."):
            changed.append(with_value(answer, ("verdict",), verdict))
    else:
        changed.append(with_value(answer, ("closing",), " ".join(["word"] * 121)))

    text_around = f"Here is my answer.\n{json.dumps(answer)}"
    unreadable = [PROSE, BROKEN_JSON, "", text_around, missing_doubt(agent)]
    return unreadable + [json.dumps(bad_answer) for bad_answer in changed]
