"""Defines what the app expects from a model client."""

from dataclasses import dataclass
from typing import Protocol

CALL_TIMEOUT_SECONDS: float = 300


@dataclass
class ModelReply:
    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    cost: float | None


class ModelUnavailable(Exception):
    """The call timed out, or the provider returned an error."""


class QuotaUnreadable(Exception):
    """The number of free requests left cannot be read."""


class ModelClient(Protocol):
    def complete(
        self, model: str, system_prompt: str, user_message: str
    ) -> ModelReply:
        """Return the reply, or raise ModelUnavailable."""
        ...
