"""W9 and W10: too few free requests, and which failed check gives the message."""

from pathlib import Path

import pytest

from answers import AGENTS
from page_helpers import PageBench
from page_messages import (
    BAD_ADDRESS,
    BUSY,
    DAILY_LIMIT,
    QUOTA_LOW,
    QUOTA_UNKNOWN,
    QUOTA_USED,
)

QUOTA_MESSAGES = [QUOTA_USED, QUOTA_LOW, QUOTA_UNKNOWN]
UNREADABLE = "HTTP 500"
TIMEOUT = "no answer within 10 seconds"


def press_in(bench: PageBench, situation: str) -> str:
    """Press while two checks fail, and return the page."""
    if situation == "running, invalid address":
        bench.hold()
        bench.press()
        return bench.press("not-an-address")
    if situation == "running, limit":
        bench.run_one()
        bench.hold()
        bench.press()
        return bench.press()
    if situation == "limit, quota":
        bench.run_one()
        bench.run_one()
        bench.quota.answer = 0
        return bench.press()

    bench.quota.answer = 0
    return bench.press("not-an-address")


@pytest.mark.parametrize("answer", [0, 1, 6, UNREADABLE, TIMEOUT])
def test_too_few_requests_start_nothing(tmp_path: Path, answer: int | str) -> None:
    bench = PageBench(tmp_path)
    bench.quota.answer = answer
    bench.press()
    bench.finish()

    assert bench.quota.num_reads == 1
    assert bench.num_started == 0
    assert bench.client.calls == []


def test_seven_requests_start(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.quota.answer = 7
    bench.run_one()
    assert len(bench.client.calls) == len(AGENTS)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (0, QUOTA_USED),
        (1, QUOTA_LOW),
        (6, QUOTA_LOW),
        (UNREADABLE, QUOTA_UNKNOWN),
        (TIMEOUT, QUOTA_UNKNOWN),
    ],
)
def test_quota_message(tmp_path: Path, answer: int | str, expected: str) -> None:
    bench = PageBench(tmp_path)
    bench.quota.answer = answer
    page = bench.press()

    assert [message for message in QUOTA_MESSAGES if message in page] == [expected]
    has_reset_time = "00:00 UTC" in page
    assert has_reset_time == (expected != QUOTA_UNKNOWN)


@pytest.mark.parametrize(
    ("situation", "first", "second"),
    [
        ("running, invalid address", BUSY, BAD_ADDRESS),
        ("running, limit", BUSY, DAILY_LIMIT),
        ("limit, quota", DAILY_LIMIT, QUOTA_USED),
        ("invalid address, quota", BAD_ADDRESS, QUOTA_USED),
    ],
)
def test_first_failed_check_wins(
    tmp_path: Path, situation: str, first: str, second: str
) -> None:
    bench = PageBench(tmp_path)
    page = press_in(bench, situation)
    bench.finish()

    assert first in page
    assert second not in page
