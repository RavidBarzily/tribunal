"""Reads the answers of a stored COMPLETE trial back from its protocol.md.

Text in an old protocol can imitate a heading or a label. The real ones are always
there, so an imitated one is a duplicate. Then the trial is rejected, not guessed.
"""

import re
from dataclasses import dataclass

from tribunal.protocol import COLUMNS
from tribunal.report_parts import AnswerField, table_row
from tribunal.setup import NUM_ADVOCATES, NUM_JUDGES, Agent
from tribunal.trial_store import COMPLETE, StoredTrial
from tribunal.trial_view import AgentResult, TrialView, describe_date, with_answer
from tribunal.validation import MIN_REASONS, NUM_POINTS, VERDICTS

TABLE_HEADING = "## Agents"
BACKGROUND_HEADING = "## Case background"
MODEL_KINDS = ("main", "backup")
LABEL = re.compile(
    r"- (Verdict|Main principle|Reason \d+|Strongest objection|Answer to it|Doubt"
    r"|Position|Point \d+|Strongest point against|Closing|F\d+): (.*)"
)
CITED_TEXT = re.compile(r"(.*) \[(F\d+(?:, F\d+)*)\]", re.DOTALL)
CELL_BORDER = re.compile(r"(?<!\\)\|")


class UnreliableTrial(Exception):
    """It is not certain who wrote what in this protocol."""


@dataclass
class Part:
    """A heading or a label, with the text up to the next one."""

    name: str
    lines: list[str]

    @property
    def text(self) -> str:
        return "\n".join(self.lines).strip()


def read_view(trial: StoredTrial) -> TrialView:
    """Return what the page shows of the trial, or raise UnreliableTrial."""
    # Only \n starts a line in the file, so any other break belongs to a text.
    lines = trial.protocol.split("\n")
    results = read_agent_table(lines)
    title = f"# Protocol of run {trial.run_id}"
    sections = split_sections(lines, list_headings(title, results))
    if sections[title][0].text != f"Status: {COMPLETE}":
        raise UnreliableTrial("the status is not at the top")

    background, *facts = sections[BACKGROUND_HEADING]
    check_labels(facts, [f"F{num}" for num in range(1, len(facts) + 1)])
    try:
        date_text = describe_date(trial.run_id)
    except ValueError as error:
        raise UnreliableTrial("the run ID has no date") from error
    return TrialView(
        date_text,
        background.text,
        {fact.name: fact.text for fact in facts},
        [read_answer(result, sections[agent_heading(result)]) for result in results],
    )


def read_agent_table(lines: list[str]) -> list[AgentResult]:
    """Read the last table, because no model text can come after it."""
    if TABLE_HEADING not in lines:
        raise UnreliableTrial("the table of agents is missing")
    start = len(lines) - lines[::-1].index(TABLE_HEADING)
    table = [line for line in lines[start:] if line != ""]
    if table[:1] != [table_row(COLUMNS)]:
        raise UnreliableTrial("the table of agents has another header")

    # The line below the header holds only dashes.
    results = [read_agent_row(row) for row in table[2:]]
    panel = [result.agent.is_judge for result in results]
    names = {result.agent.name for result in results}
    has_full_panel = panel == [False] * NUM_ADVOCATES + [True] * NUM_JUDGES
    if not has_full_panel or len(names) < len(results):
        raise UnreliableTrial("the table does not hold the full panel")
    return results


def read_agent_row(row: str) -> AgentResult:
    # Each cell has one space on both sides. A bar inside a cell has a backslash.
    cells = [cell[1:-1].replace("\\|", "|") for cell in CELL_BORDER.split(row)[1:-1]]
    if len(cells) != len(COLUMNS) or cells[2] not in MODEL_KINDS:
        raise UnreliableTrial("a row of the table is broken")

    name, model, model_kind, version, *_ = cells
    if re.fullmatch(r"\w+", name) is None:
        raise UnreliableTrial("an agent has no valid name")
    agent = Agent(name, name.startswith("judge_"), side="", version=version, prompt="")
    return AgentResult(agent, model=model, is_backup=model_kind == "backup")


def list_headings(title: str, results: list[AgentResult]) -> list[str]:
    """Return every heading of a COMPLETE protocol, in its order."""
    advocates = [agent_heading(item) for item in results if not item.agent.is_judge]
    judges = [agent_heading(item) for item in results if item.agent.is_judge]
    return [
        title,
        BACKGROUND_HEADING,
        "## Verdicts",
        "## Rulings",
        *judges,
        "## Arguments",
        *advocates,
        TABLE_HEADING,
    ]


def agent_heading(result: AgentResult) -> str:
    return f"### {result.agent.title}"


def split_sections(lines: list[str], headings: list[str]) -> dict[str, list[Part]]:
    """Return each heading with its labels, if every heading is there once."""
    if lines[0] != headings[0]:
        raise UnreliableTrial("the title is not at the top")

    sections: list[list[Part]] = []
    for line in lines:
        label = LABEL.fullmatch(line)
        if line in headings:
            sections.append([Part(line, [])])
        elif label is not None:
            sections[-1].append(Part(label.group(1), [label.group(2)]))
        else:
            sections[-1][-1].lines.append(line)

    if [section[0].name for section in sections] != headings:
        raise UnreliableTrial("a heading is extra, missing or misplaced")
    for heading in ("## Verdicts", "## Rulings", "## Arguments", TABLE_HEADING):
        check_labels(sections[headings.index(heading)][1:], [])
    return dict(zip(headings, sections, strict=True))


def check_labels(parts: list[Part], expected: list[str]) -> None:
    if [part.name for part in parts] != expected:
        raise UnreliableTrial("a label is extra, missing or misplaced")


def read_answer(result: AgentResult, section: list[Part]) -> AgentResult:
    """Return the agent with its texts, if exactly its own labels are there."""
    parts = section[1:]
    is_judge = result.agent.is_judge
    check_labels(parts, ruling_labels(parts) if is_judge else argument_labels())
    if is_judge and parts[0].text not in VERDICTS:
        raise UnreliableTrial("a verdict is not one of the allowed ones")
    return with_answer(result, [read_field(part) for part in parts])


def ruling_labels(parts: list[Part]) -> list[str]:
    """Return the labels of a ruling. Only its number of reasons is free."""
    num_reasons = sum(part.name.startswith("Reason ") for part in parts)
    reasons = range(1, max(num_reasons, MIN_REASONS) + 1)
    return [
        "Verdict",
        "Main principle",
        *[f"Reason {num}" for num in reasons],
        "Strongest objection",
        "Answer to it",
        "Doubt",
    ]


def argument_labels() -> list[str]:
    return [
        "Position",
        *[f"Point {num}" for num in range(1, NUM_POINTS + 1)],
        "Strongest point against",
        "Answer to it",
        "Doubt",
        "Closing",
    ]


def read_field(part: Part) -> AnswerField:
    """Split the cited facts from the text of a reason or a point."""
    cited = CITED_TEXT.fullmatch(part.text)
    if cited is None or not part.name.startswith(("Reason ", "Point ")):
        return AnswerField(part.name, part.text)
    return AnswerField(part.name, cited.group(1), cited.group(2).split(", "))
