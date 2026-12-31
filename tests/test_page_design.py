"""W20, W21, W23, W28 and rules 11 to 13: the design of each trial on the page."""

import json
import re
from pathlib import Path

import pytest

from answers import ADVOCATES, AGENTS, JUDGES, valid_answer, with_value
from page_helpers import PAGE_STATES, SOURCES, make_bench, open_in_state, show_trial
from page_screens import (
    agent_title,
    expected_fields,
    last_screen,
    part_of,
    shown_fields,
    shown_verdicts,
    top_screen,
)
from page_text import page_lines, visible_text
from page_tree import Element, read_page
from run_helpers import case_background, case_facts, case_question
from tribunal.model_client import ModelReply

ORDER = ["question", "when", "agent", "background", "facts", "verdicts", "jump"]
OPEN_LABELS = {"Main principle", "Reason 1", "Reason 2"}
CLOSED_LABELS = {"Strongest objection", "Answer to it", "Doubt"}
OUTSIDE_TAGS = (
    *("script", "link", "iframe", "object", "embed", "img", "image"),
    *("picture", "source", "video", "audio", "base"),
)
ADDRESS_ATTRS = ("href", "xlink:href", "src", "srcset", "action", "formaction")
MARKDOWN = "**stars** # sign | bar - dash `code` [F2]"
MODEL_WITH_BAR = "gamma|**model**"
MOCKUP_NOTES = [
    "Screen 1 of 3",
    "Screen 2 of 3",
    "Screen 3 of 3",
    "Key for this mockup",
    "appears here, below this one",
]


def page_in_state(tmp_path: Path, state: str) -> str:
    """Return the HTML of a page in one of PAGE_STATES."""
    bench = make_bench(tmp_path, state)
    open_in_state(bench, state)
    return bench.html_pages[-1]


def assert_in_order(screen: Element) -> None:
    """Compare the places of the first element of each part."""
    elements = list(screen.walk())
    parts = [screen.with_class(name)[0] for name in [*ORDER, "ruling", "arguments"]]
    places = [elements.index(part) for part in parts]
    assert places == sorted(places)


@pytest.mark.parametrize("source", SOURCES)
def test_order_of_a_trial(tmp_path: Path, source: str) -> None:
    screen = last_screen(show_trial(tmp_path, source, {}).html_pages[-1])
    assert_in_order(screen)
    assert visible_text(screen.only("question")) == case_question()
    assert visible_text(screen.only("background")) == case_background()

    facts = [visible_text(fact) for fact in screen.only("facts").with_tag("li")]
    numbered = enumerate(case_facts(), start=1)
    assert facts == [f"F{number} {fact}" for number, fact in numbered]
    headings = [visible_text(heading) for heading in screen.with_tag("h2", "h3", "h4")]
    for heading in ("Case background", "Verdicts", "Arguments", "Judges"):
        assert heading in headings


@pytest.mark.parametrize("state", ["failed judge", "running"])
def test_order_below_another_trial(tmp_path: Path, state: str) -> None:
    assert_in_order(last_screen(page_in_state(tmp_path, state)))


def test_verdicts_share_one_row(tmp_path: Path) -> None:
    html = page_in_state(tmp_path, "idle")
    row = last_screen(html).only("verdicts")
    expected = [(agent_title(judge), "JUSTIFIED") for judge in JUDGES]
    assert shown_verdicts(row) == expected

    styles = "".join(page_style(html))
    assert re.search(r"\.verdicts\s*\{[^}]*display:\s*(?:grid|flex)", styles)


@pytest.mark.parametrize("source", SOURCES)
def test_open_and_closed_parts(tmp_path: Path, source: str) -> None:
    screen = last_screen(show_trial(tmp_path, source, {}).html_pages[-1])
    for judge in JUDGES:
        labels = part_of(screen, judge).with_tag("dt")
        shown = {visible_text(label): label.is_closed() for label in labels}
        assert {label for label in shown if not shown[label]} == OPEN_LABELS
        assert {label for label in shown if shown[label]} == CLOSED_LABELS
        more = part_of(screen, judge).only("more")
        assert visible_text(more).startswith("Objection, answer and doubt")

    for agent in ADVOCATES:
        labels = part_of(screen, agent).with_tag("dt")
        assert len(labels) == 8
        assert all(label.is_closed() for label in labels)


def test_arguments_of_failed_trial_are_closed(tmp_path: Path) -> None:
    screen = top_screen(page_in_state(tmp_path, "failed judge"))
    for agent in ADVOCATES:
        labels = part_of(screen, agent).with_tag("dt")
        assert len(labels) == 8
        assert all(label.is_closed() for label in labels)


@pytest.mark.parametrize("state", PAGE_STATES)
def test_no_protocol_markup(tmp_path: Path, state: str) -> None:
    lines = page_lines(page_in_state(tmp_path, state)).splitlines()
    markup = [line for line in lines if re.match(r"\s*(?:#|\||- |---)", line)]
    assert markup == []
    assert [line for line in lines if "|" in line] == []


@pytest.mark.parametrize("source", SOURCES)
def test_model_markdown_stays_visible(tmp_path: Path, source: str) -> None:
    answers = {
        agent: with_value(valid_answer(agent), ("doubt",), MARKDOWN) for agent in AGENTS
    }
    scripts = {
        agent: [ModelReply(json.dumps(answer), MODEL_WITH_BAR, 1, 1, 0.0)]
        for agent, answer in answers.items()
    }
    screen = last_screen(show_trial(tmp_path, source, scripts).html_pages[-1])

    for agent, answer in answers.items():
        assert shown_fields(screen, agent) == expected_fields(agent, answer)
        model_line = visible_text(part_of(screen, agent).only("model"))
        assert model_line == f"Answered by {MODEL_WITH_BAR} (main model)"


def page_style(html: str) -> list[str]:
    """Return the CSS of the page, from style elements and style attributes."""
    page = read_page(html)
    texts = [str(child) for tag in page.with_tag("style") for child in tag.children]
    return texts + [element.attrs.get("style", "") for element in page.walk()]


@pytest.mark.parametrize("state", PAGE_STATES)
def test_no_script_and_no_outside_address(tmp_path: Path, state: str) -> None:
    html = page_in_state(tmp_path, state)
    page = read_page(html)
    assert page.with_tag(*OUTSIDE_TAGS) == []

    for element in page.walk():
        assert [name for name in element.attrs if name.startswith("on")] == []
        addresses = [element.attrs.get(name, "#") for name in ADDRESS_ATTRS]
        assert [text for text in addresses if text != "/" and text[:1] != "#"] == []
    for style in page_style(html):
        assert "@import" not in style
        assert re.search(r"url\(\s*['\"]?(?!#)[^'\"\s]", style) is None


@pytest.mark.parametrize("state", PAGE_STATES)
def test_pictures_are_inline_svg(tmp_path: Path, state: str) -> None:
    page = read_page(page_in_state(tmp_path, state))
    ids = page.with_id()
    uses = page.with_tag("use")
    missing = [use for use in uses if use.attrs["href"].removeprefix("#") not in ids]
    assert missing == []

    figures = page.with_class("agent")
    assert len(figures) >= len(AGENTS)
    assert [figure for figure in figures if figure.with_tag("svg") == []] == []


@pytest.mark.parametrize("state", PAGE_STATES)
def test_mockup_notes_are_absent(tmp_path: Path, state: str) -> None:
    html = page_in_state(tmp_path, state)
    text = visible_text(html)
    assert [note for note in MOCKUP_NOTES if note in text] == []
    assert read_page(html).with_class("sheet-label") == []
