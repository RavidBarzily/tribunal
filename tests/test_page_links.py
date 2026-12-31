"""W22 and rule 14: links to the facts and to the parts of a trial."""

import json
import re
from pathlib import Path

import pytest

from answers import (
    ADVOCATE_TEXTS,
    AGENTS,
    JUDGE_TEXTS,
    JUDGES,
    valid_answer,
    with_value,
)
from page_fakes import Scripts
from page_helpers import (
    PAGE_STATES,
    SOURCES,
    make_bench,
    open_in_state,
    show_trial,
)
from page_screens import agent_title, last_screen, part_of, screens
from page_text import visible_text
from page_tree import Element, read_page
from run_helpers import case_facts

SENTENCE = "zz As F2 and (F8) show, F99 and F12 do not."
FACT_LINKS = ["F2", "F8"]


def answer_parts(screen: Element) -> list[Element]:
    """Return the parts that hold answers. A failed trial can lack both."""
    return [*screen.with_class("ruling"), *screen.with_class("arguments")]


def link_target(screen: Element, link: Element) -> Element:
    """Return what the link leads to, which must be in the same trial."""
    assert link.attrs["href"].startswith("#")
    return screen.with_id()[link.attrs["href"][1:]]


def sentence_scripts() -> Scripts:
    """Put the sentence in every text of every answer."""
    scripts: Scripts = {}
    for agent in AGENTS:
        paths = JUDGE_TEXTS if agent in JUDGES else ADVOCATE_TEXTS
        answer = valid_answer(agent)
        for path in paths:
            if path != ("verdict",):
                answer = with_value(answer, path, SENTENCE)
        scripts[agent] = [json.dumps(answer)]
    return scripts


def sentences(screen: Element) -> list[Element]:
    return [
        text
        for agent in AGENTS
        for text in part_of(screen, agent).with_tag("dd")
        if SENTENCE in visible_text(text)
    ]


@pytest.mark.parametrize("state", ["idle", "running", "failed judge"])
def test_cited_facts_link_to_same_trial(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    open_in_state(bench, state)
    facts = {f"F{idx}": fact for idx, fact in enumerate(case_facts(), start=1)}

    num_links = 0
    for screen in screens(bench.html_pages[-1]):
        links = [link for part in answer_parts(screen) for link in part.with_tag("a")]
        num_links += len(links)
        for link in links:
            fact_id = visible_text(link)
            expected = f"{fact_id} {facts[fact_id]}"
            assert visible_text(link_target(screen, link)) == expected
        for cites in screen.with_class("cites"):
            cited = re.findall(r"F\d+", visible_text(cites))
            assert cited != []
            assert [visible_text(link) for link in cites.with_tag("a")] == cited

    # Each judge cites 2 facts here, and each advocate cites 3.
    assert num_links == {"idle": 18, "running": 18, "failed judge": 30}[state]


@pytest.mark.parametrize("source", SOURCES)
def test_fact_in_sentence_is_link(tmp_path: Path, source: str) -> None:
    bench = show_trial(tmp_path, source, sentence_scripts())
    screen = last_screen(bench.html_pages[-1])
    shown = sentences(screen)

    assert len(shown) == 4 * len(ADVOCATE_TEXTS) + 3 * (len(JUDGE_TEXTS) - 1)
    for text in shown:
        links = [visible_text(link) for link in text.with_tag("a")]
        # A point or a reason also has the facts it cites, after the sentence.
        assert links[:2] == FACT_LINKS
        assert len(links) - 2 == len(text.with_class("cites"))


@pytest.mark.parametrize("source", SOURCES)
def test_unknown_fact_is_text(tmp_path: Path, source: str) -> None:
    bench = show_trial(tmp_path, source, sentence_scripts())
    screen = last_screen(bench.html_pages[-1])
    assert "F99 and F12 do not" in visible_text(screen)

    known = {f"F{number}" for number in range(1, len(case_facts()) + 1)}
    links = [link for part in answer_parts(screen) for link in part.with_tag("a")]
    assert links != []
    assert {visible_text(link) for link in links} <= known


@pytest.mark.parametrize("state", ["idle", "running", "failed judge"])
def test_jump_links(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    open_in_state(bench, state)
    screen = last_screen(bench.html_pages[-1])
    targets = {
        visible_text(link): visible_text(link_target(screen, link))
        for link in screen.only("jump").with_tag("a")
    }

    assert [*targets] == ["Ruling A", "Ruling B", "Ruling C", "Arguments", "Facts"]
    for judge, name in zip(JUDGES, ["Ruling A", "Ruling B", "Ruling C"], strict=True):
        assert targets[name].startswith(f"Ruling of {agent_title(judge)}")
    assert targets["Arguments"].startswith("Arguments")
    assert case_facts()[0] in targets["Facts"]


@pytest.mark.parametrize("state", PAGE_STATES)
def test_ids_are_unique(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    open_in_state(bench, state)
    elements = read_page(bench.html_pages[-1]).walk()
    ids = [element.attrs["id"] for element in elements if "id" in element.attrs]
    assert ids != []
    assert len(ids) == len(set(ids))
