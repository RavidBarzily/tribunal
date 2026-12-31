"""Behavior 1 and section 2: missing setup files, the start command, the run ID."""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fake_client import prompt_path
from run_helpers import PROJECT_DIR, PROMPTS_DIR, make_client, run_case, shared_models
from tribunal.run import SetupError

# Prints the local hour, which proves the time zone, and the run ID.
CHILD_CODE = """
import sys
from datetime import datetime
from pathlib import Path
from run_helpers import make_client, run_case

result = run_case(Path(sys.argv[1]), make_client())
print(datetime.now().hour, result.run_dir.name)
"""


@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_missing_prompt_is_named(tmp_path: Path, agent: str) -> None:
    prompts_dir = tmp_path / "prompts"
    file_name = prompt_path(PROMPTS_DIR, agent).name
    shutil.copytree(PROMPTS_DIR, prompts_dir, ignore=shutil.ignore_patterns(file_name))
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


def assert_utc_start(run_id: str, before: datetime) -> None:
    """Check the form of the run ID, and that it holds a time since then, in UTC."""
    assert re.fullmatch(r"\d{8}-\d{6}Z-[0-9a-f]{6}", run_id)
    start_time = datetime.strptime(run_id[:15] + "+0000", "%Y%m%d-%H%M%S%z")
    assert before.replace(microsecond=0) <= start_time <= datetime.now(UTC)


def test_run_id_form(tmp_path: Path) -> None:
    before = datetime.now(UTC)
    result = run_case(tmp_path, make_client())

    assert result.run_dir.parent == tmp_path / "runs"
    assert_utc_start(result.run_dir.name, before)


def test_run_id_is_utc_in_other_zone(tmp_path: Path) -> None:
    before = datetime.now(UTC)
    folders = os.pathsep.join([str(PROJECT_DIR), str(PROJECT_DIR / "tests")])
    # Only a new process reads the time zone again on Windows.
    child = subprocess.run(
        [sys.executable, "-c", CHILD_CODE, str(tmp_path)],
        env={**os.environ, "TZ": "TST-9", "PYTHONPATH": folders},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert child.returncode == 0, child.stderr

    local_hour, run_id = child.stdout.split()
    assert int(local_hour) in {(before.hour + 9) % 24, (before.hour + 10) % 24}
    assert_utc_start(run_id, before)


def test_run_ids_differ(tmp_path: Path) -> None:
    run_dirs = {run_case(tmp_path, make_client()).run_dir for _ in range(5)}
    assert len(run_dirs) == 5
