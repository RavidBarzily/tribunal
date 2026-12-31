"""Builds protocol.md, the full record of a run."""

from tribunal.agent_run import AgentRun
from tribunal.one_line import one_line
from tribunal.report_parts import (
    CaseRun,
    answer_blocks,
    background_lines,
    failure_lines,
    has_all_answers,
    table_row,
    verdict_lines,
)

HIDDEN_MARK = " (not shown to the user)"
COLUMNS = [
    "agent",
    "model",
    "main or backup",
    "prompt version",
    "attempts",
    "failure reason",
]


def build_protocol(case_run: CaseRun) -> str:
    """Record every valid answer, and mark the ones the user did not see."""
    verdict_mark = "" if case_run.status == "COMPLETE" else HIDDEN_MARK
    argument_mark = "" if has_all_answers(case_run.advocates) else HIDDEN_MARK

    lines = [f"# Protocol of run {case_run.run_id}", ""]
    lines.extend([f"Status: {case_run.status}", "", *failure_lines(case_run)])
    lines.extend(background_lines(case_run.sheet))
    if has_all_answers(case_run.advocates):
        lines.extend([f"## Verdicts{verdict_mark}", ""])
        lines.extend(verdict_lines(case_run.judges))
        lines.extend([f"## Rulings{verdict_mark}", ""])
        lines.extend(answer_blocks(case_run.judges))
    else:
        lines.extend(["## Verdicts", "", "The judges were not called.", ""])
    lines.extend([f"## Arguments{argument_mark}", ""])
    lines.extend(answer_blocks(case_run.advocates))
    lines.extend(["## Agents", "", *agent_table(case_run.agent_runs), ""])
    return "\n".join(lines)


def agent_table(agent_runs: list[AgentRun]) -> list[str]:
    rows = [table_row(agent_cells(agent_run)) for agent_run in agent_runs]
    return [table_row(COLUMNS), table_row(["---"] * len(COLUMNS)), *rows]


def agent_cells(agent_run: AgentRun) -> list[str]:
    """Return the table cells of one agent, in the order of COLUMNS."""
    model_kind = "backup" if agent_run.is_backup else "main"
    reasons = [
        f"attempt {num}: {reason}"
        for num, reason in enumerate(agent_run.failures, start=1)
    ]
    failure = "; ".join(reasons) or "-"
    if not agent_run.calls:
        model_kind = "-"
        failure = "not run"

    cells = [
        agent_run.agent.name,
        agent_run.model,
        model_kind,
        agent_run.agent.version,
        str(len(agent_run.calls)),
        failure,
    ]
    # A bar inside a cell would start a new column.
    return [one_line(cell).replace("|", "\\|") for cell in cells]
