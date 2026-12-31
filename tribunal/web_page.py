"""The public page: starts trials, and remembers what to show."""

import threading
from collections.abc import Callable
from dataclasses import replace
from email.message import Message
from pathlib import Path

from tribunal.charge_sheet import ChargeSheetError
from tribunal.last_trial import LastTrial, find_last_trial, log_failure
from tribunal.page_html import (
    TRIAL_FAILED,
    PageState,
    build_page,
    refusal_messages,
)
from tribunal.page_labels import load_labels
from tribunal.press_checks import PressChecks, Refusal
from tribunal.progress import TrialProgress
from tribunal.run import RunResult, SetupError
from tribunal.trial_store import COMPLETE, StoredTrial, TrialDatabase, read_trial
from tribunal.trial_view import TrialView, view_of_run


class TribunalPage:
    def __init__(
        self,
        run_trial: Callable[[TrialProgress], RunResult],
        runs_dir: Path,
        read_quota: Callable[[], int],
        database: TrialDatabase,
        clock: Callable[[], float],
        case_path: Path,
        prompts_dir: Path,
    ) -> None:
        self.trial_thread: threading.Thread | None = None
        self._run_trial = run_trial
        self._database = database
        self._checks = PressChecks(read_quota, clock)
        # Only a press takes this lock, so a slow quota check blocks no reader.
        self._press_lock = threading.Lock()
        self._labels = load_labels(case_path, prompts_dir)
        self._state = PageState(find_last_trial(database, runs_dir))

    @property
    def trial_counts(self) -> dict[str, int]:
        return self._checks.trial_counts

    def show(self, refusal: str = "") -> str:
        """Return the HTML of the page. This never starts a trial."""
        return build_page(self._state, self._labels, refusal_messages(refusal))

    def press(self, headers: Message, connection_address: str) -> str:
        """Start a trial and return "", or return the code of the refusal."""
        with self._press_lock:
            is_running = self._state.is_running
            refusal = self._checks.check(headers, connection_address, is_running)
            if refusal is Refusal.NONE:
                progress = TrialProgress()
                self._state = PageState(self._state.last, progress)
                self.trial_thread = threading.Thread(
                    target=self._finish_trial, args=(progress,)
                )
                self.trial_thread.start()
        return refusal

    def _finish_trial(self, progress: TrialProgress) -> None:
        """Run one trial. Any error ends it, so that a new one can start."""
        try:
            result = self._run_trial(progress)
            trial = read_trial(result.run_dir, result.status)
            view = view_of_run(result.case_run)
        except (ChargeSheetError, SetupError) as error:
            log_failure("Starting the trial", error)
            self._end_trial(failure=str(error))
        except Exception as error:
            log_failure("The trial", error)
            self._end_trial(failure=TRIAL_FAILED)
        else:
            self._keep_result(view, trial)

    def _keep_result(self, view: TrialView, trial: StoredTrial) -> None:
        is_saved = self._save(trial)
        if trial.status == COMPLETE:
            self._end_trial(last=LastTrial(view, is_saved=is_saved))
        else:
            self._end_trial(failed_trial=view, is_failure_saved=is_saved)

    def _save(self, trial: StoredTrial) -> bool:
        try:
            self._database.save(trial)
        # Any error is caught, because the finished trial must still be shown.
        except Exception as error:
            log_failure(f"Saving trial {trial.run_id}", error)
            return False
        return True

    def _end_trial(self, **changes: str | bool | TrialView | LastTrial) -> None:
        """Show the result and allow a new trial, in one step."""
        self._state = replace(self._state, progress=None, **changes)
