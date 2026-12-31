"""Runs one case from the charge sheet to the two output files."""

import json
import logging
import secrets
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from tribunal.agent_run import AgentRun, run_agent
from tribunal.budget import build_budget
from tribunal.charge_sheet import ChargeSheet, load_charge_sheet
from tribunal.model_client import ModelClient
from tribunal.progress import TrialProgress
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
    case_run: CaseRun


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
    progress: TrialProgress | None = None,
) -> RunResult:
    """Check the setup, run the agents, and write both output files."""
    sheet = load_charge_sheet(case_path)
    agents, missing = load_agents(prompts_dir, config_path)
    if missing:
        raise SetupError(missing)

    run_dir = create_run_dir(runs_dir)
    group_runner = GroupRunner(client, set(sheet.facts), progress or TrialProgress())
    case_run = run_agents(group_runner, agents, sheet, run_dir.name)

    budget = build_budget(case_run.agent_runs)
    write_output(run_dir / "budget.json", json.dumps(budget, indent=2))
    write_output(run_dir / "protocol.md", build_protocol(case_run))
    return RunResult(case_run.status, run_dir, build_screen(case_run), case_run)


def create_run_dir(runs_dir: Path) -> Path:
    run_id = f"{datetime.now(UTC):%Y%m%d-%H%M%S}Z-{secrets.token_hex(3)}"
    run_dir = runs_dir / run_id
    try:
        run_dir.mkdir(parents=True)
    except OSError as error:
        logger.error("Creating the run folder failed: %s", error)
        raise
    return run_dir


@dataclass
class GroupRunner:
    """Runs groups of agents with the same client, facts and progress."""

    client: ModelClient
    fact_ids: set[str]
    progress: TrialProgress

    def run_group(self, agents: list[Agent], message: str) -> list[AgentRun]:
        """Run the agents at the same time, and return them in the given order."""
        with ThreadPoolExecutor(max_workers=len(agents)) as executor:
            futures = [
                executor.submit(self._run_one, agent, message) for agent in agents
            ]
        return [future.result() for future in futures]

    def _run_one(self, agent: Agent, message: str) -> AgentRun:
        self.progress.start(agent)
        agent_run = run_agent(self.client, agent, message, self.fact_ids)
        self.progress.finish(agent_run)
        return agent_run


def run_agents(
    group_runner: GroupRunner, agents: list[Agent], sheet: ChargeSheet, run_id: str
) -> CaseRun:
    """Run the advocates, then the judges if all four arguments are valid."""
    advocates = [agent for agent in agents if not agent.is_judge]
    judges = [agent for agent in agents if agent.is_judge]

    advocate_runs = group_runner.run_group(advocates, sheet.numbered_text)
    if has_all_answers(advocate_runs):
        judge_message = build_judge_message(sheet, advocate_runs)
        judge_runs = group_runner.run_group(judges, judge_message)
    else:
        judge_runs = [AgentRun(judge) for judge in judges]
    return CaseRun(run_id, sheet, advocate_runs, judge_runs)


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
