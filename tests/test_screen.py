"""Section 3 and R2: what the user sees, in which order, and what stays hidden."""

import json
import logging
import re
from pathlib import Path

import pytest

from answers import (
    ADVOCATES,
    AGENTS,
    BROKEN_JSON,
    JUDGES,
    advocate_answer,
    answer_texts,
    judge_answer,
    mark,
    missing_doubt,
)
from run_helpers import (
    VERDICT,
    case_background,
    case_facts,
    favors_one_verdict,
    flat,
    make_client,
    names_agent,
    read_budget,
    read_protocol,
    run_case,
    run_with_verdicts,
)

SPLIT_VERDICTS = ["JUSTIFIED", "NOT JUSTIFIED", "NOT JUSTIFIED"]
SAME_VERDICTS = ["NOT JUSTIFIED"] * 3
WRONG_VERDICT = json.dumps(judge_answer("judge_b", "JUSTIFIED."))
COMBINED_WORDS = re.compile(
    r"majority|minority|unanimous|winner|\bwins?\b|\bvotes?\b|tally"
    r"|(?:combined|final|overall|joint) (?:verdict|ruling|result|decision)"
    r"|\bof (?:the )?(?:3|three) judges|\b[0-3] ?[-–] ?[0-3]\b",
    re.IGNORECASE,
)


def positions(screen: str, texts: list[str]) -> list[int]:
    missing = [text for text in texts if text not in screen]
    assert missing == []
    return [screen.index(text) for text in texts]


def assert_background_shown(screen: str) -> None:
    positions(screen, [case_background(), *case_facts()])


def assert_only_failure_named(screen: str, failed_agent: str) -> None:
    """Check that the lines with "failed" name this agent and no other."""
    named_agents: set[str] = set()
    for line in screen.splitlines():
        if "failed" in line.lower():
            named_agents.update(agent for agent in AGENTS if names_agent(line, agent))
    assert named_agents == {failed_agent}


def test_screen_order(tmp_path: Path) -> None:
    screen = flat(run_case(tmp_path, make_client()).screen)
    reasons: list[str] = []
    for agent in JUDGES:
        reasons.extend(item["reason"] for item in judge_answer(agent)["reasons"])
    arguments: list[str] = []
    for agent in ADVOCATES:
        arguments.extend(answer_texts(advocate_answer(agent)))
    # Fact IDs are left out, because they also appear in the background.
    arguments = [text for text in arguments if text.startswith("zz")]

    background_places = positions(screen, [case_background(), *case_facts()])
    verdict_places = [match.start() for match in re.finditer(VERDICT, screen)]
    reason_places = positions(screen, reasons)
    argument_places = positions(screen, arguments)

    assert len(verdict_places) >= 3
    assert max(background_places) < verdict_places[0]
    assert verdict_places[2] < min(reason_places)
    assert max(reason_places) < min(argument_places)


@pytest.mark.parametrize("failed_agent", [None, "jon_snow", "judge_b"])
def test_facts_carry_numbers(tmp_path: Path, failed_agent: str | None) -> None:
    scripts = {} if failed_agent is None else {failed_agent: [BROKEN_JSON] * 3}
    result = run_case(tmp_path, make_client(scripts))

    for output in (result.screen, read_protocol(result)):
        for number, fact in enumerate(case_facts(), start=1):
            expected = [f"F{number}"]
            fact_lines = [line for line in output.splitlines() if fact in line]
            assert fact_lines != []
            assert all(re.findall(r"\bF\d+\b", line) == expected for line in fact_lines)


def test_verdicts_side_by_side(tmp_path: Path) -> None:
    result = run_with_verdicts(tmp_path, SPLIT_VERDICTS)
    for output in (result.screen, read_protocol(result)):
        verdict_lines = [re.findall(VERDICT, line) for line in output.splitlines()]
        assert SPLIT_VERDICTS in verdict_lines


@pytest.mark.parametrize("failed_judge", JUDGES)
def test_screen_after_judge_fails(tmp_path: Path, failed_judge: str) -> None:
    client = make_client({failed_judge: [BROKEN_JSON] * 3})
    result = run_case(tmp_path, client)
    screen = flat(result.screen)

    assert "INCOMPLETE" in screen
    assert names_agent(screen, failed_judge)
    assert_only_failure_named(result.screen, failed_judge)
    assert_background_shown(screen)
    for agent in ADVOCATES:
        positions(screen, answer_texts(advocate_answer(agent)))
    assert re.search(VERDICT, screen) is None
    for agent in JUDGES:
        assert mark(agent) not in screen


@pytest.mark.parametrize("answer", [WRONG_VERDICT, missing_doubt("judge_b")])
def test_no_verdict_leaks(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
    answer: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    result = run_case(tmp_path, make_client({"judge_b": [answer] * 3}))
    printed = capfd.readouterr()

    assert result.status == "INCOMPLETE"
    for text in (result.screen, printed.out + printed.err, caplog.text):
        assert not favors_one_verdict(text)
        assert [agent for agent in JUDGES if mark(agent) in text] == []


@pytest.mark.parametrize("failed_advocate", ADVOCATES)
def test_screen_after_advocate_fails(tmp_path: Path, failed_advocate: str) -> None:
    client = make_client({failed_advocate: [BROKEN_JSON] * 3})
    result = run_case(tmp_path, client)
    screen = flat(result.screen)

    assert "INCOMPLETE" in screen
    assert_background_shown(screen)
    # The background names some advocates, so it is removed before the check.
    rest = screen
    for text in (case_background(), *case_facts()):
        rest = rest.replace(text, "")
    assert names_agent(rest, failed_advocate)
    assert_only_failure_named(result.screen, failed_advocate)
    for agent in AGENTS:
        assert mark(agent) not in screen


@pytest.mark.parametrize("verdicts", [SPLIT_VERDICTS, SAME_VERDICTS])
def test_no_combined_verdict(tmp_path: Path, verdicts: list[str]) -> None:
    result = run_with_verdicts(tmp_path, verdicts)
    budget = read_budget(result)

    for output in (result.screen, read_protocol(result), json.dumps(budget)):
        assert COMBINED_WORDS.findall(output) == []
    assert set(budget) == {"calls", "totals"}


def test_no_extra_verdict(tmp_path: Path) -> None:
    result = run_with_verdicts(tmp_path, SPLIT_VERDICTS)
    for output in (result.screen, read_protocol(result)):
        shown = re.findall(VERDICT, output)
        # A fourth, combined verdict would break the 1 to 2 ratio.
        assert shown.count("NOT JUSTIFIED") == 2 * shown.count("JUSTIFIED")
        assert shown != []
