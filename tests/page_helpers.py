"""One page with its fakes, and the states it can be in."""

import json
import threading
from email.message import Message
from pathlib import Path
from typing import Any

from answers import AGENTS, BROKEN_JSON, mark, valid_answer
from page_fakes import (
    STORED_ID,
    UTC_ID,
    FakeClock,
    FakeDatabase,
    FakeQuota,
    Scripts,
    database_error,
    make_trial,
    write_trial,
)
from page_text import visible_text
from run_helpers import CASE_PATH, PROMPTS_DIR, make_client, run_case, shared_models
from tribunal.run import RunResult

VISITOR = "203.0.113.7"
OTHER_VISITOR = "198.51.100.4"
PROXY = "192.0.2.10"

SOURCES = ["own", "database", "runs"]
PAGE_STATES = [
    "idle",
    "running",
    "refused",
    "failed judge",
    "failed advocate",
    "unexpected error",
]
WAIT_SECONDS = 10


class PageBench:
    """One page with its fakes. Its database holds one COMPLETE trial."""

    def __init__(self, tmp_path: Path, scripts: Scripts | None = None) -> None:
        self.client = make_client(scripts)
        self.clock = FakeClock()
        self.quota = FakeQuota()
        self.database = FakeDatabase()
        self.database.trials = [make_trial(tmp_path, STORED_ID)]
        self.runs_dir = tmp_path / "runs"
        self.runs_dir.mkdir()
        self.case_options: dict[str, Any] = {}
        self.trial_error: Exception | None = None
        self.html_pages: list[str] = []
        self._starts: list[str] = []
        self._tmp_path = tmp_path
        self._gate = threading.Event()
        self._gate.set()
        self.restart()

    @property
    def num_started(self) -> int:
        return len(self._starts)

    def restart(self) -> None:
        """Make a new page, as after a server restart, with the same database."""
        from tribunal.web_page import TribunalPage

        self.page = TribunalPage(
            self._run_trial,
            self.runs_dir,
            self.quota,
            self.database,
            self.clock,
            self.case_options.get("case_path", CASE_PATH),
            self.case_options.get("prompts_dir", PROMPTS_DIR),
        )

    def open(self, refusal: str = "") -> str:
        """Return the visible text of the page, and keep its HTML."""
        self.html_pages.append(self.page.show(refusal))
        return visible_text(self.html_pages[-1])

    def press(self, address: str = VISITOR) -> str:
        return self.press_with({"CF-Connecting-IP": address}, PROXY)

    def press_with(self, headers: dict[str, str], connection_address: str) -> str:
        """Press once, and return the text of the page that follows."""
        message = Message()
        for name, value in headers.items():
            message[name] = value
        return self.open(self.page.press(message, connection_address))

    def hold(self) -> None:
        """Keep the next trial running until finish is called."""
        self._gate.clear()

    def finish(self) -> None:
        self._gate.set()
        if self.page.trial_thread is not None:
            self.page.trial_thread.join(timeout=WAIT_SECONDS)
            assert not self.page.trial_thread.is_alive()

    def run_one(self, address: str = VISITOR) -> str:
        """Press, wait for the end of the trial, and return the page after it."""
        num_before = self.num_started
        self.press(address)
        self.finish()
        assert self.num_started == num_before + 1
        return self.open()

    def _run_trial(self, progress: Any) -> RunResult:
        self._starts.append(threading.current_thread().name)
        assert self._gate.wait(timeout=WAIT_SECONDS)
        if self.trial_error is not None:
            raise self.trial_error
        return run_case(
            self._tmp_path, self.client, progress=progress, **self.case_options
        )


def fresh_mark(agent: str) -> str:
    """Return a word that is only in an answer of fresh_scripts."""
    return mark(agent).replace("zz", "fresh")


def fresh_scripts(failed_agent: str | None = None) -> Scripts:
    """Return answers that differ from every stored trial, and one failing agent."""
    scripts: Scripts = {
        agent: [json.dumps(valid_answer(agent)).replace("zz", "fresh")]
        for agent in AGENTS
    }
    if failed_agent is not None:
        scripts[failed_agent] = [BROKEN_JSON] * 3
    return scripts


def make_bench(tmp_path: Path, trial_end: str) -> PageBench:
    """Return a page whose next trial ends in the named way."""
    failed_agents = {"failed judge": "judge_b", "failed advocate": "jon_snow"}
    bench = PageBench(tmp_path, fresh_scripts(failed_agents.get(trial_end)))
    if trial_end == "missing part":
        models = shared_models()
        del models["judge_b"]
        bench.case_options = {"models": models}
    elif trial_end == "unexpected error":
        bench.trial_error = RuntimeError("a surprise")
    elif trial_end == "failed save":
        bench.database.save_error = database_error("no connection")
    elif trial_end == "crashed save":
        bench.database.save_error = RuntimeError("a surprise")
    return bench


def open_in_state(bench: PageBench, state: str) -> str:
    """Bring the page of make_bench into one of PAGE_STATES, and return its text."""
    if state == "idle":
        return bench.open()
    if state == "refused":
        bench.quota.answer = 0
        return bench.press()
    if state == "running":
        bench.hold()
        page = bench.press()
        bench.finish()
        return page
    return bench.run_one()


def show_stored(bench: PageBench, source: str, trial: Any) -> str:
    """Make this the only trial of the "database" or of "runs", and show it."""
    bench.database.trials = [trial] if source == "database" else []
    if source == "runs":
        write_trial(bench.runs_dir, trial)
    bench.restart()
    return bench.open()


def show_trial(tmp_path: Path, source: str, scripts: Scripts) -> PageBench:
    """Show a trial of this server ("own"), of the "database" or of "runs"."""
    bench = PageBench(tmp_path, scripts)
    if source == "own":
        bench.run_one()
    else:
        show_stored(bench, source, make_trial(tmp_path, UTC_ID, scripts))
    return bench
