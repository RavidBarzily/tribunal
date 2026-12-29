"""W6, W7 and W8: two started trials a day for each address."""

from pathlib import Path

import pytest

from page_helpers import (
    BAD_ADDRESS,
    BUSY,
    DAILY_LIMIT,
    NOT_STARTED,
    OTHER_VISITOR,
    VISITOR,
    PageBench,
    make_bench,
)


def assert_limit_reached(bench: PageBench, address: str = VISITOR) -> None:
    """Press once more, and check that the limit stops it."""
    num_before = bench.num_started
    page = bench.press(address)
    bench.finish()
    assert DAILY_LIMIT in page
    assert bench.num_started == num_before


def run_two(bench: PageBench, address: str = VISITOR) -> None:
    for _ in range(2):
        bench.run_one(address)


def refuse_once(bench: PageBench, reason: int | str) -> None:
    """Make one press of the visitor fail for the given reason."""
    if reason == "running":
        bench.hold()
        bench.press(OTHER_VISITOR)
        page = bench.press()
        bench.finish()
    else:
        bench.quota.answer = reason
        page = bench.press()
        bench.quota.answer = 50
    assert NOT_STARTED in page


def test_third_press_is_refused(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    run_two(bench)
    assert_limit_reached(bench)


def test_other_address_can_start(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    run_two(bench)
    assert_limit_reached(bench)
    bench.run_one(OTHER_VISITOR)


def test_ipv6_spellings_are_one_address(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.run_one("2001:db8::1")
    bench.run_one("2001:DB8:0:0:0:0:0:1")
    assert_limit_reached(bench, "2001:0db8::0001")


@pytest.mark.parametrize(
    "trial_end", ["failed judge", "missing part", "unexpected error"]
)
def test_failed_trials_count(tmp_path: Path, trial_end: str) -> None:
    bench = make_bench(tmp_path, trial_end)
    run_two(bench)
    assert_limit_reached(bench)


@pytest.mark.parametrize("reason", ["running", 0, 6, "HTTP 500"])
def test_refused_press_does_not_count(tmp_path: Path, reason: int | str) -> None:
    bench = PageBench(tmp_path)
    refuse_once(bench, reason)
    run_two(bench)
    assert_limit_reached(bench)


def test_counts_reset_at_midnight_utc(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    addresses = [VISITOR, OTHER_VISITOR]
    for address in addresses:
        run_two(bench, address)

    bench.clock.set_utc("2026-12-29 23:59:59")
    for address in addresses:
        assert_limit_reached(bench, address)

    bench.clock.set_utc("2026-12-30 00:00:00")
    for address in addresses:
        run_two(bench, address)
        assert_limit_reached(bench, address)


def test_no_reset_at_other_hours(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.clock.set_utc("2026-12-29 00:00:00")
    run_two(bench)
    for hour in range(1, 24):
        bench.clock.set_utc(f"2026-12-29 {hour:02}:00:00")
        assert_limit_reached(bench)


@pytest.mark.parametrize("next_press", ["started", "running", "invalid address"])
def test_old_addresses_are_deleted(tmp_path: Path, next_press: str) -> None:
    bench = PageBench(tmp_path)
    if next_press == "running":
        bench.hold()
    bench.press()
    if next_press != "running":
        bench.finish()
    assert VISITOR in bench.page.trial_counts

    bench.clock.set_utc("2026-12-30 00:00:00")
    is_invalid = next_press == "invalid address"
    page = bench.press("not-an-address" if is_invalid else OTHER_VISITOR)
    old_counts = dict(bench.page.trial_counts)
    bench.finish()

    expected = {"running": BUSY, "invalid address": BAD_ADDRESS}
    assert expected.get(next_press, "") in page
    assert VISITOR not in old_counts
