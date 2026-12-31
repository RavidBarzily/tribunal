"""Section 2: what budget.json records for each call, and its totals."""

import json
from pathlib import Path
from typing import Any

import pytest

from answers import AGENTS, BROKEN_JSON, valid_answer
from run_helpers import (
    BACKUP_MODEL,
    MAIN_MODEL,
    agent_row,
    make_client,
    read_budget,
    read_protocol,
    run_case,
)
from tribunal.model_client import ModelReply, ModelUnavailable

VALUE_NAMES = ("input_tokens", "output_tokens", "cost")
TOTAL_NAMES = (*VALUE_NAMES, "duration_seconds")
CALL_FIELDS = {"agent", "requested_model", "model", *TOTAL_NAMES}


def make_reply(agent: str, **values: Any) -> ModelReply:
    """Return a valid reply. Token counts and cost can be replaced."""
    usage = {"input_tokens": 10, "output_tokens": 20, "cost": 0.0, **values}
    return ModelReply(text=json.dumps(valid_answer(agent)), model=MAIN_MODEL, **usage)


def calls_of(budget: dict[str, Any], agent: str) -> list[dict[str, Any]]:
    return [call for call in budget["calls"] if call["agent"] == agent]


def test_budget_lists_every_call(tmp_path: Path) -> None:
    client = make_client(
        {
            "jon_snow": [BROKEN_JSON],
            "grey_worm": [ModelUnavailable("error 503")],
        }
    )
    budget = read_budget(run_case(tmp_path, client))

    recorded = sorted(
        (call["agent"], call["requested_model"]) for call in budget["calls"]
    )
    assert recorded == sorted((call.agent, call.model) for call in client.calls)
    assert len(recorded) == 9
    for call in budget["calls"]:
        assert set(call) == CALL_FIELDS
        assert call["duration_seconds"] >= 0


def test_budget_totals(tmp_path: Path) -> None:
    reply = make_reply("jon_snow", input_tokens=7, output_tokens=9, cost=0.25)
    budget = read_budget(run_case(tmp_path, make_client({"jon_snow": [reply]})))

    totals = budget["totals"]
    assert set(totals) == set(TOTAL_NAMES)
    assert totals["input_tokens"] == {"value": 67, "is_partial": False}
    assert totals["output_tokens"] == {"value": 129, "is_partial": False}
    assert totals["cost"] == {"value": pytest.approx(0.25), "is_partial": False}

    durations = [call["duration_seconds"] for call in budget["calls"]]
    assert totals["duration_seconds"]["value"] == pytest.approx(
        sum(durations), abs=0.01
    )
    assert totals["duration_seconds"]["is_partial"] is False


def test_free_call_costs_zero(tmp_path: Path) -> None:
    budget = read_budget(run_case(tmp_path, make_client()))
    assert [call["cost"] for call in budget["calls"]] == [0] * 7
    assert budget["totals"]["cost"] == {"value": 0, "is_partial": False}


@pytest.mark.parametrize(
    ("value_name", "known_sum"),
    [("input_tokens", 60), ("output_tokens", 120), ("cost", 0)],
)
def test_missing_value_is_null(tmp_path: Path, value_name: str, known_sum: int) -> None:
    reply = make_reply("jon_snow", **{value_name: None})
    budget = read_budget(run_case(tmp_path, make_client({"jon_snow": [reply]})))

    [jon_call] = calls_of(budget, "jon_snow")
    assert jon_call[value_name] is None
    assert budget["totals"][value_name] == {"value": known_sum, "is_partial": True}
    other_names = [name for name in VALUE_NAMES if name != value_name]
    for name in other_names:
        assert budget["totals"][name]["is_partial"] is False


def test_total_without_values_is_null(tmp_path: Path) -> None:
    replies = {agent: [make_reply(agent, cost=None)] for agent in AGENTS}
    budget = read_budget(run_case(tmp_path, make_client(replies)))
    assert budget["totals"]["cost"] == {"value": None, "is_partial": True}


def test_no_reply_has_null_model(tmp_path: Path) -> None:
    client = make_client({"jon_snow": [ModelUnavailable("error 503")] * 3})
    result = run_case(tmp_path, client)
    budget = read_budget(result)

    jon_calls = calls_of(budget, "jon_snow")
    requested_models = [call["requested_model"] for call in jon_calls]
    assert requested_models == [MAIN_MODEL, BACKUP_MODEL, BACKUP_MODEL]
    for call in jon_calls:
        assert call["model"] is None
        assert [call[name] for name in VALUE_NAMES] == [None, None, None]
    assert budget["totals"]["cost"]["is_partial"] is True
    assert agent_row(read_protocol(result), "jon_snow")[1] == "no answer"
