"""W11 and W12: which address counts, and that it is written nowhere."""

import logging
from pathlib import Path

import pytest

from page_helpers import (
    BAD_ADDRESS,
    DAILY_LIMIT,
    OTHER_VISITOR,
    PROXY,
    VISITOR,
    PageBench,
    make_bench,
)

HEADER = "CF-Connecting-IP"
FORWARDED = "X-Forwarded-For"
LOCAL_ADDRESS = "127.0.0.1"
IPV4_ADDRESSES = ["203.0.113.21", "203.0.113.22", "203.0.113.23"]
IPV6_ADDRESSES = ["2001:db8::21", "2001:db8::22", "2001:db8::23"]


def press_every_way(bench: PageBench, addresses: list[str]) -> None:
    """Press with a started, a refused, an invalid and a header-free request."""
    visitor, forwarded, connection = addresses
    headers = {HEADER: visitor, FORWARDED: forwarded}
    bench.press_with(headers, connection)
    bench.finish()
    bench.open()

    bench.press_with({HEADER: f"{visitor}, {forwarded}"}, connection)
    bench.quota.answer = 0
    bench.press_with(headers, connection)
    bench.press_with({FORWARDED: forwarded}, connection)


@pytest.mark.parametrize("trial_end", ["complete", "failed judge", "unexpected error"])
@pytest.mark.parametrize("addresses", [IPV4_ADDRESSES, IPV6_ADDRESSES])
def test_address_is_nowhere(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
    addresses: list[str],
    trial_end: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    bench = make_bench(tmp_path, trial_end)
    press_every_way(bench, addresses)
    assert bench.num_started == 1

    printed = capfd.readouterr()
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    texts = [path.read_text(encoding="utf-8") for path in files]
    texts += [str(path) for path in files]
    texts += [str(trial) for trial in bench.database.trials]
    texts += [*bench.html_pages, caplog.text, printed.out, printed.err]
    everything = "\n".join(texts)
    assert [address for address in addresses if address in everything] == []


def test_header_decides_address(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    bench.run_one(VISITOR)
    bench.run_one(VISITOR)

    # The same header with another connection is still the same visitor.
    assert DAILY_LIMIT in bench.press_with({HEADER: VISITOR}, LOCAL_ADDRESS)
    # Another header with the same connection is another visitor.
    bench.run_one(OTHER_VISITOR)


def test_connection_address_without_header(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    for _ in range(2):
        bench.press_with({}, LOCAL_ADDRESS)
        bench.finish()
    assert bench.num_started == 2

    assert DAILY_LIMIT in bench.press_with({}, LOCAL_ADDRESS)
    bench.press_with({}, PROXY)
    bench.finish()
    assert bench.num_started == 3


@pytest.mark.parametrize(
    "value", ["not-an-address", "", f"{VISITOR}, {OTHER_VISITOR}", "999.1.1.1"]
)
def test_invalid_header_starts_nothing(tmp_path: Path, value: str) -> None:
    bench = PageBench(tmp_path)
    page = bench.press(value)
    bench.finish()

    assert BAD_ADDRESS in page
    assert bench.num_started == 0
    assert bench.client.calls == []


@pytest.mark.parametrize("headers", [{HEADER: VISITOR}, {}])
def test_forwarded_for_changes_nothing(
    tmp_path: Path, headers: dict[str, str]
) -> None:
    bench = PageBench(tmp_path)
    for forwarded in ("192.0.2.1", "not-an-address"):
        bench.press_with({**headers, FORWARDED: forwarded}, PROXY)
        bench.finish()
    assert bench.num_started == 2

    page = bench.press_with({**headers, FORWARDED: "192.0.2.2"}, PROXY)
    assert DAILY_LIMIT in page
