"""A clock, a quota reader, a database and the trials it can hold."""

from collections.abc import Callable
from datetime import datetime
from operator import attrgetter
from pathlib import Path
from typing import Any

from fake_client import Step
from run_helpers import make_client, read_protocol, run_case

# The IDs are in order of time. Only the last one has a time zone.
STORED_ID = "20260101-120000-aaaaaa"
LATER_ID = "20260102-120000-bbbbbb"
LAST_ID = "20260103-120000-cccccc"
UTC_ID = "20270102-160310Z-5e2817"

Scripts = dict[str, list[Step]]


class FakeClock:
    """Gives seconds since 1970, like time.time."""

    def __init__(self) -> None:
        self.seconds = 0.0
        self.set_utc("2026-12-29 12:00:00")

    def __call__(self) -> float:
        return self.seconds

    def set_utc(self, moment: str) -> None:
        self.seconds = datetime.fromisoformat(f"{moment}+00:00").timestamp()


class FakeQuota:
    """Gives a number of free requests. A text is the reason why none is readable."""

    def __init__(self) -> None:
        self.answer: int | str = 50
        self.num_reads = 0
        self.before_read: Callable[[], None] | None = None

    def __call__(self) -> int:
        from tribunal.model_client import QuotaUnreadable

        self.num_reads += 1
        if self.before_read is not None:
            self.before_read()
        if isinstance(self.answer, str):
            raise QuotaUnreadable(self.answer)
        return self.answer


class FakeDatabase:
    """Keeps the trials in memory, and fails when the test sets an error."""

    def __init__(self) -> None:
        # The trials are of the type StoredTrial, which does not exist yet.
        self.trials: list[Any] = []
        self.read_error: Exception | None = None
        self.save_error: Exception | None = None

    def save(self, trial: Any) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.trials.append(trial)

    def newest_complete(self) -> Any:
        if self.read_error is not None:
            raise self.read_error
        complete = [trial for trial in self.trials if trial.status == "COMPLETE"]
        return max(complete, key=attrgetter("run_id"), default=None)


def database_error(reason: str) -> Exception:
    from tribunal.trial_store import DatabaseError

    return DatabaseError(reason)


def make_trial(tmp_path: Path, run_id: str, scripts: Scripts | None = None) -> Any:
    """Run a real case in its own folder, and return its files as a StoredTrial."""
    from tribunal.trial_store import StoredTrial

    folder = tmp_path / f"source-{run_id}"
    folder.mkdir()
    result = run_case(folder, make_client(scripts))
    # Only the ID is changed, because the real one cannot fix which run is newer.
    protocol = read_protocol(result).replace(result.run_dir.name, run_id)
    budget = (result.run_dir / "budget.json").read_text(encoding="utf-8")
    return StoredTrial(run_id, result.status, protocol, budget)


def write_trial(runs_dir: Path, trial: Any) -> None:
    run_dir = runs_dir / trial.run_id
    run_dir.mkdir()
    (run_dir / "protocol.md").write_text(trial.protocol, encoding="utf-8")
    (run_dir / "budget.json").write_text(trial.budget, encoding="utf-8")
