"""Section 2 and R3: what protocol.md records for each run."""

import dataclasses
import json
import re
import shutil
from pathlib import Path

import pytest

from answers import (
    ADVOCATES,
    AGENTS,
    BROKEN_JSON,
    advocate_answer,
    answer_texts,
    judge_answer,
    missing_doubt,
    valid_answer,
)
from fake_client import Step, prompt_path
from run_helpers import (
    BACKUP_MODEL,
    MAIN_MODEL,
    PROMPTS_DIR,
    agent_row,
    case_background,
    case_facts,
    make_client,
    names_agent,
    read_budget,
    read_protocol,
    run_case,
)
from tribunal.model_client import ModelReply, ModelUnavailable

FAILED_ADVOCATE = {"jon_snow": [BROKEN_JSON] * 3}
FAILED_JUDGE = {"judge_b": [BROKEN_JSON] * 3}


def copy_prompts_with_versions(prompts_dir: Path) -> dict[str, str]:
    """Copy the prompts, give each its own version, and return the versions."""
    shutil.copytree(PROMPTS_DIR, prompts_dir)
    versions = {agent: str(11 + idx) for idx, agent in enumerate(AGENTS)}
    for agent, version in versions.items():
        path = prompt_path(prompts_dir, agent)
        text = path.read_text(encoding="utf-8")
        changed, num_changes = re.subn(
            r"^version: .*$", f"version: {version}", text, count=1, flags=re.MULTILINE
        )
        assert num_changes == 1
        path.write_text(changed, encoding="utf-8")
    return versions


def model_lines(screen: str, agent: str, model: str) -> list[str]:
    """Return the screen lines, in lower case, that name the agent and the model."""
    return [
        line.lower()
        for line in screen.splitlines()
        if model in line and names_agent(line, agent)
    ]


@pytest.mark.parametrize("scripts", [{}, FAILED_ADVOCATE, FAILED_JUDGE])
def test_both_files_exist(tmp_path: Path, scripts: dict[str, list[Step]]) -> None:
    result = run_case(tmp_path, make_client(scripts))
    assert (result.run_dir / "protocol.md").is_file()
    assert (result.run_dir / "budget.json").is_file()
    assert result.status in read_protocol(result)


def test_protocol_names_run_id(tmp_path: Path) -> None:
    result = run_case(tmp_path, make_client())
    assert result.run_dir.name in read_protocol(result)


def test_protocol_has_all_parts(tmp_path: Path) -> None:
    protocol = read_protocol(run_case(tmp_path, make_client()))
    assert "COMPLETE" in protocol
    assert "INCOMPLETE" not in protocol
    for agent in AGENTS:
        for text in answer_texts(valid_answer(agent)):
            assert text in protocol


def test_protocol_background_is_exact(tmp_path: Path) -> None:
    protocol = read_protocol(run_case(tmp_path, make_client()))
    assert case_background() in protocol
    for fact in case_facts():
        assert fact in protocol


def test_protocol_agent_rows(tmp_path: Path) -> None:
    versions = copy_prompts_with_versions(tmp_path / "prompts")
    client = make_client(
        {
            "jon_snow": [BROKEN_JSON],
            "judge_b": [ModelUnavailable("error 503")] * 3,
        }
    )
    result = run_case(tmp_path, client, prompts_dir=tmp_path / "prompts")
    protocol = read_protocol(result)

    for agent in AGENTS:
        assert agent_row(protocol, agent)[3] == versions[agent]
    assert agent_row(protocol, "grey_worm")[1:3] == [MAIN_MODEL, "main"]
    assert agent_row(protocol, "grey_worm")[4] == "1"
    assert agent_row(protocol, "jon_snow")[4] == "2"
    assert agent_row(protocol, "judge_b")[4] == "3"
    assert "503" in agent_row(protocol, "judge_b")[5]
    assert "503" not in agent_row(protocol, "judge_a")[5]


@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_invalid_answer_gives_failure_reason(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [missing_doubt(agent)] * 3})
    protocol = read_protocol(run_case(tmp_path, client))

    # The broken rule must be named, so a dash or "unknown" is not enough.
    assert "doubt" in agent_row(protocol, agent)[5].lower()
    assert "doubt" not in agent_row(protocol, "grey_worm")[5].lower()


def test_hidden_verdicts_are_marked(tmp_path: Path) -> None:
    protocol = read_protocol(run_case(tmp_path, make_client(FAILED_JUDGE)))
    assert "not shown" in protocol.lower()
    for agent in ("judge_a", "judge_c"):
        for text in answer_texts(judge_answer(agent)):
            assert text in protocol


def test_hidden_arguments_are_marked(tmp_path: Path) -> None:
    protocol = read_protocol(run_case(tmp_path, make_client(FAILED_ADVOCATE)))
    assert "not shown" in protocol.lower()
    valid_agents = [agent for agent in ADVOCATES if agent != "jon_snow"]
    for agent in valid_agents:
        for text in answer_texts(advocate_answer(agent)):
            assert text in protocol


@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_protocol_and_screen_name_backup(tmp_path: Path, agent: str) -> None:
    client = make_client({agent: [ModelUnavailable("error 503")]})
    result = run_case(tmp_path, client)
    protocol = read_protocol(result)

    assert agent_row(protocol, agent)[1:3] == [BACKUP_MODEL, "backup"]
    assert BACKUP_MODEL in result.screen
    assert "backup" in result.screen.lower()
    backup_lines = model_lines(result.screen, agent, BACKUP_MODEL)
    assert backup_lines != []
    assert all("backup" in line for line in backup_lines)

    main_agents = [other for other in AGENTS if other != agent]
    for other in main_agents:
        assert agent_row(protocol, other)[1:3] == [MAIN_MODEL, "main"]
        main_lines = model_lines(result.screen, other, MAIN_MODEL)
        assert main_lines != []
        assert all("backup" not in line for line in main_lines)


def test_reported_model_is_recorded(tmp_path: Path) -> None:
    reply = ModelReply(
        text=json.dumps(advocate_answer("jon_snow")),
        model="gamma-model",
        input_tokens=10,
        output_tokens=20,
        cost=0.0,
    )
    # The backup also reports another name, so both paths are checked.
    backup_reply = dataclasses.replace(
        reply, text=json.dumps(advocate_answer("grey_worm")), model="delta-model"
    )
    client = make_client(
        {
            "jon_snow": [reply],
            "grey_worm": [ModelUnavailable("error 503"), backup_reply],
        }
    )
    result = run_case(tmp_path, client)
    protocol = read_protocol(result)

    assert agent_row(protocol, "jon_snow")[1:3] == ["gamma-model", "main"]
    assert agent_row(protocol, "grey_worm")[1:3] == ["delta-model", "backup"]
    assert "gamma-model" in result.screen
    assert "delta-model" in result.screen
    calls = read_budget(result)["calls"]
    [jon_call] = [call for call in calls if call["agent"] == "jon_snow"]
    assert jon_call["model"] == "gamma-model"
    assert jon_call["requested_model"] == MAIN_MODEL
