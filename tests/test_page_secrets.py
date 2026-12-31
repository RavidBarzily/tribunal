"""W18: no key and no database address on the page or in the logs."""

import logging
from pathlib import Path

import pytest

from page_fakes import LATER_ID, Scripts, database_error, make_trial, write_trial
from page_helpers import PageBench
from tribunal.model_client import ModelUnavailable

DATABASE_ADDRESS = "postgresql://visitor:zzpassword@db.example.test/trials"


def make_failing_bench(tmp_path: Path, place: str, reason: str) -> PageBench:
    """Return a page where one place fails with this reason."""
    scripts: Scripts = {}
    if place == "model":
        scripts = {"jon_snow": [ModelUnavailable(reason)]}
    bench = PageBench(tmp_path, scripts)
    write_trial(bench.runs_dir, make_trial(tmp_path, LATER_ID))

    if place == "trial":
        bench.trial_error = RuntimeError(reason)
    elif place == "quota":
        bench.quota.answer = reason
    elif place == "read":
        bench.database.read_error = database_error(reason)
    elif place == "save":
        bench.database.save_error = database_error(reason)
    bench.restart()
    return bench


@pytest.mark.parametrize("place", ["trial", "model", "quota", "read", "save"])
def test_no_secret_on_page(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
    fake_key: str,
    place: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("DATABASE_URL", DATABASE_ADDRESS)
    reason = f"refused {fake_key} at {DATABASE_ADDRESS}"
    bench = make_failing_bench(tmp_path, place, reason)

    bench.open()
    bench.press()
    bench.finish()
    bench.open()
    # After a restart the page is built from the stored protocol.
    bench.restart()
    bench.open()

    printed = capfd.readouterr()
    texts = [*bench.html_pages, caplog.text, printed.out, printed.err]
    everything = "\n".join(texts)
    for secret in (fake_key, DATABASE_ADDRESS, "zzpassword"):
        assert secret not in everything
