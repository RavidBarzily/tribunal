"""Starts a run: python -m tribunal"""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from tribunal.agent_run import KEY_NAME
from tribunal.charge_sheet import ChargeSheetError
from tribunal.openrouter_client import OpenRouterClient
from tribunal.run import SetupError, run_tribunal

PROJECT_DIR = Path(__file__).resolve().parent.parent

logger = logging.getLogger(__name__)


def main() -> int:
    """Run the case, print the screen, and return the exit code."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    # A Windows console can lack a character that a model returns.
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    try:
        load_dotenv(PROJECT_DIR / ".env")
        key = os.environ.get(KEY_NAME, "").strip()
        if key == "":
            logger.error("The key %s is missing. Add it to .env.", KEY_NAME)
            return 1

        result = run_tribunal(
            PROJECT_DIR / "case" / "charge_sheet.md",
            PROJECT_DIR / "prompts",
            PROJECT_DIR / "config.json",
            PROJECT_DIR / "runs",
            OpenRouterClient(key),
        )
    except (ChargeSheetError, SetupError, OSError, UnicodeDecodeError) as error:
        logger.error("The run stopped: %s", error)
        return 1

    print(result.screen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
