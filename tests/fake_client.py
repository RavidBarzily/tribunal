"""A model client that plays scripted answers and records every call."""

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from answers import AGENTS, valid_answer
from tribunal.model_client import ModelReply

Step = str | ModelReply | Exception


@dataclass
class Call:
    agent: str
    model: str
    system_prompt: str
    user_message: str


def prompt_path(prompts_dir: Path, agent: str) -> Path:
    file_name = f"{agent}.md" if agent.startswith("judge_") else f"advocate_{agent}.md"
    return prompts_dir / file_name


def prompt_body(prompts_dir: Path, agent: str) -> str:
    """Return the prompt text after the header between the --- lines."""
    text = prompt_path(prompts_dir, agent).read_text(encoding="utf-8")
    return text.split("---\n", 2)[2].strip()


class FakeClient:
    """Plays the script of each agent, then valid answers."""

    def __init__(self, prompts_dir: Path, scripts: dict[str, list[Step]]) -> None:
        self.calls: list[Call] = []
        self.events: list[tuple[str, str]] = []
        self.finished = {agent: threading.Event() for agent in AGENTS}
        self.before_reply: Callable[[Call], None] | None = None
        self._scripts = {agent: list(steps) for agent, steps in scripts.items()}
        self._lock = threading.Lock()
        self._headings = {
            prompt_body(prompts_dir, agent).splitlines()[0]: agent for agent in AGENTS
        }

    def complete(self, model: str, system_prompt: str, user_message: str) -> ModelReply:
        agent = self._find_agent(system_prompt)
        call = Call(agent, model, system_prompt, user_message)
        step = self._start(call)
        if self.before_reply is not None:
            self.before_reply(call)
        self._finish(agent)

        if isinstance(step, Exception):
            raise step
        if isinstance(step, ModelReply):
            return step
        return ModelReply(
            text=step, model=model, input_tokens=10, output_tokens=20, cost=0.0
        )

    def calls_of(self, agent: str) -> list[Call]:
        return [call for call in self.calls if call.agent == agent]

    def models_of(self, agent: str) -> list[str]:
        return [call.model for call in self.calls_of(agent)]

    def _find_agent(self, system_prompt: str) -> str:
        for line in system_prompt.splitlines():
            if line in self._headings:
                return self._headings[line]
        raise AssertionError("The system prompt belongs to no known agent")

    def _start(self, call: Call) -> Step:
        with self._lock:
            self.calls.append(call)
            self.events.append(("start", call.agent))
            steps = self._scripts.get(call.agent)
            if steps:
                return steps.pop(0)
        return json.dumps(valid_answer(call.agent))

    def _finish(self, agent: str) -> None:
        with self._lock:
            self.events.append(("end", agent))
        self.finished[agent].set()
