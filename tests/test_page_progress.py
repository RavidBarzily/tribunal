"""W24, W25 and rule 15: what the page shows of each agent while a trial runs."""

import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from answers import ADVOCATES, AGENTS, BROKEN_JSON, JUDGES
from fake_client import Step
from page_helpers import PageBench, fresh_mark, fresh_scripts
from page_messages import RUNNING_STEPS
from page_screens import states_of, top_screen
from page_text import visible_text
from page_tree import Element
from run_helpers import VERDICT
from tribunal.model_client import ModelUnavailable

WAIT_SECONDS = 5
FAILING_SCRIPTS: list[list[Step]] = [
    [BROKEN_JSON] * 3,
    [ModelUnavailable("error 503")] * 3,
    # An unexpected error ends the agent at once, without a retry.
    [RuntimeError("a surprise")],
]


@contextmanager
def running_trial(bench: PageBench) -> Iterator[None]:
    """Start a trial with held calls, and always let it end."""
    bench.press()
    try:
        yield
    finally:
        bench.client.release_all()
        bench.finish()


def states(advocates: str, judges: str, **others: str) -> dict[str, str]:
    """Return one state per group, except for the named agents."""
    expected = {agent: advocates for agent in ADVOCATES}
    return expected | {agent: judges for agent in JUDGES} | others


def curr_screen(bench: PageBench) -> Element:
    bench.open()
    return top_screen(bench.html_pages[-1])


def wait_for_states(bench: PageBench, expected: dict[str, str]) -> Element:
    """Reload until the other agents have ended their calls."""
    end_time = time.monotonic() + WAIT_SECONDS
    screen = curr_screen(bench)
    while states_of(screen) != expected and time.monotonic() < end_time:
        time.sleep(0.01)
        screen = curr_screen(bench)
    assert states_of(screen) == expected
    return screen


def test_all_wait_before_first_call(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.hold()
    with running_trial(bench):
        screen = curr_screen(bench)
        assert states_of(screen) == states("Waiting", "Waiting")
        assert RUNNING_STEPS in visible_text(screen)


@pytest.mark.parametrize("step", [BROKEN_JSON, ModelUnavailable("error 503")])
@pytest.mark.parametrize("call_number", [1, 2, 3])
@pytest.mark.parametrize("agent", ["jon_snow", "judge_b"])
def test_working_during_retry(
    tmp_path: Path, agent: str, call_number: int, step: Step
) -> None:
    bench = PageBench(tmp_path, {agent: [step] * 2})
    bench.client.hold(agent, call_number)
    with running_trial(bench):
        bench.client.wait_until_held(agent, call_number)
        assert states_of(curr_screen(bench))[agent] == "Working"


def test_done_after_valid_answer(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.client.hold("jon_snow")
    with running_trial(bench):
        wait_for_states(bench, states("Done", "Waiting", jon_snow="Working"))


def test_judge_states(tmp_path: Path) -> None:
    bench = PageBench(tmp_path, {"judge_a": [BROKEN_JSON] * 3})
    bench.client.hold("judge_b")
    with running_trial(bench):
        expected = states("Done", "Done", judge_a="Failed", judge_b="Working")
        wait_for_states(bench, expected)


@pytest.mark.parametrize("steps", FAILING_SCRIPTS)
def test_judges_wait_after_failed_advocate(tmp_path: Path, steps: list[Step]) -> None:
    bench = PageBench(tmp_path, {"jon_snow": steps})
    bench.client.hold("grey_worm")
    with running_trial(bench):
        expected = states("Done", "Waiting", jon_snow="Failed", grey_worm="Working")
        wait_for_states(bench, expected)


def test_done_agent_names_model(tmp_path: Path) -> None:
    bench = PageBench(tmp_path, {"grey_worm": [ModelUnavailable("error 503")]})
    bench.client.hold("jon_snow")
    with running_trial(bench):
        expected = states("Done", "Waiting", jon_snow="Working")
        screen = wait_for_states(bench, expected)

    lines = [visible_text(line) for line in screen.only("answers").with_tag("li")]
    assert lines == [
        "Daenerys Targaryen answered by alpha-model (main model)",
        "Grey Worm answered by beta-model (backup model)",
        "Tyrion Lannister answered by alpha-model (main model)",
    ]


def test_no_answer_while_running(tmp_path: Path) -> None:
    bench = PageBench(tmp_path, fresh_scripts())
    bench.open()
    old_verdicts = re.findall(VERDICT, bench.html_pages[-1])
    bench.client.hold("judge_c")
    with running_trial(bench):
        expected = states("Done", "Done", judge_c="Working")
        screen = wait_for_states(bench, expected)

    for class_name in ("verdict", "ruling", "arguments"):
        assert screen.with_class(class_name) == []
    # The HTML is searched too, because a closed part also holds its text.
    for html in bench.html_pages[1:]:
        assert [agent for agent in AGENTS if fresh_mark(agent) in html] == []
        assert re.findall(VERDICT, html) == old_verdicts
