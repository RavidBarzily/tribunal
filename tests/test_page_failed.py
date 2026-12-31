"""Rules 5, 6 and 16: a failed trial, and the mark of the trial below it."""

from pathlib import Path

import pytest

from answers import ADVOCATES, JUDGES
from page_fakes import Scripts
from page_helpers import PageBench, make_bench, open_in_state
from page_messages import (
    ADVOCATE_FAILED,
    JUDGE_FAILED,
    LAST_COMPLETE,
    SEPARATE,
    SEPARATE_RUNNING,
)
from page_screens import states_of, top_screen
from page_text import page_lines, visible_text
from page_tree import Element, read_page
from tribunal.model_client import ModelUnavailable

NO_ANSWER = [ModelUnavailable("error 503")] * 3


def failed_screen(tmp_path: Path, scripts: Scripts) -> Element:
    bench = PageBench(tmp_path, scripts)
    bench.run_one()
    return top_screen(bench.html_pages[-1])


def model_lines(screen: Element) -> list[str]:
    return [visible_text(line) for line in screen.only("answers").with_tag("li")]


def test_states_after_failed_judge(tmp_path: Path) -> None:
    screen = failed_screen(tmp_path, {"judge_b": NO_ANSWER})
    expected = {agent: "Done" for agent in ADVOCATES}
    expected |= {judge: "Ruling not shown" for judge in JUDGES}
    assert states_of(screen) == expected | {"judge_b": "Failed"}

    assert visible_text(screen.only("notice")) == f"Judge B failed. {JUDGE_FAILED}"
    assert screen.with_class("verdict") + screen.with_class("ruling") == []
    lines = model_lines(screen)
    assert "Judge A answered by alpha-model (main model)" in lines
    assert "Judge B no answer" in lines
    assert "Judge C answered by alpha-model (main model)" in lines


def test_states_after_failed_advocate(tmp_path: Path) -> None:
    scripts: Scripts = {
        "jon_snow": NO_ANSWER,
        "grey_worm": [ModelUnavailable("error 503")],
    }
    screen = failed_screen(tmp_path, scripts)
    expected = {agent: "Argument not shown" for agent in ADVOCATES}
    expected |= {judge: "Not called" for judge in JUDGES}
    assert states_of(screen) == expected | {"jon_snow": "Failed"}

    assert visible_text(screen.only("notice")) == f"Jon Snow failed. {ADVOCATE_FAILED}"
    for class_name in ("verdict", "ruling", "arguments"):
        assert screen.with_class(class_name) == []
    lines = model_lines(screen)
    assert "Daenerys Targaryen answered by alpha-model (main model)" in lines
    assert "Grey Worm answered by beta-model (backup model)" in lines
    assert "Jon Snow no answer" in lines


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("idle", []),
        ("refused", []),
        ("running", [SEPARATE_RUNNING]),
        ("failed judge", [SEPARATE]),
        ("failed advocate", [SEPARATE]),
        ("unexpected error", [SEPARATE]),
        ("missing part", [SEPARATE]),
    ],
)
def test_last_trial_is_marked(tmp_path: Path, state: str, expected: list[str]) -> None:
    bench = make_bench(tmp_path, state)
    page = open_in_state(bench, state)
    html = bench.html_pages[-1]
    headings = read_page(html).with_tag("h1", "h2", "h3")

    marks = [mark for mark in (SEPARATE, SEPARATE_RUNNING) if mark in page]
    assert marks == expected
    num_headings = [visible_text(tag) for tag in headings].count(LAST_COMPLETE)
    assert num_headings == len(expected)
    assert page_lines(html).count(LAST_COMPLETE) == len(expected)
