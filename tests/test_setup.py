"""Behavior 1 and section 2: missing setup files, the start command, the run ID."""

import importlib.util
import re
import shutil
from datetime import datetime
from pathlib import Path

import pytest

from fake_client import prompt_path
from run_helpers import PROMPTS_DIR, make_client, run_case, shared_models
from tribunal.run import SetupError


@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_missing_prompt_is_named(tmp_path: Path, agent: str) -> None:
    prompts_dir = tmp_path / "prompts"
    file_name = prompt_path(PROMPTS_DIR, agent).name
    shutil.copytree(
        PROMPTS_DIR, prompts_dir, ignore=shutil.ignore_patterns(file_name)
    )
    client = make_client()

    with pytest.raises(SetupError) as error:
        run_case(tmp_path, client, prompts_dir=prompts_dir)

    assert error.value.missing == [f"prompt: {agent}"]
    assert client.calls == []


@pytest.mark.parametrize("field", [None, "main", "backup"])
def test_missing_config_is_named(tmp_path: Path, field: str | None) -> None:
    models = shared_models()
    if field is None:
        del models["judge_b"]
        expected = "config: judge_b"
    else:
        del models["judge_b"][field]
        expected = f"config: judge_b.{field}"
    client = make_client()

    with pytest.raises(SetupError) as error:
        run_case(tmp_path, client, models=models)

    assert error.value.missing == [expected]
    assert client.calls == []


def test_start_command_exists() -> None:
    # Only looked up: starting it would read .env and use the network.
    assert importlib.util.find_spec("tribunal.__main__") is not None


def test_run_id_form(tmp_path: Path) -> None:
    before = datetime.now().replace(microsecond=0)
    result = run_case(tmp_path, make_client())
    after = datetime.now()

    run_id = result.run_dir.name
    assert result.run_dir.parent == tmp_path / "runs"
    assert re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{6}", run_id)
    start_time = datetime.strptime(run_id[:15], "%Y%m%d-%H%M%S")
    assert before <= start_time <= after


def test_run_ids_differ(tmp_path: Path) -> None:
    run_dirs = {run_case(tmp_path, make_client()).run_dir for _ in range(5)}
    assert len(run_dirs) == 5
