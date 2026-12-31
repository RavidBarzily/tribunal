"""Finds the last COMPLETE trial that can be shown reliably."""

import logging
from dataclasses import dataclass
from itertools import chain
from pathlib import Path

from tribunal.protocol_reader import UnreliableTrial, read_view
from tribunal.secret_text import clean_text
from tribunal.trial_store import StoredTrial, TrialDatabase, complete_runs
from tribunal.trial_view import TrialView

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LastTrial:
    """The trial, if there is one, and what the page must say about it."""

    view: TrialView | None
    is_newest_reliable: bool = True
    is_database_readable: bool = True
    is_saved: bool = True


def find_last_trial(database: TrialDatabase, runs_dir: Path) -> LastTrial:
    """Look in the database first, and then in the folder, from new to old."""
    is_readable = True
    stored: list[StoredTrial] = []
    try:
        newest = database.newest_complete()
        stored = [] if newest is None else [newest]
    # Any error is caught, because the page must still show a trial.
    except Exception as error:
        log_failure("Reading the database", error)
        is_readable = False

    is_newest_reliable = True
    for trial in chain(stored, complete_runs(runs_dir)):
        try:
            return LastTrial(read_view(trial), is_newest_reliable, is_readable)
        except UnreliableTrial as error:
            log_failure(f"Reading trial {trial.run_id}", error)
            is_newest_reliable = False
    return LastTrial(None, is_database_readable=is_readable)


def log_failure(step: str, error: Exception) -> None:
    logger.error(
        "%s failed: %s: %s", step, type(error).__name__, clean_text(str(error))
    )
