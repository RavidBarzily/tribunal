"""Reads the charge sheet, checks that it is complete, and numbers its facts."""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

LABELS = {"defendant": "Defendant", "act": "What happened", "question": "Question"}
FACTS_HEADING = "## Agreed factual record"

logger = logging.getLogger(__name__)


@dataclass
class ChargeSheet:
    background: str
    facts: dict[str, str]
    numbered_text: str


class ChargeSheetError(Exception):
    """The charge sheet lacks a part that every agent needs."""

    def __init__(self, missing: list[str]) -> None:
        super().__init__(f"The charge sheet is missing: {', '.join(missing)}")
        self.missing = missing


def load_charge_sheet(case_path: Path) -> ChargeSheet:
    """Return the checked charge sheet, or raise an error naming what is missing."""
    text = read_case(case_path)
    parts = {part: find_label(text, label) for part, label in LABELS.items()}
    facts, numbered_text = number_facts(text)

    missing = [part for part, value in parts.items() if value == ""]
    if not facts:
        missing.append("fact")
    if missing:
        raise ChargeSheetError(missing)

    return ChargeSheet(parts["act"], facts, numbered_text)


def read_case(case_path: Path) -> str:
    try:
        return case_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        logger.error("Reading the charge sheet failed: %s", error)
        raise


def find_label(text: str, label: str) -> str:
    """Return the text after a label, or an empty string if there is none."""
    # Only spaces and tabs are skipped, so a blank label never takes the next line.
    pattern = rf"^- \*\*{re.escape(label)}:\*\*[ \t]*(\S.*)$"
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def number_facts(text: str) -> tuple[dict[str, str], str]:
    """Return the facts by number, and the full text with those numbers added."""
    facts: dict[str, str] = {}
    lines: list[str] = []
    is_in_facts = False

    for line in text.split("\n"):
        if line.startswith("## "):
            is_in_facts = line.strip() == FACTS_HEADING

        fact = line.removeprefix("- ").strip()
        if is_in_facts and line.startswith("- ") and fact != "":
            fact_id = f"F{len(facts) + 1}"
            facts[fact_id] = fact
            line = f"- {fact_id}: {fact}"
        lines.append(line)

    return facts, "\n".join(lines).strip()
