"""Behavior 5: two retries, and a note that names only the broken format rule."""

import json
from pathlib import Path

import pytest

from answers import (
    AGENTS,
    BROKEN_JSON,
    advocate_answer,
    bad_answers,
    judge_answer,
    mark,
    missing_doubt,
    with_value,
)
from fake_client import FakeClient, Step
from run_helpers import favors_one_verdict, make_client, names_agent, run_case
from tribunal.model_client import ModelUnavailable

BAD_ADVOCATE = [("jon_snow", answer) for answer in bad_answers("jon_snow")]
BAD_JUDGE = [("judge_a", answer) for answer in bad_answers("judge_a")]


def retry_note(client: FakeClient, agent: str) -> str:
    """Return the one text that every retry adds to the first message."""
    first_call, *retries = client.calls_of(agent)
    notes: set[str] = set()
    for call in retries:
        assert call.system_prompt == first_call.system_prompt
        assert call.user_message.startswith(first_call.user_message)
        notes.add(call.user_message.removeprefix(first_call.user_message))

    # The same mistake must give the same note, so any other text shows up here.
    assert len(notes) == 1
    return notes.pop()


@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_success_on_third_attempt(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [BROKEN_JSON] * 2})
    result = run_case(tmp_path, client)
    assert result.status == "COMPLETE"
    assert len(client.calls_of(agent)) == 3


@pytest.mark.parametrize("step", [BROKEN_JSON, ModelUnavailable("error 503")])
@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_fails_after_three_attempts(tmp_path: Path, agent: str, step: Step) -> None:
    client = make_client({agent: [step] * 3})
    result = run_case(tmp_path, client)
    assert result.status == "INCOMPLETE"
    assert len(client.calls_of(agent)) == 3


def test_note_names_broken_rule(tmp_path: Path) -> None:
    long_closing = with_value(
        advocate_answer("grey_worm"), ("closing",), " ".join(["word"] * 121)
    )
    invented_fact = with_value(
        advocate_answer("tyrion_lannister"), ("argument", 0, "facts"), ["F99"]
    )
    client = make_client(
        {
            "jon_snow": [missing_doubt("jon_snow")],
            "grey_worm": [json.dumps(long_closing)],
            "tyrion_lannister": [json.dumps(invented_fact)],
            "judge_a": [json.dumps(judge_answer("judge_a", "GUILTY"))],
        }
    )
    run_case(tmp_path, client)

    rule_words = {
        "jon_snow": "doubt",
        "grey_worm": "closing",
        "tyrion_lannister": "fact",
        "judge_a": "verdict",
    }
    notes = {agent: retry_note(client, agent).lower() for agent in rule_words}
    for agent, word in rule_words.items():
        assert word in notes[agent]
    assert len(set(notes.values())) == len(notes)


@pytest.mark.parametrize("agent", ["jon_snow", "judge_a"])
def test_note_has_no_content(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [missing_doubt(agent)] * 2})
    run_case(tmp_path, client)
    assert len(client.calls_of(agent)) == 3

    note = retry_note(client, agent)
    assert note.strip() != ""
    assert not favors_one_verdict(note)
    assert mark(agent) not in note
    other_agents = [other for other in AGENTS if other != agent]
    for other in other_agents:
        assert mark(other) not in note
        assert not names_agent(note, other)


@pytest.mark.parametrize(("agent", "answer"), BAD_ADVOCATE + BAD_JUDGE)
def test_note_favors_no_verdict(tmp_path: Path, agent: str, answer: str) -> None:
    client = make_client({agent: [answer] * 2})
    run_case(tmp_path, client)
    assert len(client.calls_of(agent)) == 3

    note = retry_note(client, agent)
    assert note.strip() != ""
    assert not favors_one_verdict(note)


def test_no_note_after_unavailable(tmp_path: Path) -> None:
    client = make_client({"jon_snow": [ModelUnavailable("error 503")]})
    run_case(tmp_path, client)
    assert len(client.calls_of("jon_snow")) == 2
    assert retry_note(client, "jon_snow") == ""
