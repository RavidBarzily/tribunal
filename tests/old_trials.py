"""A real trial from before turn 3, and copies of it with changed lines.

The file in runs/ is only read. It never changes, so it keeps the old format.
"""

import re
from typing import Any

from answers import JUDGES
from page_screens import Fields, agent_title
from run_helpers import PROJECT_DIR

OLD_ID = "20261223-160310-5e2817"
OLD_VERDICTS = ["NOT JUSTIFIED", "JUSTIFIED", "NOT JUSTIFIED"]


def old_lines() -> list[str]:
    path = PROJECT_DIR / "runs" / OLD_ID / "protocol.md"
    return path.read_text(encoding="utf-8").splitlines()


def old_trial(lines: list[str]) -> Any:
    """Return the trial with these lines as its protocol."""
    from tribunal.trial_store import StoredTrial

    path = PROJECT_DIR / "runs" / OLD_ID / "budget.json"
    budget = path.read_text(encoding="utf-8")
    return StoredTrial(OLD_ID, "COMPLETE", "\n".join(lines) + "\n", budget)


def old_fields(agent: str) -> Fields:
    """Return each label with its text. A verdict has its own place on the page."""
    lines = old_lines()
    start = lines.index(f"### {agent_title(agent)}") + 1
    fields: Fields = []
    for line in lines[start:]:
        if line.startswith("#"):
            break
        match = re.fullmatch(r"- ([^:]+): (.+)", line)
        if match is not None and match.group(1) != "Verdict":
            fields.append((match.group(1), match.group(2)))

    assert len(fields) >= 6 if agent in JUDGES else len(fields) == 8
    return fields


def find_line(lines: list[str], agent: str, label: str) -> int:
    """Return the place of the first line with this label below the agent."""
    start = lines.index(f"### {agent_title(agent)}")
    return next(
        idx for idx in range(start, len(lines)) if lines[idx].startswith(f"- {label}: ")
    )


def with_lines_after(agent: str, label: str, new_lines: list[str]) -> list[str]:
    """Return the protocol with lines added, as if the agent wrote them."""
    lines = old_lines()
    place = find_line(lines, agent, label) + 1
    return [*lines[:place], *new_lines, *lines[place:]]


def without_label(agent: str, label: str) -> list[str]:
    lines = old_lines()
    del lines[find_line(lines, agent, label)]
    return lines


def without_line(line: str) -> list[str]:
    lines = old_lines()
    lines.remove(line)
    return lines


def with_labels_swapped(agent: str, first: str, second: str) -> list[str]:
    lines = old_lines()
    return swapped(
        lines, find_line(lines, agent, first), find_line(lines, agent, second)
    )


def with_headings_swapped(first: str, second: str) -> list[str]:
    lines = old_lines()
    return swapped(lines, lines.index(first), lines.index(second))


def swapped(lines: list[str], first: int, second: int) -> list[str]:
    lines[first], lines[second] = lines[second], lines[first]
    return lines
