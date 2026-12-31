"""Starts a run: python -m tribunal"""

import logging
import sys

from tribunal.charge_sheet import ChargeSheetError
from tribunal.project_run import MissingKey, make_client, run_project_case
from tribunal.run import SetupError

logger = logging.getLogger(__name__)


def main() -> int:
    """Run the case, print the screen, and return the exit code."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    # A Windows console can lack a character that a model returns.
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    try:
        result = run_project_case(make_client())
    except MissingKey as error:
        logger.error("%s", error)
        return 1
    except (ChargeSheetError, SetupError, OSError, UnicodeDecodeError) as error:
        logger.error("The run stopped: %s", error)
        return 1

    print(result.screen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
