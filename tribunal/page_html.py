"""Builds the HTML of the public page."""

from dataclasses import dataclass
from html import escape

from tribunal.press_checks import MAX_DAILY_TRIALS, Refusal
from tribunal.trial_store import StoredTrial

NOT_STARTED = "No trial was started: "
REFUSAL_TEXTS = {
    Refusal.RUNNING: "a trial is already running.",
    Refusal.ADDRESS: "the visitor address is not valid.",
    Refusal.DAILY_LIMIT: (
        f"the limit is {MAX_DAILY_TRIALS} trials per day for one address."
        " It resets at 00:00 UTC."
    ),
    Refusal.QUOTA_USED: (
        "the daily quota of free requests is used up. It resets at 00:00 UTC."
    ),
    Refusal.QUOTA_LOW: (
        "too few free requests are left for a full trial."
        " The quota resets at 00:00 UTC."
    ),
    Refusal.QUOTA_UNKNOWN: "the number of free requests left cannot be read.",
}
RUNNING = "A trial is running."
TRIAL_FAILED = "The trial failed."
SEPARATE = "This is a separate trial from the failed one above."
READ_FAILED = "The database cannot be read."
NOT_SAVED = "This trial was not saved in the database."
NO_COMPLETE = "There is no complete trial to show."

RELOAD_TAG = '<meta http-equiv="refresh" content="10; url=/">'
HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tribunal</title>
<style>pre { white-space: pre-wrap; }</style>"""
BUTTON = """<h1>Tribunal</h1>
<form method="post" action="/"><button type="submit">Start a trial</button></form>"""


@dataclass(frozen=True)
class PageState:
    """What every visitor sees. It is replaced as a whole, never changed."""

    is_running: bool = False
    failure: str = ""
    is_failure_saved: bool = True
    complete: StoredTrial | None = None
    is_complete_saved: bool = True
    is_database_readable: bool = True


def build_page(state: PageState, refusal: str) -> str:
    """Return the page. An unknown refusal code shows no message."""
    lines = [HEAD]
    if state.is_running:
        lines.append(RELOAD_TAG)
    lines.extend(["</head>", "<body>", BUTTON])

    if refusal in REFUSAL_TEXTS:
        lines.append(paragraph(NOT_STARTED + REFUSAL_TEXTS[Refusal(refusal)]))
    if state.is_running:
        lines.append(paragraph(RUNNING))
    if state.failure != "":
        lines.extend(trial_text(state.failure, state.is_failure_saved))
    if not state.is_database_readable:
        lines.append(paragraph(READ_FAILED))
    lines.extend(complete_part(state))
    lines.extend(["</body>", "</html>"])
    return "\n".join(lines)


def complete_part(state: PageState) -> list[str]:
    if state.complete is None:
        return [paragraph(NO_COMPLETE)]

    lines = [f"<h2>Last complete trial: {escape(state.complete.run_id)}</h2>"]
    if state.failure != "":
        lines.append(paragraph(SEPARATE))
    return lines + trial_text(state.complete.protocol, state.is_complete_saved)


def trial_text(text: str, is_saved: bool) -> list[str]:
    """Show the text as text, because a model can write HTML."""
    warning = [] if is_saved else [paragraph(NOT_SAVED)]
    return [*warning, f"<pre>{escape(text)}</pre>"]


def paragraph(text: str) -> str:
    return f"<p>{escape(text)}</p>"
