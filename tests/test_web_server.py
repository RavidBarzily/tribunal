"""W1, W11 and W12 in the server layer, driven with bytes instead of a network."""

import io
import logging
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from page_fakes import STORED_ID
from page_helpers import PROXY, VISITOR, PageBench
from page_messages import DAILY_LIMIT, QUOTA_USED
from page_screens import trial_date
from page_text import visible_text

VISITOR_HEADER = f"cf-connecting-ip: {VISITOR}"


class FakeConnection:
    """Gives the bytes of one message, and keeps the bytes sent back."""

    def __init__(self, content: bytes) -> None:
        self.sent = b""
        self._content = content

    def makefile(self, *args: Any, **kwargs: Any) -> io.BytesIO:
        return io.BytesIO(self._content)

    def sendall(self, content: bytes) -> None:
        self.sent += bytes(content)

    def settimeout(self, seconds: float | None) -> None:
        """The handler can set a timeout, which a fake does not need."""

    def setsockopt(self, *args: Any) -> None:
        """The handler can set an option, which a fake does not need."""


def send(bench: PageBench, request_line: str, *headers: str) -> bytes:
    """Let the real handler answer one request, and return the raw answer."""
    from tribunal.web_server import PageHandler

    fixed_headers = ["Host: page.test", "Content-Length: 0", "Connection: close"]
    lines = [request_line, *fixed_headers, *headers, "", ""]
    connection = FakeConnection("\r\n".join(lines).encode())
    PageHandler(connection, (PROXY, 50000), SimpleNamespace(page=bench.page))
    return connection.sent


def read_response(raw_response: bytes) -> HTTPResponse:
    response = HTTPResponse(FakeConnection(raw_response))
    response.begin()
    return response


def press(bench: PageBench, *headers: str) -> str:
    """Press the button, and return where the browser is sent."""
    response = read_response(send(bench, "POST / HTTP/1.1", *headers))
    assert response.status == 303
    location = response.getheader("Location")
    assert location is not None
    return location


def open_page(bench: PageBench, path: str) -> str:
    response = read_response(send(bench, f"GET {path} HTTP/1.1"))
    assert response.status == 200
    return visible_text(response.read().decode("utf-8"))


@pytest.mark.parametrize("path", ["/", "/?refused=running", "/start"])
def test_get_starts_nothing(tmp_path: Path, path: str) -> None:
    bench = PageBench(tmp_path)
    send(bench, f"GET {path} HTTP/1.1", VISITOR_HEADER)
    bench.finish()

    assert bench.num_started == 0
    assert trial_date(STORED_ID) in open_page(bench, "/")


def test_press_redirects(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    assert press(bench, VISITOR_HEADER) == "/"
    bench.finish()
    assert bench.num_started == 1

    bench.quota.answer = 0
    location = press(bench, VISITOR_HEADER)
    assert location.startswith("/?refused=")
    assert QUOTA_USED in open_page(bench, location)
    assert bench.num_started == 1


def test_reload_after_press_starts_nothing(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    location = press(bench, VISITOR_HEADER)
    bench.finish()
    for _ in range(2):
        open_page(bench, location)
        bench.finish()
    assert bench.num_started == 1


def test_server_logs_no_address(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    bench = PageBench(tmp_path)
    request_lines = ["GET / HTTP/1.1", "POST / HTTP/1.1", "GET / HTTP/9.9", "BROKEN"]
    answers = [send(bench, line, VISITOR_HEADER) for line in request_lines]
    bench.finish()

    printed = capfd.readouterr()
    logged = caplog.text + printed.out + printed.err
    everything = logged + b"".join(answers).decode("utf-8")
    for address in (VISITOR, PROXY):
        assert address not in everything


def test_server_passes_address(tmp_path: Path) -> None:
    bench = PageBench(tmp_path)
    for _ in range(2):
        press(bench, VISITOR_HEADER, "X-Forwarded-For: 192.0.2.99")
        bench.finish()
    assert list(bench.page.trial_counts) == [VISITOR]
    assert DAILY_LIMIT in open_page(bench, press(bench, VISITOR_HEADER))

    press(bench)
    bench.finish()
    assert sorted(bench.page.trial_counts) == sorted([VISITOR, PROXY])
