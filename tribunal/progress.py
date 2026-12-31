"""Remembers the state of each agent while a trial runs, without any answer text."""

from tribunal.agent_run import AgentRun
from tribunal.setup import Agent
from tribunal.trial_view import AgentResult, AgentState


class TrialProgress:
    """The agents write their states here, and the page reads them."""

    def __init__(self) -> None:
        self._results: dict[str, AgentResult] = {}

    def start(self, agent: Agent) -> None:
        self._results[agent.name] = AgentResult(agent, AgentState.WORKING)

    def finish(self, agent_run: AgentRun) -> None:
        is_done = agent_run.answer is not None
        self._results[agent_run.agent.name] = AgentResult(
            agent_run.agent,
            AgentState.DONE if is_done else AgentState.FAILED,
            agent_run.model,
            agent_run.is_backup,
        )

    def result_of(self, agent: Agent) -> AgentResult:
        waiting = AgentResult(agent, AgentState.WAITING)
        return self._results.get(agent.name, waiting)
