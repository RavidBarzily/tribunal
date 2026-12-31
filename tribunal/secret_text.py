"""Names the secrets, and removes their values from a text."""

import os

KEY_NAME = "OPENROUTER_API_KEY"
DATABASE_NAME = "DATABASE_URL"


def read_secret(name: str) -> str:
    """Return the value, or an empty string if it is not set."""
    return os.environ.get(name, "").strip()


def clean_text(text: str) -> str:
    """Remove every secret, which an error can repeat, and line breaks."""
    for name in (KEY_NAME, DATABASE_NAME):
        secret = read_secret(name)
        if secret != "":
            text = text.replace(secret, "[secret removed]")
    return " ".join(text.split())
