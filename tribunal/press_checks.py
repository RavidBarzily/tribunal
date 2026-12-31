"""Decides whether a press of the button may start a trial."""

import ipaddress
import logging
from collections.abc import Callable
from email.message import Message
from enum import StrEnum

from tribunal.model_client import QuotaUnreadable
from tribunal.secret_text import clean_text
from tribunal.setup import NUM_ADVOCATES, NUM_JUDGES

ADDRESS_HEADER = "CF-Connecting-IP"
MAX_DAILY_TRIALS = 2
MIN_REQUESTS = NUM_ADVOCATES + NUM_JUDGES
SECONDS_PER_DAY = 24 * 60 * 60

logger = logging.getLogger(__name__)


class Refusal(StrEnum):
    """Why a press started no trial. The values appear in the page address."""

    NONE = ""
    RUNNING = "running"
    ADDRESS = "address"
    DAILY_LIMIT = "limit"
    QUOTA_USED = "quota-used"
    QUOTA_LOW = "quota-low"
    QUOTA_UNKNOWN = "quota-unknown"


class PressChecks:
    """Checks each press, and counts the started trials of each address."""

    def __init__(
        self, read_quota: Callable[[], int], clock: Callable[[], float]
    ) -> None:
        self.trial_counts: dict[str, int] = {}
        self._read_quota = read_quota
        self._clock = clock
        self._curr_day = self._utc_day()

    def check(
        self, headers: Message, connection_address: str, is_running: bool
    ) -> Refusal:
        """Return the first reason to refuse, or count the trial."""
        self._forget_old_counts()
        if is_running:
            return Refusal.RUNNING

        address = find_address(headers, connection_address)
        if address is None:
            return Refusal.ADDRESS
        num_trials = self.trial_counts.get(address, 0)
        if num_trials >= MAX_DAILY_TRIALS:
            return Refusal.DAILY_LIMIT

        refusal = self._check_quota()
        if refusal is Refusal.NONE:
            self.trial_counts[address] = num_trials + 1
        return refusal

    def _utc_day(self) -> int:
        return int(self._clock() // SECONDS_PER_DAY)

    def _forget_old_counts(self) -> None:
        day = self._utc_day()
        if day != self._curr_day:
            self.trial_counts.clear()
            self._curr_day = day

    def _check_quota(self) -> Refusal:
        try:
            num_left = self._read_quota()
        except QuotaUnreadable as error:
            logger.warning("Reading the quota failed: %s", clean_text(str(error)))
            return Refusal.QUOTA_UNKNOWN

        if num_left <= 0:
            return Refusal.QUOTA_USED
        return Refusal.QUOTA_LOW if num_left < MIN_REQUESTS else Refusal.NONE


def find_address(headers: Message, connection_address: str) -> str | None:
    """Return the visitor's address in one fixed spelling, or None if invalid."""
    # X-Forwarded-For is never read, because the visitor can write it.
    address = headers.get(ADDRESS_HEADER, connection_address)
    try:
        return str(ipaddress.ip_address(address))
    except ValueError:
        # Not logged with its value, because no address may appear in the logs.
        logger.warning("A press had an invalid visitor address")
        return None


MAX_DAILY_TRIALS = 3
