"""Reads the prompt files and the configuration, and lists what is missing."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SIDES = ("prosecution", "defense")
NUM_ADVOCATES = 4
NUM_JUDGES = 3

logger = logging.getLogger(__name__)


@dataclass
class Agent:
    name: str
    is_judge: bool
    side: str
    version: str
    prompt: str
    main_model: str = ""
    backup_model: str = ""

    @property
    def title(self) -> str:
        return self.name.replace("_", " ").title()


def load_agents(prompts_dir: Path, config_path: Path) -> tuple[list[Agent], list[str]]:
    """Return the agents in court order, and the name of each missing entry."""
    models = read_models(config_path)
    if models is None:
        return [], [f"config: {config_path.name}"]

    agents = [read_agent(path) for path in find_prompts(prompts_dir)]
    missing = find_missing_prompts(agents, models)
    for agent in agents:
        missing.extend(set_models(agent, models.get(agent.name)))

    num_judges = sum(agent.is_judge for agent in agents)
    has_full_panel = (len(agents) - num_judges, num_judges) == (
        NUM_ADVOCATES,
        NUM_JUDGES,
    )
    if not missing and not has_full_panel:
        missing.append(f"prompts: {NUM_ADVOCATES} advocates and {NUM_JUDGES} judges")
    if missing:
        return [], missing
    return sorted(agents, key=court_place), []


def read_models(config_path: Path) -> dict[str, Any] | None:
    """Return the models by agent name, or None if the file is not usable."""
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        logger.error("Reading the configuration failed: %s", error)
        return None

    models = config.get("agents") if isinstance(config, dict) else None
    return models if isinstance(models, dict) else None


def find_prompts(prompts_dir: Path) -> list[Path]:
    return [*prompts_dir.glob("advocate_*.md"), *prompts_dir.glob("judge_*.md")]


def read_agent(path: Path) -> Agent:
    """Read one prompt file: a header between --- lines, then the prompt."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        logger.error("Reading the prompt %s failed: %s", path.name, error)
        raise

    header: dict[str, str] = {}
    parts = text.split("---\n", 2)
    if len(parts) == 3:
        text = parts[2]
        for line in parts[1].splitlines():
            field, _, value = line.partition(":")
            header[field.strip()] = value.strip()

    return Agent(
        name=path.stem.removeprefix("advocate_"),
        is_judge=path.stem.startswith("judge_"),
        side=header.get("side", ""),
        version=header.get("version", ""),
        prompt=text.strip(),
    )


def find_missing_prompts(agents: list[Agent], models: dict[str, Any]) -> list[str]:
    """Name each configured agent without a prompt, and each incomplete prompt."""
    known_names = {agent.name for agent in agents}
    missing = [f"prompt: {name}" for name in models if name not in known_names]
    for agent in agents:
        if agent.prompt == "":
            missing.append(f"prompt: {agent.name}")
        if agent.version == "":
            missing.append(f"prompt: {agent.name}.version")
        if not agent.is_judge and agent.side not in SIDES:
            missing.append(f"prompt: {agent.name}.side")
    return missing


def set_models(agent: Agent, entry: Any) -> list[str]:
    """Give the agent its two models, and return what its entry lacks."""
    if not isinstance(entry, dict):
        return [f"config: {agent.name}"]

    missing: list[str] = []
    for field in ("main", "backup"):
        model = entry.get(field)
        if not isinstance(model, str) or model.strip() == "":
            missing.append(f"config: {agent.name}.{field}")
    if not missing:
        agent.main_model = entry["main"]
        agent.backup_model = entry["backup"]
    return missing


def court_place(agent: Agent) -> tuple[int, str]:
    """Return the sorting place: prosecution, then defense, then the judges."""
    if agent.is_judge:
        return len(SIDES), agent.name
    return SIDES.index(agent.side), agent.name
