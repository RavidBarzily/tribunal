"""Reads the labels of the page from the charge sheet and the prompt files."""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from tribunal.charge_sheet import LABELS, find_label, read_case
from tribunal.setup import (
    NUM_ADVOCATES,
    NUM_JUDGES,
    Agent,
    find_prompts,
    read_agent,
)

NUM_TOP_LINES = 3

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PageLabels:
    question: str
    agents: dict[str, Agent]

    def known_agent(self, agent: Agent) -> Agent:
        """Return the agent with its side and prompt, if its prompt file exists."""
        return self.agents.get(agent.name, agent)

    def label_lines(self, agent: Agent) -> list[str]:
        """Return the side of an advocate, or the principle and basis of a judge."""
        agent = self.known_agent(agent)
        if not agent.is_judge:
            return [agent.side.title()] if agent.side else []

        top_lines = agent.prompt.splitlines()[:NUM_TOP_LINES]
        principle = top_lines[0].partition(" — ")[2] if top_lines else ""
        basis = re.search(r"based on [^.\n]+", "\n".join(top_lines))
        lines = [principle, basis.group() if basis else ""]
        return [line for line in lines if line != ""]


def load_labels(case_path: Path, prompts_dir: Path) -> PageLabels:
    """Return every label that can be read. The page also opens without the rest."""
    agents = load_prompts(prompts_dir)
    if len(agents) < NUM_ADVOCATES + NUM_JUDGES:
        logger.warning("The page has labels for only %d agents", len(agents))
    return PageLabels(load_question(case_path), agents)


def load_question(case_path: Path) -> str:
    """Return the question, or an empty text, because an old trial is still shown."""
    try:
        question = find_label(read_case(case_path), LABELS["question"])
    except (OSError, UnicodeDecodeError):
        # The reason is already logged where the file is read.
        return ""
    if question == "":
        logger.warning("The page has no question, because the charge sheet has none")
    return question


def load_prompts(prompts_dir: Path) -> dict[str, Agent]:
    agents: dict[str, Agent] = {}
    for path in sorted(find_prompts(prompts_dir)):
        try:
            agent = read_agent(path)
        except (OSError, UnicodeDecodeError):
            # The reason is already logged where the file is read.
            continue
        agents[agent.name] = agent
    return agents
