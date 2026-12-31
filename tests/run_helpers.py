"""Runs a case in a temporary folder and reads what it produced."""

import json
import re
from pathlib import Path
from typing import Any

from answers import ADVOCATES, AGENTS, BROKEN_JSON, JUDGES, judge_answer, mark
from fake_client import FakeClient, Step
from tribunal.run import RunResult, run_tribunal

PROJECT_DIR = Path(__file__).resolve().parent.parent
CASE_PATH = PROJECT_DIR / "case" / "charge_sheet.md"
PROMPTS_DIR = PROJECT_DIR / "prompts"

MAIN_MODEL = "alpha-model"
BACKUP_MODEL = "beta-model"
ROW_LENGTH = 6
VERDICT = r"(?:NOT )?JUSTIFIED"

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
    progress: Any = None,
) -> RunResult:
    config_path = tmp_path / "config.json"
    config = {"agents": shared_models() if models is None else models}
    config_path.write_text(json.dumps(config), encoding="utf-8")
    # Only the page passes a progress argument. The command line runs without one.
    extra = () if progress is None else (progress,)
    return run_tribunal(
        case_path, prompts_dir, config_path, tmp_path / "runs", client, *extra
    )


def run_with_verdicts(
    tmp_path: Path, verdicts: list[str], failed_agent: str | None = None
) -> RunResult:
    scripts = {
        agent: [json.dumps(judge_answer(agent, verdict))]
        for agent, verdict in zip(JUDGES, verdicts, strict=True)
    }
    if failed_agent is not None:
        scripts[failed_agent] = [BROKEN_JSON] * 3
    return run_case(tmp_path, make_client(scripts))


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


def agents_in_order(line: str, words: dict[str, str]) -> list[str]:
    """Return the agents whose word is in the line, in order of appearance."""
    plain_line = line.lower().replace("_", " ")
    places: dict[str, int] = {}
    for agent, word in words.items():
        match = re.search(rf"\b{word}\b", plain_line)
        if match is not None:
            places[agent] = match.start()
    return sorted(places, key=places.__getitem__)


def facts_beside(output: str, text: str) -> list[str]:
    """Return the fact IDs from the line with this text to the next answer text."""
    lines = output.splitlines()
    start = next(idx for idx, line in enumerate(lines) if text in line)
    block = [lines[start]]
    for line in lines[start + 1 :]:
        if "zz" in line:
            break
        block.append(line)
    return re.findall(r"\bF\d+\b", "\n".join(block))


def assert_facts_shown(output: str, first_facts: list[str]) -> None:
    """Check the cited facts of every answer that the output holds."""
    # Which answers must be there is checked in test_screen and test_protocol.
    shown_agents = [agent for agent in AGENTS if mark(agent) in output]
    for agent in shown_agents:
        assert facts_beside(output, f"{mark(agent)} first ") == first_facts
        assert facts_beside(output, f"{mark(agent)} second ") == ["F2"]
        if agent in ADVOCATES:
            assert facts_beside(output, f"{mark(agent)} third ") == ["F3"]


def favors_one_verdict(text: str) -> bool:
    """Tell whether the text names one allowed verdict more often than the other."""
    named = re.findall(VERDICT, flat(text).upper())
    return named.count("JUSTIFIED") != named.count("NOT JUSTIFIED")


def read_arguments(text: str) -> list[tuple[str, dict[str, Any]]]:
    """Read a text that holds only names, each followed by an answer as JSON."""
    arguments: list[tuple[str, dict[str, Any]]] = []
    while text.strip():
        name = text.partition("{")[0]
        answer, end = json.JSONDecoder().raw_decode(text, len(name))
        plain_name = name.strip(" \n:#*").lower().replace("_", " ")
        arguments.append((plain_name, answer))
        text = text[end:]
    return arguments


def case_text(label: str) -> str:
    """Return the text after a label of the charge sheet."""
    text = CASE_PATH.read_text(encoding="utf-8")
    match = re.search(rf"^- \*\*{label}:\*\* (.+)$", text, re.MULTILINE)
    assert match is not None
    return match.group(1)


def case_background() -> str:
    return case_text("What happened")


def case_question() -> str:
    return case_text("Question")


def case_facts() -> list[str]:
    text = CASE_PATH.read_text(encoding="utf-8")
    section = text.split("## Agreed factual record\n")[1].split("\n## ")[0]
    lines = section.strip().splitlines()
    return [line.removeprefix("- ") for line in lines]


def numbered_case() -> str:
    """Return the charge sheet text with a number before each fact."""
    text = CASE_PATH.read_text(encoding="utf-8")
    for number, fact in enumerate(case_facts(), start=1):
        text = text.replace(f"- {fact}\n", f"- F{number}: {fact}\n")
    return text.strip()
