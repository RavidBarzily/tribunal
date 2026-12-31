"""W26 and rule 17: each finished trial shows its date and time, never its run ID."""

import re
from pathlib import Path

import pytest

from page_fakes import STORED_ID, UTC_ID, make_trial
from page_helpers import (
    PAGE_STATES,
    SOURCES,
    PageBench,
    make_bench,
    open_in_state,
    show_stored,
    show_trial,
)
from page_screens import last_date, top_screen, trial_date
from page_text import visible_text

DATES = {
    UTC_ID: "Trial of 2 January 2027, 16:03 UTC",
    STORED_ID: "Trial of 1 January 2026, 12:00, time zone not recorded",
    "20261223-160310-5e2817": (
        "Trial of 23 December 2026, 16:03, time zone not recorded"
    ),
    "20270930-000501Z-aaaaaa": "Trial of 30 September 2027, 00:05 UTC",
}


@pytest.mark.parametrize("source", ["database", "runs"])
@pytest.mark.parametrize(("run_id", "expected"), DATES.items())
def test_date_and_time(tmp_path: Path, run_id: str, expected: str, source: str) -> None:
    bench = PageBench(tmp_path)
    # The page already made a trial with one of these IDs in tmp_path.
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    show_stored(bench, source, make_trial(other_dir, run_id))
    assert last_date(bench.html_pages[-1]) == expected
    # The other tests build the expected date with this helper.
    assert trial_date(run_id) == expected


@pytest.mark.parametrize("state", ["failed judge", "failed advocate"])
def test_failed_trial_has_date(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    bench.run_one()
    shown = visible_text(top_screen(bench.html_pages[-1]).only("when"))
    assert shown == trial_date(bench.database.trials[-1].run_id)
    assert shown.endswith(" UTC")


@pytest.mark.parametrize("state", PAGE_STATES)
def test_no_run_id_in_html(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    open_in_state(bench, state)
    for html in bench.html_pages:
        assert re.findall(r"\d{8}-\d{6}", html) == []


@pytest.mark.parametrize("source", SOURCES)
def test_no_new_run_id_in_html(tmp_path: Path, source: str) -> None:
    bench = show_trial(tmp_path, source, {})
    assert re.findall(r"\d{8}-\d{6}", bench.html_pages[-1]) == []
