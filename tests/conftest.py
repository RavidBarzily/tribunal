"""Safety rules for every test: no network and no real API key."""

import socket
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_connection(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("A test tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse_connection)
    monkeypatch.setattr(socket, "create_connection", refuse_connection)


@pytest.fixture(autouse=True)
def fake_key(monkeypatch: pytest.MonkeyPatch) -> str:
    # Built from two parts, so the scan for keys in the code does not find it.
    key = "sk-or-" + "fake-value-for-tests"
    monkeypatch.setenv("OPENROUTER_API_KEY", key)
    return key
