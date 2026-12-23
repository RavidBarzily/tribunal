"""Sends one model call to OpenRouter and reads its reply."""

import json
from http.client import HTTPException, HTTPSConnection
from typing import Any

from tribunal.model_client import CALL_TIMEOUT_SECONDS, ModelReply, ModelUnavailable

HOST = "openrouter.ai"
CHAT_PATH = "/api/v1/chat/completions"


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
        status, content = self._send(json.dumps(request))
        return read_reply(status, content)

    def _send(self, body: str) -> tuple[int, bytes]:
        """Make one HTTP call, and return its status and content."""
        connection = HTTPSConnection(HOST, timeout=CALL_TIMEOUT_SECONDS)
        try:
            connection.request("POST", CHAT_PATH, body, self._headers)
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
