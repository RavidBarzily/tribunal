"""R2, W13 and sections 3 and 5 on the page: how the answers are shown."""

import json
import re
from pathlib import Path

import pytest

from answers import (
    ADVOCATES,
    AGENTS,
    BROKEN_JSON,
    JUDGES,
    items_field,
    judge_answer,
    mark,
    valid_answer,
    with_value,
)
from page_fakes import LATER_ID, Scripts, make_trial
from page_helpers import (
    LAST_COMPLETE,
    PageBench,
    fresh_scripts,
    show_trial,
)
from page_text import page_lines, visible_text
from run_helpers import (
    BACKUP_MODEL,
    MAIN_MODEL,
    VERDICT,
    assert_facts_shown,
    case_facts,
    names_agent,
)
from test_run_flow import assert_names_match
from test_screen import COMBINED_WORDS, SAME_VERDICTS, SPLIT_VERDICTS
from tribunal.model_client import ModelReply, ModelUnavailable

SOURCES = ["own", "database", "runs"]
PAGE_KINDS = ["complete", "failed judge"]
FIRST_FACTS = ["F5", "F8"]
REPORTED_MODEL = "gamma-model"
HOSTILE_TEXT = "<script>zzbad()</script><img src=zz onerror=zzbad()> &lt;b&gt;"
HOSTILE_MODEL = "<i>zzmodel</i>"


def verdict_scripts(verdicts: list[str]) -> Scripts:
    return {
        agent: [json.dumps(judge_answer(agent, verdict))]
        for agent, verdict in zip(JUDGES, verdicts, strict=True)
    }


def page_with_verdicts(tmp_path: Path, page_kind: str, verdicts: list[str]) -> str:
    """Return the lines of a page whose COMPLETE trial has these verdicts."""
    scripts = verdict_scripts(verdicts)
    if page_kind == "complete":
        bench = show_trial(tmp_path, "own", scripts)
    else:
        bench = PageBench(tmp_path, fresh_scripts("judge_b"))
        bench.database.trials = [make_trial(tmp_path, LATER_ID, scripts)]
        bench.restart()
        bench.run_one()
    return page_lines(bench.html_pages[-1])


def trial_lines(tmp_path: Path, source: str, scripts: Scripts) -> str:
    """Return the lines of one trial. The source "failed" makes judge B fail."""
    if source == "failed":
        scripts = {**scripts, "judge_b": [BROKEN_JSON] * 3}
        bench = show_trial(tmp_path, "own", scripts)
        return page_lines(bench.html_pages[-1]).split(LAST_COMPLETE)[0]

    bench = show_trial(tmp_path, source, scripts)
    return page_lines(bench.html_pages[-1]).split(LAST_COMPLETE)[1]


def assert_answers_present(lines: str, source: str) -> None:
    """Check which answers are there, so the next checks have something to read."""
    expected = ADVOCATES if source == "failed" else AGENTS
    assert [agent for agent in AGENTS if mark(agent) in lines] == list(expected)


@pytest.mark.parametrize("page_kind", PAGE_KINDS)
@pytest.mark.parametrize("verdicts", [SPLIT_VERDICTS, SAME_VERDICTS])
def test_no_combined_verdict_on_page(
    tmp_path: Path, page_kind: str, verdicts: list[str]
) -> None:
    lines = page_with_verdicts(tmp_path, page_kind, verdicts)
    assert COMBINED_WORDS.findall(lines) == []


@pytest.mark.parametrize("page_kind", PAGE_KINDS)
def test_no_extra_verdict_on_page(tmp_path: Path, page_kind: str) -> None:
    lines = page_with_verdicts(tmp_path, page_kind, SPLIT_VERDICTS)
    shown = re.findall(VERDICT, lines)
    # A fourth, combined verdict would break the 1 to 2 ratio.
    assert shown.count("NOT JUSTIFIED") == 2 * shown.count("JUSTIFIED")
    assert shown != []


@pytest.mark.parametrize("source", [*SOURCES, "failed"])
@pytest.mark.parametrize("lone_judge", JUDGES)
def test_answers_carry_right_name_on_page(
    tmp_path: Path, lone_judge: str, source: str
) -> None:
    verdicts = {judge: "NOT JUSTIFIED" for judge in JUDGES}
    verdicts[lone_judge] = "JUSTIFIED"
    scripts = verdict_scripts(list(verdicts.values()))
    lines = trial_lines(tmp_path, source, scripts)

    assert_answers_present(lines, source)
    assert_names_match(lines, verdicts, "judge_b" if source == "failed" else None)


@pytest.mark.parametrize("source", [*SOURCES, "failed"])
def test_cited_facts_on_page(tmp_path: Path, source: str) -> None:
    scripts: Scripts = {}
    for agent in AGENTS:
        path = (items_field(agent), 0, "facts")
        answer = with_value(valid_answer(agent), path, FIRST_FACTS)
        scripts[agent] = [json.dumps(answer)]
    lines = trial_lines(tmp_path, source, scripts)

    assert_answers_present(lines, source)
    assert_facts_shown(lines, FIRST_FACTS)


@pytest.mark.parametrize("source", [*SOURCES, "failed"])
def test_facts_carry_numbers_on_page(tmp_path: Path, source: str) -> None:
    lines = trial_lines(tmp_path, source, {}).splitlines()
    for number, fact in enumerate(case_facts(), start=1):
        fact_lines = [line for line in lines if fact in line]
        assert fact_lines != []
        for line in fact_lines:
            assert re.findall(r"\bF\d+\b", line) == [f"F{number}"]


@pytest.mark.parametrize("source", SOURCES)
def test_answering_model_on_page(tmp_path: Path, source: str) -> None:
    answer = json.dumps(valid_answer("jon_snow"))
    # The provider can report another name than the one that was requested.
    reply = ModelReply(answer, REPORTED_MODEL, 1, 1, 0.0)
    scripts: Scripts = {"jon_snow": [ModelUnavailable("busy"), reply]}
    lines = trial_lines(tmp_path, source, scripts).splitlines()

    assert all(BACKUP_MODEL not in line for line in lines)
    models = (MAIN_MODEL, REPORTED_MODEL)
    model_lines = [line for line in lines if any(name in line for name in models)]
    for agent in AGENTS:
        is_backup = agent == "jon_snow"
        own_lines = [line for line in model_lines if names_agent(line, agent)]
        assert own_lines != []
        for line in own_lines:
            assert (REPORTED_MODEL if is_backup else MAIN_MODEL) in line
            assert ("backup" in line.lower()) == is_backup


@pytest.mark.parametrize("source", [*SOURCES, "failed"])
def test_model_text_is_not_html(tmp_path: Path, source: str) -> None:
    scripts: Scripts = {}
    for agent in AGENTS:
        answer = with_value(valid_answer(agent), ("doubt",), HOSTILE_TEXT)
        scripts[agent] = [ModelReply(json.dumps(answer), HOSTILE_MODEL, 1, 1, 0.0)]
    if source == "failed":
        scripts["judge_b"] = [BROKEN_JSON] * 3
    bench = show_trial(tmp_path, "own" if source == "failed" else source, scripts)
    html = bench.html_pages[-1]

    for tag in ("<script>zzbad", "<img src=zz", "<i>zzmodel"):
        assert tag not in html
    page = visible_text(html)
    assert HOSTILE_TEXT in page
    assert HOSTILE_MODEL in page
