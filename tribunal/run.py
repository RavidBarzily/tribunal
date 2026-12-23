"""Runs one case from the charge sheet to the two output files."""

import json
import logging
import secrets
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from tribunal.agent_run import AgentRun, run_agent
from tribunal.budget import build_budget
from tribunal.charge_sheet import ChargeSheet, load_charge_sheet
from tribunal.model_client import ModelClient
from tribunal.protocol import build_protocol
from tribunal.report_parts import CaseRun, has_all_answers
from tribunal.screen import build_screen
from tribunal.setup import Agent, load_agents

logger = logging.getLogger(__name__)


@dataclass
class RunResult:
    status: str
    run_dir: Path
    screen: str


class SetupError(Exception):
    """A prompt file or a configuration entry is missing."""

    def __init__(self, missing: list[str]) -> None:
        super().__init__(f"The setup is missing: {', '.join(missing)}")
        self.missing = missing


def run_tribunal(
    case_path: Path,
    prompts_dir: Path,
    config_path: Path,
    runs_dir: Path,
    client: ModelClient,
) -> RunResult:
    """Check the setup, run the agents, and write both output files."""
    sheet = load_charge_sheet(case_path)
    agents, missing = load_agents(prompts_dir, config_path)
    if missing:
        raise SetupError(missing)

    run_dir = create_run_dir(runs_dir)
    case_run = run_agents(client, agents, sheet, run_dir.name)

    budget = build_budget(case_run.agent_runs)
    write_output(run_dir / "budget.json", json.dumps(budget, indent=2))
    write_output(run_dir / "protocol.md", build_protocol(case_run))
    return RunResult(case_run.status, run_dir, build_screen(case_run))


def create_run_dir(runs_dir: Path) -> Path:
    run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    run_dir = runs_dir / run_id
    try:
        run_dir.mkdir(parents=True)
    except OSError as error:
        logger.error("Creating the run folder failed: %s", error)
        raise
    return run_dir


def run_agents(
    client: ModelClient, agents: list[Agent], sheet: ChargeSheet, run_id: str
) -> CaseRun:
    """Run the advocates, then the judges if all four arguments are valid."""
    fact_ids = set(sheet.facts)
    advocates = [agent for agent in agents if not agent.is_judge]
    judges = [agent for agent in agents if agent.is_judge]

    advocate_runs = run_group(client, advocates, sheet.numbered_text, fact_ids)
    if has_all_answers(advocate_runs):
        judge_message = build_judge_message(sheet, advocate_runs)
        judge_runs = run_group(client, judges, judge_message, fact_ids)
    else:
        judge_runs = [AgentRun(judge) for judge in judges]
    return CaseRun(run_id, sheet, advocate_runs, judge_runs)


def run_group(
    client: ModelClient, agents: list[Agent], message: str, fact_ids: set[str]
) -> list[AgentRun]:
    """Run the agents at the same time, and return them in the given order."""
    with ThreadPoolExecutor(max_workers=len(agents)) as executor:
        futures = [
            executor.submit(run_agent, client, agent, message, fact_ids)
            for agent in agents
        ]
    return [future.result() for future in futures]


def build_judge_message(sheet: ChargeSheet, advocate_runs: list[AgentRun]) -> str:
    """Join the charge sheet and the named arguments, in court order."""
    parts = [sheet.numbered_text]
    for advocate_run in advocate_runs:
        argument = json.dumps(advocate_run.answer, indent=2, ensure_ascii=False)
        parts.append(f"{advocate_run.agent.title}:\n{argument}")
    return "\n\n".join(parts)


def write_output(path: Path, text: str) -> None:
    try:
        # A model can return a character that UTF-8 cannot hold. It is kept as code.
        path.write_text(text, encoding="utf-8", errors="backslashreplace")
    except OSError as error:
        logger.error("Writing %s failed: %s", path.name, error)
        raise
