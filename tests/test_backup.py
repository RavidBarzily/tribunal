"""Section 5: when the backup model answers, and the 300 second limit."""

import time
from pathlib import Path

import pytest

from answers import AGENTS, BROKEN_JSON, PROSE
from fake_client import Call
from run_helpers import BACKUP_MODEL, MAIN_MODEL, make_client, run_case
from tribunal import model_client
from tribunal.model_client import ModelUnavailable

PROVIDER_ERROR = ModelUnavailable("error 503")


@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_backup_after_provider_error(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [PROVIDER_ERROR]})
    result = run_case(tmp_path, client)
    assert result.status == "COMPLETE"
    assert client.models_of(agent) == [MAIN_MODEL, BACKUP_MODEL]


def test_agent_stays_on_backup(tmp_path: Path) -> None:
    client = make_client(
        {
            "jon_snow": [PROVIDER_ERROR, BROKEN_JSON],
            "grey_worm": [PROVIDER_ERROR, PROVIDER_ERROR],
        }
    )
    run_case(tmp_path, client)
    expected_models = [MAIN_MODEL, BACKUP_MODEL, BACKUP_MODEL]
    assert client.models_of("jon_snow") == expected_models
    assert client.models_of("grey_worm") == expected_models


def test_backup_only_for_one_agent(tmp_path: Path) -> None:
    client = make_client({"jon_snow": [PROVIDER_ERROR]})
    run_case(tmp_path, client)
    other_agents = [agent for agent in AGENTS if agent != "jon_snow"]
    for agent in other_agents:
        assert client.models_of(agent) == [MAIN_MODEL]


@pytest.mark.parametrize("bad_answer", [BROKEN_JSON, PROSE, "", "   "])
def test_no_backup_after_invalid_answer(tmp_path: Path, bad_answer: str) -> None:
    client = make_client({"jon_snow": [bad_answer] * 2})
    run_case(tmp_path, client)
    assert client.models_of("jon_snow") == [MAIN_MODEL] * 3


def test_unavailable_uses_an_attempt(tmp_path: Path) -> None:
    client = make_client({"jon_snow": [PROVIDER_ERROR, BROKEN_JSON, BROKEN_JSON]})
    result = run_case(tmp_path, client)
    assert result.status == "INCOMPLETE"
    assert len(client.calls_of("jon_snow")) == 3


def test_slow_call_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def hang_on_main_model(call: Call) -> None:
        if call.agent == "jon_snow" and call.model == MAIN_MODEL:
            time.sleep(3)

    monkeypatch.setattr(model_client, "CALL_TIMEOUT_SECONDS", 0.5)
    client = make_client()
    client.before_reply = hang_on_main_model
    start_time = time.monotonic()
    result = run_case(tmp_path, client)
    duration = time.monotonic() - start_time

    assert result.status == "COMPLETE"
    assert client.models_of("jon_snow") == [MAIN_MODEL, BACKUP_MODEL]
    # The hanging call lasts 3 seconds, so a run that waits for it is too slow.
    assert duration < 2


def test_time_limit_is_three_hundred() -> None:
    assert model_client.CALL_TIMEOUT_SECONDS == 300


def test_model_comes_from_config(tmp_path: Path) -> None:
    models = {
        agent: {"main": f"main-of-{agent}", "backup": f"backup-of-{agent}"}
        for agent in AGENTS
    }
    client = make_client({agent: [PROVIDER_ERROR] for agent in AGENTS})
    run_case(tmp_path, client, models=models)
    for agent in AGENTS:
        assert client.models_of(agent) == [f"main-of-{agent}", f"backup-of-{agent}"]
