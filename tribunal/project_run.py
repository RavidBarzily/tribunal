"""Runs the real case of this project, for the command line and the page."""

from pathlib import Path

from dotenv import load_dotenv

from tribunal.model_client import ModelClient
from tribunal.openrouter_client import OpenRouterClient
from tribunal.run import RunResult, run_tribunal
from tribunal.secret_text import KEY_NAME, read_secret

PROJECT_DIR = Path(__file__).resolve().parent.parent
RUNS_DIR = PROJECT_DIR / "runs"


class MissingKey(Exception):
    """The OpenRouter key is not set."""


def make_client() -> OpenRouterClient:
    """Load the secrets, and return the client, or raise MissingKey."""
    load_dotenv(PROJECT_DIR / ".env")
    key = read_secret(KEY_NAME)
    if key == "":
        raise MissingKey(
            f"The key {KEY_NAME} is missing. Add it to .env, or on Render to the"
            " environment variables."
        )
    return OpenRouterClient(key)


def run_project_case(client: ModelClient) -> RunResult:
    return run_tribunal(
        PROJECT_DIR / "case" / "charge_sheet.md",
        PROJECT_DIR / "prompts",
        PROJECT_DIR / "config.json",
        RUNS_DIR,
        client,
    )
