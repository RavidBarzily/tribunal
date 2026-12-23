"""Behaviors 2, 3 and 6 to 9, with R1 and R4: the order and result of a run.

The result includes whose name and which facts stand beside each answer.
"""

import json
import re
import threading
import time
from pathlib import Path

import pytest

from answers import (
    ADVOCATES,
    AGENTS,
    BROKEN_JSON,
    JUDGES,
    items_field,
    mark,
    valid_answer,
    with_value,
)
from fake_client import Call
from run_helpers import (
    VERDICT,
    agents_in_order,
    assert_facts_shown,
    make_client,
    read_budget,
    read_protocol,
    run_case,
    run_with_verdicts,
)

OLD_TEXT = "zzoldrun"
NAMES = {agent: agent.replace("_", " ") for agent in AGENTS}
MARKS = {agent: mark(agent) for agent in AGENTS}
FAILED_AGENTS = [None, "jon_snow", "judge_b"]


def assert_names_match(
    output: str, verdicts: dict[str, str], failed_agent: str | None
) -> None:
    """Compare each answer and verdict with the last names at or above it."""
    named: list[str] = []
    for line in output.splitlines():
        named = agents_in_order(line, NAMES) or named
        # A failed agent can be named, but it has no answer to compare.
        owners = [agent for agent in named if agent != failed_agent]
        assert agents_in_order(line, MARKS) in ([], owners)
        expected_verdicts = [verdicts.get(owner) for owner in owners]
        assert re.findall(VERDICT, line) in ([], expected_verdicts)


def agents_together(tmp_path: Path, agents: tuple[str, ...]) -> list[str]:
    """Return the agents whose calls were all open at the same moment."""
    gate = threading.Barrier(len(agents))
    passed: list[str] = []

    def wait_at_gate(call: Call) -> None:
        if call.agent not in agents:
            return
        try:
            gate.wait(timeout=2)
        except threading.BrokenBarrierError:
            return
        passed.append(call.agent)

    client = make_client()
    client.before_reply = wait_at_gate
    run_case(tmp_path, client)
    return sorted(passed)


def test_advocates_run_together(tmp_path: Path) -> None:
    assert agents_together(tmp_path, ADVOCATES) == sorted(ADVOCATES)


def test_judges_run_together(tmp_path: Path) -> None:
    assert agents_together(tmp_path, JUDGES) == sorted(JUDGES)


def test_judges_wait_for_advocates(tmp_path: Path) -> None:
    def slow_down_one(call: Call) -> None:
        if call.agent == "jon_snow":
            time.sleep(0.1)

    client = make_client({"jon_snow": [BROKEN_JSON]})
    client.before_reply = slow_down_one
    run_case(tmp_path, client)

    advocate_ends = [
        idx
        for idx, (kind, agent) in enumerate(client.events)
        if kind == "end" and agent in ADVOCATES
    ]
    judge_starts = [
        idx
        for idx, (kind, agent) in enumerate(client.events)
        if kind == "start" and agent in JUDGES
    ]
    assert len(advocate_ends) == 5
    assert max(advocate_ends) < min(judge_starts)


def test_complete_run(tmp_path: Path) -> None:
    client = make_client()
    result = run_case(tmp_path, client)
    protocol = read_protocol(result)

    assert result.status == "COMPLETE"
    assert sorted(call.agent for call in client.calls) == sorted(AGENTS)
    for agent in AGENTS:
        assert mark(agent) in protocol
        assert mark(agent) in result.screen
    assert "not shown" not in protocol.lower()


@pytest.mark.parametrize("failed_agent", FAILED_AGENTS)
@pytest.mark.parametrize("lone_judge", JUDGES)
def test_answers_carry_right_name(
    tmp_path: Path, lone_judge: str, failed_agent: str | None
) -> None:
    verdicts = {judge: "NOT JUSTIFIED" for judge in JUDGES}
    verdicts[lone_judge] = "JUSTIFIED"
    result = run_with_verdicts(tmp_path, list(verdicts.values()), failed_agent)
    for output in (result.screen, read_protocol(result)):
        assert_names_match(output, verdicts, failed_agent)


@pytest.mark.parametrize("failed_agent", FAILED_AGENTS)
def test_cited_facts_are_shown(tmp_path: Path, failed_agent: str | None) -> None:
    facts = ["F5", "F8"]
    scripts: dict[str, list[str]] = {}
    for agent in AGENTS:
        path = (items_field(agent), 0, "facts")
        scripts[agent] = [json.dumps(with_value(valid_answer(agent), path, facts))]
    if failed_agent is not None:
        scripts[failed_agent] = [BROKEN_JSON] * 3

    result = run_case(tmp_path, make_client(scripts))
    for output in (result.screen, read_protocol(result)):
        assert_facts_shown(output, facts)


@pytest.mark.parametrize("agent", ADVOCATES)
def test_failed_advocate_stops_judges(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [BROKEN_JSON] * 3})
    result = run_case(tmp_path, client)

    assert result.status == "INCOMPLETE"
    called_agents = {call.agent for call in client.calls}
    assert called_agents == set(ADVOCATES)


@pytest.mark.parametrize("agent", JUDGES)
def test_failed_judge_is_incomplete(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [BROKEN_JSON] * 3})
    result = run_case(tmp_path, client)

    assert result.status == "INCOMPLETE"
    called_agents = {call.agent for call in client.calls}
    assert called_agents == set(AGENTS)


def test_call_limit(tmp_path: Path) -> None:
    client = make_client({agent: [BROKEN_JSON] * 2 for agent in AGENTS})
    result = run_case(tmp_path, client)

    assert result.status == "COMPLETE"
    assert len(client.calls) == 21


def test_new_run_starts_from_zero(tmp_path: Path) -> None:
    old_answers = {
        agent: [json.dumps(with_value(valid_answer(agent), ("doubt",), OLD_TEXT))]
        for agent in AGENTS
    }
    old_answers["judge_b"] = [BROKEN_JSON] * 3
    old_result = run_case(tmp_path, make_client(old_answers))
    old_protocol = read_protocol(old_result)
    old_budget = read_budget(old_result)
    assert OLD_TEXT in old_protocol

    client = make_client()
    result = run_case(tmp_path, client)

    assert result.status == "COMPLETE"
    assert len(client.calls) == 7
    assert all(OLD_TEXT not in call.user_message for call in client.calls)
    assert OLD_TEXT not in read_protocol(result) + result.screen
    assert read_protocol(old_result) == old_protocol
    assert read_budget(old_result) == old_budget
