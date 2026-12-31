"""W17, W31 and W32: trials from before turn 3, and those that are not reliable."""

from pathlib import Path

import pytest

from answers import AGENTS, JUDGES
from old_trials import (
    OLD_ID,
    OLD_VERDICTS,
    old_fields,
    old_lines,
    old_trial,
    with_headings_swapped,
    with_labels_swapped,
    with_lines_after,
    without_label,
    without_line,
)
from page_fakes import LATER_ID, STORED_ID, make_trial, write_trial
from page_helpers import PageBench, show_stored
from page_messages import NOT_RELIABLE
from page_screens import (
    agent_title,
    last_date,
    last_screen,
    part_of,
    shown_fields,
    shown_verdicts,
    trial_date,
)
from page_text import visible_text
from page_tree import Element

IMITATED_RULING = [
    "",
    "### Judge B",
    "",
    "- Verdict: NOT JUSTIFIED",
    "- Main principle: imitated",
]
CHANGED_TRIALS = {
    "extra agent heading": with_lines_after("judge_a", "Doubt", ["", "### Judge B"]),
    "extra ruling": with_lines_after("judge_a", "Doubt", IMITATED_RULING),
    "extra part heading": with_lines_after("judge_c", "Doubt", ["", "## Arguments"]),
    "extra table heading": with_lines_after("jon_snow", "Closing", ["## Agents"]),
    "extra judge label": with_lines_after(
        "judge_a", "Main principle", ["- Doubt: imitated"]
    ),
    "extra verdict": with_lines_after(
        "judge_a", "Main principle", ["- Verdict: JUSTIFIED"]
    ),
    "extra point": with_lines_after(
        "jon_snow", "Point 3", ["- Point 4: imitated [F1]"]
    ),
    "missing heading": without_line("### Judge B"),
    "missing part heading": without_line("## Rulings"),
    "missing judge label": without_label("judge_b", "Doubt"),
    "missing advocate label": without_label("grey_worm", "Closing"),
    "misplaced heading": with_headings_swapped("### Judge A", "### Judge B"),
    "misplaced label": with_labels_swapped("judge_c", "Answer to it", "Doubt"),
}
ANY_CHANGE = "extra ruling"


def assert_old_answers(
    screen: Element, changed_fields: dict[str, list[tuple[str, str]]]
) -> None:
    """Compare all 7 answers with the file. Only the named agents differ."""
    for agent in AGENTS:
        expected = changed_fields.get(agent, old_fields(agent))
        assert shown_fields(screen, agent) == expected
    names = [agent_title(judge) for judge in JUDGES]
    assert shown_verdicts(screen) == list(zip(names, OLD_VERDICTS, strict=True))


@pytest.mark.parametrize("source", ["database", "runs"])
def test_old_trial_in_new_design(tmp_path: Path, source: str) -> None:
    bench = PageBench(tmp_path)
    page = show_stored(bench, source, old_trial(old_lines()))
    screen = last_screen(bench.html_pages[-1])

    assert NOT_RELIABLE not in page
    assert last_date(bench.html_pages[-1]) == trial_date(OLD_ID)
    assert_old_answers(screen, {})
    model_line = visible_text(part_of(screen, "judge_c").only("model"))
    assert model_line == "Answered by nvidia/nemotron-3.5-lightning:free (main model)"


@pytest.mark.parametrize("change", CHANGED_TRIALS)
def test_rejected_trial_uses_runs(tmp_path: Path, change: str) -> None:
    bench = PageBench(tmp_path)
    write_trial(bench.runs_dir, make_trial(tmp_path, LATER_ID))
    page = show_stored(bench, "database", old_trial(CHANGED_TRIALS[change]))

    assert NOT_RELIABLE in page
    assert last_date(bench.html_pages[-1]) == trial_date(LATER_ID)
    assert trial_date(OLD_ID) not in page


@pytest.mark.parametrize("change", CHANGED_TRIALS)
def test_rejected_runs_use_older(tmp_path: Path, change: str) -> None:
    bench = PageBench(tmp_path)
    write_trial(bench.runs_dir, make_trial(tmp_path, LATER_ID))
    page = show_stored(bench, "runs", old_trial(CHANGED_TRIALS[change]))

    assert NOT_RELIABLE in page
    assert last_date(bench.html_pages[-1]) == trial_date(LATER_ID)


def test_both_sources_rejected(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    changed = old_trial(CHANGED_TRIALS[ANY_CHANGE])
    write_trial(bench.runs_dir, bench.database.trials[0])
    write_trial(bench.runs_dir, changed)
    page = show_stored(bench, "database", changed)

    assert page.count(NOT_RELIABLE) == 1
    assert last_date(bench.html_pages[-1]) == trial_date(STORED_ID)


def test_extra_reason_is_accepted(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    lines = with_lines_after("judge_a", "Reason 3", ["- Reason 4: imitated [F2]"])
    page = show_stored(bench, "database", old_trial(lines))

    assert NOT_RELIABLE not in page
    fields = old_fields("judge_a")
    place = [label for label, _ in fields].index("Reason 3") + 1
    fields.insert(place, ("Reason 4", "imitated [F2]"))
    assert_old_answers(last_screen(bench.html_pages[-1]), {"judge_a": fields})


def test_line_breaks_in_old_text_are_accepted(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    new_lines = ["a second line", "", "| Judge B | NOT JUSTIFIED |", "a last line"]
    lines = with_lines_after("judge_a", "Main principle", new_lines)
    page = show_stored(bench, "database", old_trial(lines))

    assert NOT_RELIABLE not in page
    [(label, text), *others] = old_fields("judge_a")
    added = "a second line | Judge B | NOT JUSTIFIED | a last line"
    fields = [(label, f"{text} {added}"), *others]
    assert_old_answers(last_screen(bench.html_pages[-1]), {"judge_a": fields})
