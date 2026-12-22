"""Runs a case in a temporary folder and reads what it produced."""

import json
import re
from pathlib import Path
from typing import Any

from answers import AGENTS
from fake_client import FakeClient, Step
from tribunal.run import RunResult, run_tribunal

PROJECT_DIR = Path(__file__).resolve().parent.parent
CASE_PATH = PROJECT_DIR / "case" / "charge_sheet.md"
PROMPTS_DIR = PROJECT_DIR / "prompts"

MAIN_MODEL = "alpha-model"
BACKUP_MODEL = "beta-model"
ROW_LENGTH = 6

ModelNames = dict[str, dict[str, str]]


def shared_models() -> ModelNames:
    return {agent: {"main": MAIN_MODEL, "backup": BACKUP_MODEL} for agent in AGENTS}


def make_client(scripts: dict[str, list[Step]] | None = None) -> FakeClient:
    return FakeClient(PROMPTS_DIR, scripts or {})


def run_case(
    tmp_path: Path,
    client: FakeClient,
    case_path: Path = CASE_PATH,
    prompts_dir: Path = PROMPTS_DIR,
    models: ModelNames | None = None,
) -> RunResult:
    config_path = tmp_path / "config.json"
    config = {"agents": shared_models() if models is None else models}
    config_path.write_text(json.dumps(config), encoding="utf-8")
    return run_tribunal(case_path, prompts_dir, config_path, tmp_path / "runs", client)


def read_protocol(result: RunResult) -> str:
    return (result.run_dir / "protocol.md").read_text(encoding="utf-8")


def read_budget(result: RunResult) -> dict[str, Any]:
    return json.loads((result.run_dir / "budget.json").read_text(encoding="utf-8"))


def agent_row(protocol: str, agent: str) -> list[str]:
    """Return the cells: agent, model, main or backup, version, attempts, failure."""
    for line in protocol.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == agent and len(cells) == ROW_LENGTH:
            return cells
    raise AssertionError(f"The protocol has no table row for {agent}")


def flat(text: str) -> str:
    """Join wrapped lines, so a test does not depend on the line width."""
    return " ".join(text.split())


def names_agent(text: str, agent: str) -> bool:
    return agent.replace("_", " ") in flat(text).lower().replace("_", " ")


def case_background() -> str:
    text = CASE_PATH.read_text(encoding="utf-8")
    match = re.search(r"^- \*\*What happened:\*\* (.+)$", text, re.MULTILINE)
    assert match is not None
    return match.group(1)


def case_facts() -> list[str]:
    text = CASE_PATH.read_text(encoding="utf-8")
    section = text.split("## Agreed factual record\n")[1].split("\n## ")[0]
    lines = section.strip().splitlines()
    return [line.removeprefix("- ") for line in lines]
