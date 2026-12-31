"""Section 2: outside text in protocol.md is on one line, and otherwise unchanged."""

import json
from pathlib import Path

import pytest

from answers import JUDGES, advocate_answer, judge_answer, with_value
from run_helpers import (
    agent_row,
    make_client,
    numbered_case,
    read_arguments,
    run_case,
)
from tribunal.model_client import ModelReply, ModelUnavailable
from tribunal.run import RunResult

# Every line break that Python knows. The first one is a single break.
LINE_BREAKS = [
    "\r\n",
    "\n",
    "\r",
    "\v",
    "\f",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x85",
    "\u2028",
    "\u2029",
]
ODD_TEXT = "two  spaces,\ta tab, a | bar, **stars** and # a sign"


def protocol_lines(result: RunResult) -> list[str]:
    """Split the file on every line break, without translating any of them."""
    content = (result.run_dir / "protocol.md").read_bytes()
    return content.decode("utf-8").splitlines()


@pytest.mark.parametrize("line_break", LINE_BREAKS)
def test_line_breaks_become_spaces(tmp_path: Path, line_break: str) -> None:
    text = f"zzone{line_break}zztwo"
    argument = with_value(advocate_answer("jon_snow"), ("closing",), text)
    ruling = with_value(judge_answer("judge_a"), ("reasons", 0, "reason"), text)
    client = make_client(
        {
            "jon_snow": [json.dumps(argument)],
            "judge_a": [json.dumps(ruling)],
            "grey_worm": [ModelReply(json.dumps(advocate_answer()), text, 1, 1, 0.0)],
            "judge_b": [ModelUnavailable(text)] * 3,
        }
    )
    lines = protocol_lines(run_case(tmp_path, client))

    assert "- Closing: zzone zztwo" in lines
    assert "- Reason 1: zzone zztwo [F1]" in lines
    protocol = "\n".join(lines)
    assert agent_row(protocol, "grey_worm")[1] == "zzone zztwo"
    assert "zzone zztwo" in agent_row(protocol, "judge_b")[5]


def test_nothing_else_changes(tmp_path: Path) -> None:
    argument = with_value(advocate_answer("jon_snow"), ("doubt",), ODD_TEXT)
    ruling = with_value(judge_answer("judge_a"), ("main_principle",), ODD_TEXT)
    client = make_client(
        {
            "jon_snow": [json.dumps(argument)],
            "judge_a": [json.dumps(ruling)],
            "judge_b": [ModelUnavailable("busy  twice")] * 3,
        }
    )
    lines = protocol_lines(run_case(tmp_path, client))

    assert f"- Doubt: {ODD_TEXT}" in lines
    assert f"- Main principle: {ODD_TEXT}" in lines
    assert "busy  twice" in agent_row("\n".join(lines), "judge_b")[5]


def test_judges_get_original_arguments(tmp_path: Path) -> None:
    text = "zz" + "zz".join(LINE_BREAKS) + "zz"
    argument = with_value(advocate_answer("jon_snow"), ("closing",), text)
    client = make_client({"jon_snow": [json.dumps(argument)]})
    run_case(tmp_path, client)

    judge_calls = [call for call in client.calls if call.agent in JUDGES]
    assert len(judge_calls) == len(JUDGES)
    for call in judge_calls:
        arguments = read_arguments(call.user_message.removeprefix(numbered_case()))
        assert dict(arguments)["jon snow"] == argument
