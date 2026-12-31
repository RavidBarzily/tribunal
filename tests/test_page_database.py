"""W14 and W17: which trials are saved, and which one is shown after a restart.

The real Neon database code is not tested. It is checked by hand after deployment.
"""

from pathlib import Path

import pytest

from answers import BROKEN_JSON
from page_fakes import (
    LAST_ID,
    LATER_ID,
    STORED_ID,
    Scripts,
    database_error,
    make_trial,
    write_trial,
)
from page_helpers import PageBench, make_bench
from page_messages import JUDGE_FAILED, NOT_SAVED, READ_FAILED
from page_screens import last_date, trial_date

INCOMPLETE_SCRIPTS: Scripts = {"judge_b": [BROKEN_JSON] * 3}


def assert_last_trial(bench: PageBench, run_id: str) -> None:
    """Check which COMPLETE trial the newest page shows."""
    assert last_date(bench.html_pages[-1]) == trial_date(run_id)


def only_run_dir(bench: PageBench) -> Path:
    run_dirs = list(bench.runs_dir.iterdir())
    assert len(run_dirs) == 1
    return run_dirs[0]


@pytest.mark.parametrize(
    ("trial_end", "status"),
    [
        ("complete", "COMPLETE"),
        ("failed judge", "INCOMPLETE"),
        ("failed advocate", "INCOMPLETE"),
    ],
)
def test_finished_trial_is_saved(tmp_path: Path, trial_end: str, status: str) -> None:
    bench = make_bench(tmp_path, trial_end)
    page = bench.run_one()
    run_dir = only_run_dir(bench)

    assert len(bench.database.trials) == 2
    trial = bench.database.trials[-1]
    assert trial.run_id == run_dir.name
    assert trial.status == status
    assert trial.protocol == (run_dir / "protocol.md").read_text(encoding="utf-8")
    assert trial.budget == (run_dir / "budget.json").read_text(encoding="utf-8")
    assert NOT_SAVED not in page


@pytest.mark.parametrize("trial_end", ["failed save", "crashed save"])
def test_failed_save_is_shown(tmp_path: Path, trial_end: str) -> None:
    bench = make_bench(tmp_path, trial_end)
    page = bench.run_one()

    assert NOT_SAVED in page
    assert_last_trial(bench, only_run_dir(bench).name)


def test_failed_save_of_incomplete_trial(tmp_path: Path) -> None:
    bench = make_bench(tmp_path, "failed judge")
    bench.database.save_error = database_error("no connection")
    page = bench.run_one()

    assert NOT_SAVED in page
    assert JUDGE_FAILED in page
    assert_last_trial(bench, STORED_ID)


def test_failed_read_is_shown(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    assert READ_FAILED not in bench.open()

    write_trial(bench.runs_dir, make_trial(tmp_path, LATER_ID))
    bench.database.read_error = database_error("no connection")
    bench.restart()
    page = bench.open()

    assert READ_FAILED in page
    assert_last_trial(bench, LATER_ID)
    bench.run_one()


def test_restart_shows_newest_in_database(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    newest_complete = make_trial(tmp_path, LATER_ID)
    newer_incomplete = make_trial(tmp_path, LAST_ID, INCOMPLETE_SCRIPTS)
    # The newest is not the last one added, so the order of saving cannot help.
    bench.database.trials = [newest_complete, *bench.database.trials, newer_incomplete]
    write_trial(bench.runs_dir, make_trial(tmp_path, "20260104-120000-dddddd"))
    bench.restart()
    bench.open()

    assert_last_trial(bench, LATER_ID)


@pytest.mark.parametrize("has_read_error", [False, True])
def test_runs_folder_is_fallback(tmp_path: Path, has_read_error: bool) -> None:
    bench = PageBench(tmp_path)
    write_trial(bench.runs_dir, bench.database.trials.pop())
    write_trial(bench.runs_dir, make_trial(tmp_path, LATER_ID))
    write_trial(bench.runs_dir, make_trial(tmp_path, LAST_ID, INCOMPLETE_SCRIPTS))
    # A trial that was cut off leaves a folder without files.
    (bench.runs_dir / "20260104-120000-dddddd").mkdir()
    if has_read_error:
        bench.database.read_error = database_error("no connection")
    bench.restart()
    bench.open()

    assert_last_trial(bench, LATER_ID)
