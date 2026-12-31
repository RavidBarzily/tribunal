"""Section 5: reading the number of free requests left, without a network."""

import json
from http.client import BadStatusLine
from typing import Any

import pytest

from tribunal import openrouter_client
from tribunal.openrouter_client import OpenRouterClient


class FakeConnection:
    """Stands in for HTTPSConnection, and is also its own response."""

    def __init__(self, status: int = 200, content: bytes = b"") -> None:
        self.status = status
        self.failing_step = ""
        self.error: Exception = OSError("no network")
        self.host = ""
        self.options: dict[str, Any] = {}
        self.requests: list[tuple[str, str]] = []
        self.headers: dict[str, str] = {}
        self.is_closed = False
        self._content = content

    def __call__(self, host: str, **options: Any) -> "FakeConnection":
        self.host = host
        self.options = options
        return self

    def request(
        self,
        method: str,
        path: str,
        body: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.requests.append((method, path))
        self.headers = headers or {}
        self._fail_at("request")

    def getresponse(self) -> "FakeConnection":
        self._fail_at("getresponse")
        return self

    def read(self) -> bytes:
        self._fail_at("read")
        return self._content

    def close(self) -> None:
        self.is_closed = True

    def _fail_at(self, step: str) -> None:
        if step == self.failing_step:
            raise self.error


def quota_answer(remaining: Any) -> bytes:
    data = {"free_model_daily_requests": {"remaining": remaining}}
    return json.dumps({"data": data}).encode()


def read_quota(
    monkeypatch: pytest.MonkeyPatch, connection: FakeConnection, key: str
) -> int:
    monkeypatch.setattr(openrouter_client, "HTTPSConnection", connection)
    return OpenRouterClient(key).read_free_requests()


def unreadable_reason(
    monkeypatch: pytest.MonkeyPatch, connection: FakeConnection, key: str
) -> str:
    """Check that the number counts as unreadable, and return the reason."""
    from tribunal.model_client import QuotaUnreadable

    with pytest.raises(QuotaUnreadable) as error:
        read_quota(monkeypatch, connection, key)
    assert connection.is_closed
    return str(error.value)


def test_request_is_right(monkeypatch: pytest.MonkeyPatch, fake_key: str) -> None:
    connection = FakeConnection(content=quota_answer(7))
    read_quota(monkeypatch, connection, fake_key)

    assert connection.host == "openrouter.ai"
    assert connection.options["timeout"] == 10
    assert connection.requests == [("GET", "/api/v1/key")]
    assert connection.headers["Authorization"] == f"Bearer {fake_key}"
    assert connection.is_closed


@pytest.mark.parametrize("remaining", [0, 6, 7, 50])
def test_remaining_is_returned(
    monkeypatch: pytest.MonkeyPatch, fake_key: str, remaining: int
) -> None:
    connection = FakeConnection(content=quota_answer(remaining))
    assert read_quota(monkeypatch, connection, fake_key) == remaining


@pytest.mark.parametrize(
    ("status", "content"),
    [
        (401, quota_answer(7)),
        (500, quota_answer(7)),
        (200, b"no JSON"),
        (200, b"\xff"),
        (200, b"[]"),
        (200, b"{}"),
        (200, b'{"data": null}'),
        (200, b'{"data": {}}'),
        (200, b'{"data": {"free_model_daily_requests": null}}'),
        (200, b'{"data": {"free_model_daily_requests": {}}}'),
        (200, quota_answer(None)),
        (200, quota_answer("7")),
        (200, quota_answer(True)),
    ],
)
def test_unreadable_number(
    monkeypatch: pytest.MonkeyPatch, fake_key: str, status: int, content: bytes
) -> None:
    unreadable_reason(monkeypatch, FakeConnection(status, content), fake_key)


@pytest.mark.parametrize("step", ["request", "getresponse", "read"])
@pytest.mark.parametrize(
    "error", [TimeoutError("timed out"), OSError("no network"), BadStatusLine("bad")]
)
def test_connection_errors(
    monkeypatch: pytest.MonkeyPatch, fake_key: str, error: Exception, step: str
) -> None:
    connection = FakeConnection(content=quota_answer(7))
    connection.failing_step = step
    connection.error = error
    unreadable_reason(monkeypatch, connection, fake_key)


@pytest.mark.parametrize("error_type", [ValueError, OSError])
def test_error_hides_key(
    monkeypatch: pytest.MonkeyPatch, fake_key: str, error_type: type[Exception]
) -> None:
    connection = FakeConnection()
    connection.failing_step = "request"
    connection.error = error_type(f"Invalid header value 'Bearer {fake_key}'")
    reason = unreadable_reason(monkeypatch, connection, fake_key)
    assert fake_key not in reason
