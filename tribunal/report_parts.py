"""Holds the result of a run, and the text blocks shared by screen and protocol."""

from dataclasses import dataclass, field
from typing import Any

from tribunal.agent_run import AgentRun
from tribunal.charge_sheet import ChargeSheet
from tribunal.one_line import one_line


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


@dataclass(frozen=True)
class AnswerField:
    """One labelled text of an answer, with the facts it cites."""

    label: str
    text: str
    facts: list[str] = field(default_factory=list)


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
        else:
            lines.extend(field_line(item) for item in answer_fields(agent_run))
        lines.append("")
    return lines


def field_line(item: AnswerField) -> str:
    cites = f" [{', '.join(item.facts)}]" if item.facts else ""
    return f"- {item.label}: {item.text}{cites}"


def answer_fields(agent_run: AgentRun) -> list[AnswerField]:
    """Return the texts of a valid answer, in the order in which they are shown."""
    if agent_run.agent.is_judge:
        return ruling_fields(agent_run.answer)
    return argument_fields(agent_run.answer)


def ruling_fields(answer: dict[str, Any]) -> list[AnswerField]:
    objection = answer["strongest_objection"]
    return [
        text_field("Verdict", answer["verdict"]),
        text_field("Main principle", answer["main_principle"]),
        *cited_fields("Reason", answer["reasons"], "reason"),
        text_field("Strongest objection", objection["objection"]),
        text_field("Answer to it", objection["answer"]),
        text_field("Doubt", answer["doubt"]),
    ]


def argument_fields(answer: dict[str, Any]) -> list[AnswerField]:
    point_against = answer["strongest_point_against"]
    return [
        text_field("Position", answer["position"]),
        *cited_fields("Point", answer["argument"], "point"),
        text_field("Strongest point against", point_against["point"]),
        text_field("Answer to it", point_against["answer"]),
        text_field("Doubt", answer["doubt"]),
        text_field("Closing", answer["closing"]),
    ]


def text_field(label: str, text: str) -> AnswerField:
    return AnswerField(label, one_line(text))


def cited_fields(
    label: str, items: list[dict[str, Any]], text_name: str
) -> list[AnswerField]:
    return [
        AnswerField(f"{label} {num}", one_line(item[text_name]), item["facts"])
        for num, item in enumerate(items, start=1)
    ]
