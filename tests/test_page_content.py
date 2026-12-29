"""W2, W3 and W16: what the page shows in each state."""

import json
import re
from pathlib import Path

import pytest

from answers import (
    ADVOCATES,
    AGENTS,
    JUDGES,
    advocate_answer,
    answer_texts,
    judge_answer,
    mark,
)
from page_fakes import STORED_ID, make_trial
from page_helpers import (
    LAST_COMPLETE,
    RUNNING,
    SEPARATE,
    TRIAL_FAILED,
    PageBench,
    fresh_mark,
    fresh_scripts,
    make_bench,
    show_trial,
)
from page_text import page_lines
from run_helpers import VERDICT, case_background, case_facts, flat
from test_charge_sheet import write_case
from test_screen import assert_background_shown, assert_only_failure_named, positions

RELOAD_TAG = '<meta http-equiv="refresh" content="10; url=/">'
PAGE_STATES = [
    "idle",
    "running",
    "refused",
    "failed judge",
    "failed advocate",
    "unexpected error",
]


def fresh_agents(page: str) -> list[str]:
    """Return the agents whose answer in the newest trial is on the page."""
    return [agent for agent in AGENTS if fresh_mark(agent) in page]


def failed_part(bench: PageBench) -> str:
    """Return the lines above the last COMPLETE trial."""
    return page_lines(bench.html_pages[-1]).split(LAST_COMPLETE)[0]


@pytest.mark.parametrize("state", PAGE_STATES)
def test_complete_trial_always_shown(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    if state == "idle":
        page = bench.open()
    elif state == "running":
        bench.hold()
        page = bench.press()
        bench.finish()
    elif state == "refused":
        bench.quota.answer = 0
        page = bench.press()
    else:
        page = bench.run_one()

    assert LAST_COMPLETE + STORED_ID in page
    complete_part = page.split(LAST_COMPLETE)[1]
    assert [agent for agent in AGENTS if mark(agent) not in complete_part] == []


@pytest.mark.parametrize("source", ["own", "database", "runs"])
def test_complete_trial_in_order(tmp_path: Path, source: str) -> None:
    bench = show_trial(tmp_path, source, {})
    page = flat(page_lines(bench.html_pages[-1])).split(LAST_COMPLETE)[1]
    reasons: list[str] = []
    for agent in JUDGES:
        reasons.extend(item["reason"] for item in judge_answer(agent)["reasons"])
    arguments: list[str] = []
    for agent in ADVOCATES:
        arguments.extend(answer_texts(advocate_answer(agent)))
    # Fact IDs are left out, because they also appear in the background.
    arguments = [text for text in arguments if text.startswith("zz")]

    background_places = positions(page, [case_background(), *case_facts()])
    verdict_places = [match.start() for match in re.finditer(VERDICT, page)]
    reason_places = positions(page, reasons)
    assert len(verdict_places) >= 3
    assert max(background_places) < verdict_places[0]
    assert verdict_places[2] < min(reason_places)
    assert max(reason_places) < min(positions(page, arguments))


def test_own_trial_becomes_the_last(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    later_trial = make_trial(tmp_path, "20991231-235959-ffffff")
    bench.database.trials.append(later_trial)
    bench.restart()
    assert LAST_COMPLETE + later_trial.run_id in bench.open()

    page = bench.run_one()
    assert LAST_COMPLETE + bench.database.trials[-1].run_id in page
    assert later_trial.run_id not in page


def test_failed_judge_page(tmp_path: Path) -> None:
    bench = make_bench(tmp_path, "failed judge")
    old_verdicts = re.findall(VERDICT, bench.open())
    page = bench.run_one()
    top_lines = failed_part(bench)

    assert "INCOMPLETE" in top_lines
    assert_background_shown(flat(top_lines))
    assert_only_failure_named(top_lines, "judge_b")
    for agent in ADVOCATES:
        answer = json.loads(str(fresh_scripts()[agent][0]))
        positions(flat(top_lines), answer_texts(answer))
    assert fresh_agents(page) == list(ADVOCATES)
    assert re.search(VERDICT, top_lines) is None
    assert re.findall(VERDICT, page) == old_verdicts


def test_failed_advocate_page(tmp_path: Path) -> None:
    bench = make_bench(tmp_path, "failed advocate")
    page = bench.run_one()
    top_lines = failed_part(bench)

    assert "INCOMPLETE" in top_lines
    assert_background_shown(flat(top_lines))
    assert_only_failure_named(top_lines, "jon_snow")
    assert fresh_agents(page) == []


def test_missing_part_is_named(tmp_path: Path) -> None:
    bench = make_bench(tmp_path, "missing part")
    assert "config: judge_b" in bench.run_one()

    case_path = write_case(tmp_path, ["question"], is_blank=False)
    bench.case_options = {"case_path": case_path}
    assert "The charge sheet is missing: question" in bench.run_one()
    assert bench.client.calls == []


@pytest.mark.parametrize(
    ("trial_end", "text"),
    [("failed judge", "INCOMPLETE"), ("unexpected error", TRIAL_FAILED)],
)
def test_failed_trial_comes_first(tmp_path: Path, trial_end: str, text: str) -> None:
    page = make_bench(tmp_path, trial_end).run_one()
    assert SEPARATE in page
    assert page.index(text) < page.index(LAST_COMPLETE)


@pytest.mark.parametrize("event", ["next trial", "restart"])
def test_failed_trial_disappears(tmp_path: Path, event: str) -> None:
    bench = make_bench(tmp_path, "failed judge")
    assert "INCOMPLETE" in bench.run_one()
    if event == "next trial":
        bench.hold()
        page = bench.press()
        bench.finish()
    else:
        bench.restart()
        page = bench.open()

    assert "INCOMPLETE" not in page
    assert fresh_agents(page) == []
    assert LAST_COMPLETE + STORED_ID in page


def test_running_page_reloads(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.hold()
    bench.press()
    page = bench.open()
    bench.finish()

    assert RUNNING in page
    assert RELOAD_TAG in bench.html_pages[-1]


def test_idle_page_does_not_reload(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    for page in (bench.open(), bench.run_one()):
        assert RUNNING not in page
        assert 'http-equiv="refresh"' not in bench.html_pages[-1]
