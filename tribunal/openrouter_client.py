"""Sends model calls and quota requests to OpenRouter, and reads the replies."""

import json
from http.client import HTTPException, HTTPSConnection
from typing import Any

from tribunal.model_client import (
    CALL_TIMEOUT_SECONDS,
    ModelReply,
    ModelUnavailable,
    QuotaUnreadable,
)
from tribunal.secret_text import clean_text

HOST = "openrouter.ai"
CHAT_PATH = "/api/v1/chat/completions"
QUOTA_PATH = "/api/v1/key"
QUOTA_TIMEOUT_SECONDS = 10


class OpenRouterClient:
    def __init__(self, key: str) -> None:
        self._headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }

    def complete(self, model: str, system_prompt: str, user_message: str) -> ModelReply:
        """Return the reply, or raise ModelUnavailable."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        request = {
            "model": model,
            "messages": messages,
            # Hidden reasoning makes free models too slow for the time limit.
            "reasoning": {"enabled": False},
        }
        status, content = self._send(
            "POST", CHAT_PATH, json.dumps(request), CALL_TIMEOUT_SECONDS
        )
        return read_reply(status, content)

    def read_free_requests(self) -> int:
        """Return the number of free requests left, or raise QuotaUnreadable."""
        try:
            status, content = self._send("GET", QUOTA_PATH, None, QUOTA_TIMEOUT_SECONDS)
        except ModelUnavailable as error:
            raise QuotaUnreadable(clean_text(str(error))) from error
        return read_quota(status, content)

    def _send(
        self, method: str, path: str, body: str | None, timeout: float
    ) -> tuple[int, bytes]:
        """Make one HTTP call, and return its status and content."""
        connection = HTTPSConnection(HOST, timeout=timeout)
        try:
            connection.request(method, path, body, self._headers)
            response = connection.getresponse()
            return response.status, response.read()
        except (OSError, HTTPException) as error:
            reason = f"network error: {type(error).__name__}: {error}"
            raise ModelUnavailable(reason) from error
        except ValueError as error:
            # The original text is left out, because it can quote the key.
            raise ModelUnavailable("the request has an invalid header") from error
        finally:
            connection.close()


def read_reply(status: int, content: bytes) -> ModelReply:
    """Turn the provider's response into a reply, or raise ModelUnavailable."""
    try:
        data = json.loads(content)
    except (ValueError, RecursionError) as error:
        raise ModelUnavailable(f"HTTP {status}: the reply is not JSON") from error

    data = as_dict(data)
    choices = data.get("choices")
    choice = as_dict(choices[0]) if isinstance(choices, list) and choices else {}

    # A failure during generation comes with status 200 and an error in the body.
    error_info = data.get("error") or choice.get("error")
    if status != 200 or error_info:
        raise ModelUnavailable(describe_error(status, error_info))

    text = as_dict(choice.get("message")).get("content")
    if not isinstance(text, str) or text.strip() == "":
        raise ModelUnavailable("the reply has no text")
    model = data.get("model")
    if not isinstance(model, str) or model == "":
        raise ModelUnavailable("the reply does not name the model that answered")

    usage = as_dict(data.get("usage"))
    return ModelReply(
        text=text,
        model=model,
        input_tokens=read_number(usage, "prompt_tokens"),
        output_tokens=read_number(usage, "completion_tokens"),
        cost=read_number(usage, "cost"),
    )


def read_quota(status: int, content: bytes) -> int:
    """Return the number in the provider's response, or raise QuotaUnreadable."""
    if status != 200:
        raise QuotaUnreadable(f"HTTP {status}")
    try:
        data = as_dict(json.loads(content))
    except (ValueError, RecursionError) as error:
        raise QuotaUnreadable("the reply is not JSON") from error

    key_info = as_dict(data.get("data"))
    remaining = as_dict(key_info.get("free_model_daily_requests")).get("remaining")
    # Python counts True as the number 1, so the exact type is compared.
    if type(remaining) is not int:
        raise QuotaUnreadable("the reply has no number of free requests")
    return remaining


def describe_error(status: int, error_info: Any) -> str:
    details = as_dict(error_info)
    code = details.get("code", status)
    message = details.get("message", "no reason given")
    return f"provider error {code}: {message}"


def as_dict(value: Any) -> dict[str, Any]:
    """Return the value, or an empty dict if the provider sent another type."""
    return value if isinstance(value, dict) else {}


def read_number(usage: dict[str, Any], name: str) -> Any:
    """Return the number, or None if the provider did not return one."""
    value = usage.get(name)
    return value if isinstance(value, (int, float)) else None
