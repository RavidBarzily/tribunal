"""W1, W4 and W5: what starts a trial, and when a new one can start."""

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from answers import AGENTS
from page_fakes import STORED_ID
from page_helpers import OTHER_VISITOR, VISITOR, PageBench, fresh_mark, make_bench
from page_messages import BUSY, RUNNING, TRIAL_FAILED
from page_screens import last_date, trial_date

FORM_TAG = '<form method="post" action="/">'
TRIAL_ENDS = [
    "complete",
    "failed judge",
    "failed advocate",
    "missing part",
    "unexpected error",
    "failed save",
    "crashed save",
]


def test_one_press_starts_one_trial(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.press()
    bench.finish()

    assert bench.num_started == 1
    assert len(bench.client.calls) == len(AGENTS)


def test_press_does_not_wait(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.hold()
    page = bench.press()

    assert RUNNING in page
    assert bench.client.calls == []
    bench.finish()
    assert len(bench.client.calls) == len(AGENTS)


def test_opening_starts_nothing(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    for _ in range(3):
        bench.open()
    bench.finish()

    assert bench.num_started == 0
    assert bench.quota.num_reads == 0


def test_page_has_one_button_and_no_input(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    html = bench.page.show()

    assert html.count("<button") == 1
    assert html.count(FORM_TAG) == 1
    form = html.split(FORM_TAG)[1].split("</form>")[0]
    assert "<button" in form
    assert "<input" not in html


def test_second_press_while_running(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.hold()
    bench.press()
    page = bench.press(OTHER_VISITOR)
    bench.finish()

    assert BUSY in page
    assert bench.num_started == 1


def test_presses_at_same_moment(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    meeting = threading.Barrier(2)

    def wait_for_other() -> None:
        # Code that lets only one press get this far breaks the barrier.
        try:
            meeting.wait(timeout=0.5)
        except threading.BrokenBarrierError:
            return

    bench.quota.before_read = wait_for_other
    bench.hold()
    with ThreadPoolExecutor(max_workers=2) as executor:
        pages = list(executor.map(bench.press, [VISITOR, OTHER_VISITOR]))
    bench.finish()

    assert [BUSY in page for page in pages].count(True) == 1
    assert bench.num_started == 1
    assert len(bench.client.calls) == len(AGENTS)


@pytest.mark.parametrize("trial_end", TRIAL_ENDS)
def test_new_trial_after_any_end(tmp_path: Path, trial_end: str) -> None:
    bench = make_bench(tmp_path, trial_end)
    bench.run_one()

    bench.case_options = {}
    bench.trial_error = None
    bench.database.save_error = None
    page = bench.run_one()

    newest = bench.database.trials[-1]
    assert newest.run_id != STORED_ID
    assert newest.status == "COMPLETE"
    assert last_date(bench.html_pages[-1]) == trial_date(newest.run_id)
    # Both trials can start in the same minute, so the answers are compared too.
    for agent in AGENTS:
        assert (fresh_mark(agent) in page) == (fresh_mark(agent) in newest.protocol)


def test_unexpected_error_is_shown(tmp_path: Path) -> None:
    bench = make_bench(tmp_path, "unexpected error")
    assert TRIAL_FAILED not in bench.open()
    assert TRIAL_FAILED in bench.run_one()
