"""Defines a stored trial, its database, and how to read trials from runs/."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

COMPLETE = "COMPLETE"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StoredTrial:
    run_id: str
    status: str
    protocol: str
    budget: str


class DatabaseError(Exception):
    """The database cannot be read, or a trial cannot be saved."""


class TrialDatabase(Protocol):
    def save(self, trial: StoredTrial) -> None:
        """Save the trial, or raise DatabaseError."""
        ...

    def newest_complete(self) -> StoredTrial | None:
        """Return the newest COMPLETE trial, or None if there is none."""
        ...


def read_trial(run_dir: Path, status: str) -> StoredTrial:
    """Return both output files of a run."""
    protocol = (run_dir / "protocol.md").read_text(encoding="utf-8")
    budget = (run_dir / "budget.json").read_text(encoding="utf-8")
    return StoredTrial(run_dir.name, status, protocol, budget)


def newest_complete_run(runs_dir: Path) -> StoredTrial | None:
    """Return the newest COMPLETE run in the folder, or None if there is none."""
    # A run ID starts with its date and time, so the names sort by age.
    for run_dir in sorted(runs_dir.glob("*/"), reverse=True):
        try:
            trial = read_trial(run_dir, COMPLETE)
        except (OSError, UnicodeDecodeError) as error:
            logger.warning(
                "Reading run %s failed: %s", run_dir.name, type(error).__name__
            )
            continue
        # Only the top counts, because model text further down can say anything.
        top = f"# Protocol of run {trial.run_id}\n\nStatus: {COMPLETE}\n"
        if trial.protocol.startswith(top):
            return trial
    return None
