"""Runs one agent: its model calls, retries, backup model and failures."""

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Any

from tribunal import model_client
from tribunal.model_client import ModelClient, ModelReply, ModelUnavailable
from tribunal.setup import Agent
from tribunal.validation import InvalidAnswer, check_advocate, check_judge

MAX_ATTEMPTS = 3
RETRY_NOTE = "\n\nYour previous answer broke a format rule: {rule}"
KEY_NAME = "OPENROUTER_API_KEY"

logger = logging.getLogger(__name__)


@dataclass
class CallRecord:
    agent: str
    requested_model: str
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost: float | None = None
    duration_seconds: float | None = None


@dataclass
class AgentRun:
    agent: Agent
    calls: list[CallRecord] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    answer: dict[str, Any] | None = None

    @property
    def shown_call(self) -> CallRecord | None:
        """Return the last call a model answered, or else the last call."""
        answered = [call for call in self.calls if call.model is not None]
        candidates = answered or self.calls
        return candidates[-1] if candidates else None

    @property
    def model(self) -> str:
        call = self.shown_call
        return "no answer" if call is None or call.model is None else call.model

    @property
    def is_backup(self) -> bool:
        call = self.shown_call
        return call is not None and call.requested_model != self.agent.main_model


def run_agent(
    client: ModelClient, agent: Agent, case_message: str, fact_ids: set[str]
) -> AgentRun:
    """Call the agent until its answer is valid or its attempts are used up."""
    agent_run = AgentRun(agent)
    check_answer = check_judge if agent.is_judge else check_advocate
    model = agent.main_model
    note = ""

    for _ in range(MAX_ATTEMPTS):
        try:
            reply = call_model(client, agent_run, model, case_message + note)
            agent_run.answer = check_answer(reply.text, fact_ids)
            return agent_run
        except ModelUnavailable as error:
            record_failure(agent_run, str(error))
            model = agent.backup_model
            note = ""
        except InvalidAnswer as error:
            record_failure(agent_run, str(error))
            note = RETRY_NOTE.format(rule=error)
        # Any other error must fail this agent only, so both files are still written.
        except Exception as error:
            record_failure(agent_run, f"{type(error).__name__}: {error}")
            return agent_run

    return agent_run


def call_model(
    client: ModelClient, agent_run: AgentRun, model: str, message: str
) -> ModelReply:
    """Make one call within the time limit, and record it even if it fails."""
    record = CallRecord(agent_run.agent.name, model)
    agent_run.calls.append(record)
    time_limit = model_client.CALL_TIMEOUT_SECONDS

    start_time = time.monotonic()
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(client.complete, model, agent_run.agent.prompt, message)
    # Not waiting here lets the run go on while a call that is too slow still hangs.
    executor.shutdown(wait=False)
    finished = wait([future], timeout=time_limit).done
    record.duration_seconds = time.monotonic() - start_time

    if not finished:
        raise ModelUnavailable(f"no answer within {time_limit} seconds")
    reply = future.result()
    record.model = reply.model
    record.input_tokens = reply.input_tokens
    record.output_tokens = reply.output_tokens
    record.cost = reply.cost
    return reply


def record_failure(agent_run: AgentRun, reason: str) -> None:
    """Save and log why an attempt failed, without the key."""
    clean_reason = clean_text(reason)
    agent_run.failures.append(clean_reason)
    logger.warning(
        "%s failed attempt %d: %s",
        agent_run.agent.name,
        len(agent_run.calls),
        clean_reason,
    )


def clean_text(text: str) -> str:
    """Remove the key, which a provider can repeat in an error, and line breaks."""
    key = os.environ.get(KEY_NAME, "").strip()
    if key != "":
        text = text.replace(key, "[key removed]")
    return " ".join(text.split())
