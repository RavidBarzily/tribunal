"""R6: no key in the code, the logs or the output files."""

import logging
import re
from pathlib import Path

import pytest

from run_helpers import PROJECT_DIR, make_client, run_case
from tribunal.model_client import ModelUnavailable

KEY_PATTERN = re.compile(r"sk-or-[\w-]{8,}")


def test_key_not_in_output(
    tmp_path: Path,
    fake_key: str,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    error = ModelUnavailable(f"error 401: the key {fake_key} was refused")
    result = run_case(tmp_path, make_client({"jon_snow": [error] * 3}))

    output_files = [path for path in result.run_dir.rglob("*") if path.is_file()]
    assert len(output_files) >= 2
    for path in output_files:
        assert fake_key not in path.read_text(encoding="utf-8")

    printed = capfd.readouterr()
    assert fake_key not in result.screen
    assert fake_key not in caplog.text
    assert fake_key not in printed.out + printed.err


def test_no_key_in_code() -> None:
    app_files = list((PROJECT_DIR / "tribunal").rglob("*.py"))
    test_files = list((PROJECT_DIR / "tests").rglob("*.py"))
    assert app_files != []

    files_with_key = [
        path.name
        for path in app_files + test_files
        if KEY_PATTERN.search(path.read_text(encoding="utf-8"))
    ]
    assert files_with_key == []
