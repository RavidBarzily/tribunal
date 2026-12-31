"""W33 and rule 18: the preview, driven with bytes instead of a network."""

import re
from collections.abc import Iterator
from http.server import HTTPServer
from typing import Any
from urllib.parse import urlsplit

import pytest

from answers import AGENTS
from page_messages import ADVOCATE_FAILED, JUDGE_FAILED, PREVIEW, RUNNING
from page_screens import screens, shown_verdicts, states_of
from page_text import visible_text
from page_tree import read_page
from run_helpers import PROJECT_DIR
from test_web_server import FakeConnection, read_response

PATHS = ["/finished", "/running", "/failed"]
LOCAL_HOST = "127.0.0.1"
OUTSIDE_CALLS = [
    "tribunal.openrouter_client.OpenRouterClient.complete",
    "tribunal.openrouter_client.OpenRouterClient.read_free_requests",
    "tribunal.neon_database.NeonDatabase.save",
    "tribunal.neon_database.NeonDatabase.newest_complete",
    "tribunal.project_run.load_dotenv",
    "dotenv.load_dotenv",
]


@pytest.fixture
def used(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Remove both secrets, and list every outside call that the preview tries."""
    names: list[str] = []

    def refuse(*args: Any, **kwargs: Any) -> None:
        names.append("outside call")
        raise AssertionError("The preview used something outside")

    for target in OUTSIDE_CALLS:
        monkeypatch.setattr(target, refuse)
    for name in ("OPENROUTER_API_KEY", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    return names


@pytest.fixture
def server(used: list[str]) -> Iterator[HTTPServer]:
    from tribunal.preview import make_server

    with make_server(0) as preview_server:
        yield preview_server


def send(server: HTTPServer, method: str, path: str, *headers: str) -> Any:
    """Let the preview answer one request, and return the response."""
    fixed_headers = ["Host: preview.test", "Content-Length: 0", "Connection: close"]
    lines = [f"{method} {path} HTTP/1.1", *fixed_headers, *headers, "", ""]
    connection = FakeConnection("\r\n".join(lines).encode())
    server.RequestHandlerClass(connection, (LOCAL_HOST, 50000), server)
    return read_response(connection.sent)


def open_screen(server: HTTPServer, path: str) -> str:
    response = send(server, "GET", path)
    assert response.status == 200
    return response.read().decode("utf-8")


def press(server: HTTPServer, path: str) -> str:
    """Press the button of the screen, and return where the browser is sent."""
    [form] = read_page(open_screen(server, path)).with_tag("form")
    assert form.attrs["method"] == "post"
    referer = f"Referer: http://{LOCAL_HOST}{path}"
    response = send(server, "POST", form.attrs["action"], referer)
    assert response.status == 303
    return urlsplit(response.getheader("Location")).path


def reload_contents(html: str) -> list[str]:
    return [
        tag.attrs["content"]
        for tag in read_page(html).with_tag("meta")
        if tag.attrs.get("http-equiv") == "refresh"
    ]


def test_preview_screens(server: HTTPServer) -> None:
    pages = {path: open_screen(server, path) for path in PATHS}
    for html in pages.values():
        assert PREVIEW in visible_text(html)

    assert len(shown_verdicts(screens(pages["/finished"])[0])) == 3
    assert RUNNING in visible_text(pages["/running"])
    assert RUNNING not in visible_text(pages["/finished"] + pages["/failed"])
    assert [*states_of(screens(pages["/running"])[0])] == [*AGENTS]
    failed = screens(pages["/failed"])[0]
    assert "Failed" in states_of(failed).values()
    failed_text = visible_text(failed)
    assert JUDGE_FAILED in failed_text or ADVOCATE_FAILED in failed_text


def test_preview_uses_nothing_outside(server: HTTPServer, used: list[str]) -> None:
    runs_dir = PROJECT_DIR / "runs"
    before = sorted(runs_dir.iterdir())
    for path in PATHS:
        open_screen(server, path)
        press(server, path)
    assert used == []
    assert sorted(runs_dir.iterdir()) == before


@pytest.mark.parametrize("path", PATHS)
def test_preview_press_starts_nothing(
    server: HTTPServer, used: list[str], path: str
) -> None:
    before = {screen: open_screen(server, screen) for screen in PATHS}
    assert press(server, path) == path
    after = {screen: open_screen(server, screen) for screen in PATHS}
    assert after == before
    assert used == []


def test_preview_reload_stays(server: HTTPServer) -> None:
    [content] = reload_contents(open_screen(server, "/running"))
    # Without an address, a browser reloads the page that it shows.
    assert re.fullmatch(r"10(?:; ?url=/running)?", content)
    for path in ("/finished", "/failed"):
        assert reload_contents(open_screen(server, path)) == []


def test_preview_is_local(server: HTTPServer) -> None:
    assert server.server_address[0] == LOCAL_HOST


def test_preview_has_long_word(server: HTTPServer) -> None:
    words = visible_text(open_screen(server, "/finished")).split()
    assert max(len(word) for word in words) >= 60
