"""Holds the result of a run, and the text blocks shared by screen and protocol."""

from dataclasses import dataclass
from typing import Any

from tribunal.agent_run import AgentRun
from tribunal.charge_sheet import ChargeSheet


@dataclass
class CaseRun:
    run_id: str
    sheet: ChargeSheet
    advocates: list[AgentRun]
    judges: list[AgentRun]

    @property
    def agent_runs(self) -> list[AgentRun]:
        return self.advocates + self.judges

    @property
    def status(self) -> str:
        return "COMPLETE" if has_all_answers(self.agent_runs) else "INCOMPLETE"


def has_all_answers(agent_runs: list[AgentRun]) -> bool:
    return all(agent_run.answer is not None for agent_run in agent_runs)


def background_lines(sheet: ChargeSheet) -> list[str]:
    facts = [f"- {fact_id}: {fact}" for fact_id, fact in sheet.facts.items()]
    return ["## Case background", "", sheet.background, "", *facts, ""]


def failure_lines(case_run: CaseRun) -> list[str]:
    """Name each agent that was called and failed."""
    lines = [
        f"{agent_run.agent.title} failed."
        for agent_run in case_run.agent_runs
        if agent_run.calls and agent_run.answer is None
    ]
    return [*lines, ""] if lines else []


def verdict_lines(judges: list[AgentRun]) -> list[str]:
    """Put the verdicts side by side, each below the name of its judge."""
    titles = [judge.agent.title for judge in judges]
    verdicts = [
        "failed" if judge.answer is None else judge.answer["verdict"]
        for judge in judges
    ]
    width = max(len(cell) for cell in titles + verdicts)
    return [
        table_row([title.ljust(width) for title in titles]),
        table_row(["-" * width] * len(judges)),
        table_row([verdict.ljust(width) for verdict in verdicts]),
        "",
    ]


def table_row(cells: list[str]) -> str:
    return f"| {' | '.join(cells)} |"


def answer_blocks(agent_runs: list[AgentRun]) -> list[str]:
    """Return every answer in full, each below the name of its agent."""
    lines: list[str] = []
    for agent_run in agent_runs:
        lines.extend([f"### {agent_run.agent.title}", ""])
        if agent_run.answer is None:
            lines.append("No valid answer.")
        elif agent_run.agent.is_judge:
            lines.extend(ruling_lines(agent_run.answer))
        else:
            lines.extend(argument_lines(agent_run.answer))
        lines.append("")
    return lines


def ruling_lines(answer: dict[str, Any]) -> list[str]:
    objection = answer["strongest_objection"]
    return [
        f"- Verdict: {answer['verdict']}",
        f"- Main principle: {answer['main_principle']}",
        *cited_lines("Reason", answer["reasons"], "reason"),
        f"- Strongest objection: {objection['objection']}",
        f"- Answer to it: {objection['answer']}",
        f"- Doubt: {answer['doubt']}",
    ]


def argument_lines(answer: dict[str, Any]) -> list[str]:
    point_against = answer["strongest_point_against"]
    return [
        f"- Position: {answer['position']}",
        *cited_lines("Point", answer["argument"], "point"),
        f"- Strongest point against: {point_against['point']}",
        f"- Answer to it: {point_against['answer']}",
        f"- Doubt: {answer['doubt']}",
        f"- Closing: {answer['closing']}",
    ]


def cited_lines(label: str, items: list[dict[str, Any]], text_name: str) -> list[str]:
    return [
        f"- {label} {num}: {item[text_name]} [{', '.join(item['facts'])}]"
        for num, item in enumerate(items, start=1)
    ]
