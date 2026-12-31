"""W19 and rule 5: the labels come from the project files, also when one is missing."""

import shutil
from pathlib import Path

import pytest

from fake_client import prompt_path
from page_fakes import STORED_ID
from page_helpers import PageBench, make_bench, open_in_state
from page_screens import agent_title, figure_of, last_date, screens, trial_date
from page_text import visible_text
from page_tree import Element
from run_helpers import CASE_PATH, PROMPTS_DIR, case_question
from test_charge_sheet import write_case

SIDES = {
    "daenerys_targaryen": "Prosecution",
    "grey_worm": "Prosecution",
    "jon_snow": "Defense",
    "tyrion_lannister": "Defense",
}
PRINCIPLES = {
    "judge_a": "Duty and Right based on Kant",
    "judge_b": "Harm and Liberty based on Mill",
    "judge_c": "Power and Responsibility based on Arendt",
}
OTHER_QUESTION = "Was the bridge worth it?"


def assert_labels(screen: Element, labels: dict[str, str]) -> None:
    for agent, label in labels.items():
        text = visible_text(figure_of(screen, agent))
        assert text.startswith(f"{agent_title(agent)} {label}")


def change_prompt(prompts_dir: Path, agent: str, old: str, new: str) -> None:
    path = prompt_path(prompts_dir, agent)
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.mark.parametrize("state", ["idle", "running", "failed judge"])
def test_question_and_labels(tmp_path: Path, state: str) -> None:
    bench = make_bench(tmp_path, state)
    open_in_state(bench, state)

    shown = screens(bench.html_pages[-1])
    assert len(shown) == (1 if state == "idle" else 2)
    for screen in shown:
        assert visible_text(screen.only("question")) == case_question()
        assert_labels(screen, SIDES | PRINCIPLES)


def test_labels_come_from_files(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    prompts_dir = tmp_path / "prompts"
    shutil.copytree(PROMPTS_DIR, prompts_dir)
    change_prompt(prompts_dir, "grey_worm", "side: prosecution", "side: defense")
    change_prompt(prompts_dir, "jon_snow", "side: defense", "side: prosecution")
    change_prompt(prompts_dir, "judge_a", "Duty and Right", "Truth and Care")
    change_prompt(prompts_dir, "judge_a", "based on Kant", "based on Weil")
    case_path = tmp_path / "charge_sheet.md"
    case_text = CASE_PATH.read_text(encoding="utf-8")
    changed_case = case_text.replace(case_question(), OTHER_QUESTION)
    case_path.write_text(changed_case, encoding="utf-8")

    bench.case_options = {"case_path": case_path, "prompts_dir": prompts_dir}
    bench.restart()
    bench.open()
    [screen] = screens(bench.html_pages[-1])

    assert visible_text(screen.only("question")) == OTHER_QUESTION
    changed_labels = {
        "grey_worm": "Defense",
        "jon_snow": "Prosecution",
        "judge_a": "Truth and Care based on Weil",
    }
    assert_labels(screen, SIDES | PRINCIPLES | changed_labels)


@pytest.mark.parametrize("part", ["question", "prompt"])
def test_page_opens_with_missing_part(tmp_path: Path, part: str) -> None:
    bench = PageBench(tmp_path)
    if part == "question":
        case_path = write_case(tmp_path, ["question"], is_blank=False)
        bench.case_options = {"case_path": case_path}
        expected = "The charge sheet is missing: question"
    else:
        file_name = prompt_path(PROMPTS_DIR, "judge_b").name
        prompts_dir = tmp_path / "prompts"
        ignored = shutil.ignore_patterns(file_name)
        shutil.copytree(PROMPTS_DIR, prompts_dir, ignore=ignored)
        bench.case_options = {"prompts_dir": prompts_dir}
        expected = "prompt: judge_b"
    bench.restart()

    bench.open()
    assert last_date(bench.html_pages[-1]) == trial_date(STORED_ID)
    assert expected in bench.run_one()
    assert last_date(bench.html_pages[-1]) == trial_date(STORED_ID)
    assert bench.client.calls == []
