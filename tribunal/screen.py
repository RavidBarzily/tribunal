"""Builds the text that the user sees."""

from tribunal.agent_run import AgentRun
from tribunal.report_parts import (
    CaseRun,
    answer_blocks,
    background_lines,
    failure_lines,
    has_all_answers,
    verdict_lines,
)


def build_screen(case_run: CaseRun) -> str:
    """Show answers only when the reader can compare them fairly."""
    lines = background_lines(case_run.sheet)
    if case_run.status == "COMPLETE":
        lines.extend(["## Verdicts", "", *verdict_lines(case_run.judges)])
        lines.extend(["## Rulings", "", *answer_blocks(case_run.judges)])
    else:
        lines.extend([f"## Status: {case_run.status}", "", *failure_lines(case_run)])
        lines.extend(["No verdict is shown.", ""])

    if has_all_answers(case_run.advocates):
        lines.extend(["## Arguments", "", *answer_blocks(case_run.advocates)])
    lines.extend(["## Models", ""])
    lines.extend(model_line(agent_run) for agent_run in case_run.agent_runs)
    return "\n".join(lines)


def model_line(agent_run: AgentRun) -> str:
    title = agent_run.agent.title
    if not agent_run.calls:
        return f"- {title}: not called"
    backup_mark = " (backup model)" if agent_run.is_backup else ""
    return f"- {title}: {agent_run.model}{backup_mark}"
