"""Holds what the page may show of a trial. Hidden answers are never in it."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from tribunal.agent_run import AgentRun
from tribunal.report_parts import (
    AnswerField,
    CaseRun,
    answer_fields,
    has_all_answers,
)
from tribunal.setup import Agent

NO_ANSWER = "no answer"
START_TIME_LENGTH = 15


class AgentState(StrEnum):
    """What the page writes below an agent. A COMPLETE trial shows no state."""

    NONE = ""
    WAITING = "Waiting"
    WORKING = "Working"
    DONE = "Done"
    FAILED = "Failed"
    RULING_HIDDEN = "Ruling not shown"
    ARGUMENT_HIDDEN = "Argument not shown"
    NOT_CALLED = "Not called"


@dataclass(frozen=True)
class AgentResult:
    agent: Agent
    state: AgentState = AgentState.NONE
    model: str = NO_ANSWER
    is_backup: bool = False
    verdict: str = ""
    fields: list[AnswerField] = field(default_factory=list)


@dataclass(frozen=True)
class TrialView:
    date_text: str
    background: str
    facts: dict[str, str]
    results: list[AgentResult]

    @property
    def advocates(self) -> list[AgentResult]:
        return [result for result in self.results if not result.agent.is_judge]

    @property
    def judges(self) -> list[AgentResult]:
        return [result for result in self.results if result.agent.is_judge]


def view_of_run(case_run: CaseRun) -> TrialView:
    """Return what section 3 of SPEC.md allows the visitor to see of this run."""
    results = [
        make_result(agent_run, find_state(agent_run, case_run))
        for agent_run in case_run.agent_runs
    ]
    sheet = case_run.sheet
    date_text = describe_date(case_run.run_id)
    return TrialView(date_text, sheet.background, sheet.facts, results)


def find_state(agent_run: AgentRun, case_run: CaseRun) -> AgentState:
    if case_run.status == "COMPLETE":
        return AgentState.NONE
    if not agent_run.calls:
        return AgentState.NOT_CALLED
    if agent_run.answer is None:
        return AgentState.FAILED
    if agent_run.agent.is_judge:
        return AgentState.RULING_HIDDEN
    if has_all_answers(case_run.advocates):
        return AgentState.DONE
    return AgentState.ARGUMENT_HIDDEN


def make_result(agent_run: AgentRun, state: AgentState) -> AgentResult:
    """Copy the answer only if the visitor may see it."""
    is_shown = state in (AgentState.NONE, AgentState.DONE)
    fields = answer_fields(agent_run) if is_shown else []
    return with_answer(
        AgentResult(agent_run.agent, state, agent_run.model, agent_run.is_backup),
        fields,
    )


def with_answer(result: AgentResult, fields: list[AnswerField]) -> AgentResult:
    """Add the texts. The first one of a judge is the verdict, which stands apart."""
    verdict = ""
    if result.agent.is_judge and fields:
        verdict = fields[0].text
        fields = fields[1:]
    return AgentResult(
        result.agent, result.state, result.model, result.is_backup, verdict, fields
    )


def describe_date(run_id: str) -> str:
    """Return the start of the run as a text, or raise ValueError."""
    moment = datetime.strptime(run_id[:START_TIME_LENGTH], "%Y%m%d-%H%M%S")
    # A run from before turn 3 has no Z, because it used an unknown local clock.
    has_zone = run_id[START_TIME_LENGTH:].startswith("Z")
    zone = " UTC" if has_zone else ", time zone not recorded"
    return f"Trial of {moment.day} {moment:%B %Y, %H:%M}{zone}"
