"""The public page: starts trials, and remembers what to show."""

import logging
import threading
from collections.abc import Callable
from dataclasses import replace
from email.message import Message
from pathlib import Path

from tribunal.charge_sheet import ChargeSheetError
from tribunal.page_html import TRIAL_FAILED, PageState, build_page
from tribunal.press_checks import PressChecks, Refusal
from tribunal.run import RunResult, SetupError
from tribunal.secret_text import clean_text
from tribunal.trial_store import (
    COMPLETE,
    StoredTrial,
    TrialDatabase,
    newest_complete_run,
    read_trial,
)

logger = logging.getLogger(__name__)


class TribunalPage:
    def __init__(
        self,
        run_trial: Callable[[], RunResult],
        runs_dir: Path,
        read_quota: Callable[[], int],
        database: TrialDatabase,
        clock: Callable[[], float],
    ) -> None:
        self.trial_thread: threading.Thread | None = None
        self._run_trial = run_trial
        self._database = database
        self._checks = PressChecks(read_quota, clock)
        # Only a press takes this lock, so a slow quota check blocks no reader.
        self._press_lock = threading.Lock()
        self._state = load_state(database, runs_dir)

    @property
    def trial_counts(self) -> dict[str, int]:
        return self._checks.trial_counts

    def show(self, refusal: str = "") -> str:
        """Return the HTML of the page. This never starts a trial."""
        return build_page(self._state, refusal)

    def press(self, headers: Message, connection_address: str) -> str:
        """Start a trial and return "", or return the code of the refusal."""
        with self._press_lock:
            is_running = self._state.is_running
            refusal = self._checks.check(headers, connection_address, is_running)
            if refusal is Refusal.NONE:
                self._state = replace(self._state, is_running=True, failure="")
                self.trial_thread = threading.Thread(target=self._finish_trial)
                self.trial_thread.start()
        return refusal

    def _finish_trial(self) -> None:
        """Run one trial. Any error ends it, so that a new one can start."""
        try:
            result = self._run_trial()
            trial = read_trial(result.run_dir, result.status)
        except (ChargeSheetError, SetupError) as error:
            log_failure("Starting the trial", error)
            self._end_trial(failure=str(error), is_failure_saved=True)
        except Exception as error:
            log_failure("The trial", error)
            self._end_trial(failure=TRIAL_FAILED, is_failure_saved=True)
        else:
            self._keep_result(result, trial)

    def _keep_result(self, result: RunResult, trial: StoredTrial) -> None:
        is_saved = self._save(trial)
        if result.status == COMPLETE:
            self._end_trial(
                complete=trial, is_complete_saved=is_saved, is_database_readable=True
            )
        else:
            self._end_trial(failure=result.screen, is_failure_saved=is_saved)

    def _save(self, trial: StoredTrial) -> bool:
        try:
            self._database.save(trial)
        # Any error is caught, because the finished trial must still be shown.
        except Exception as error:
            log_failure(f"Saving trial {trial.run_id}", error)
            return False
        return True

    def _end_trial(self, **changes: str | bool | StoredTrial) -> None:
        """Show the result and allow a new trial, in one step."""
        self._state = replace(self._state, is_running=False, **changes)


def load_state(database: TrialDatabase, runs_dir: Path) -> PageState:
    """Find the last COMPLETE trial in the database, or else in the folder."""
    is_readable = True
    trial = None
    try:
        trial = database.newest_complete()
    # Any error is caught, because the page must still show a trial.
    except Exception as error:
        log_failure("Reading the database", error)
        is_readable = False

    if trial is None:
        trial = newest_complete_run(runs_dir)
    return PageState(complete=trial, is_database_readable=is_readable)


def log_failure(step: str, error: Exception) -> None:
    logger.error(
        "%s failed: %s: %s", step, type(error).__name__, clean_text(str(error))
    )
