"""Builds the public page: one screen, or two when a trial runs or failed."""

from dataclasses import dataclass
from html import escape

from tribunal.last_trial import LastTrial
from tribunal.page_labels import PageLabels
from tribunal.page_scene import PICTURES, build_hall, model_list, read_asset
from tribunal.page_trial import TrialParts
from tribunal.press_checks import MAX_DAILY_TRIALS, Refusal
from tribunal.progress import TrialProgress
from tribunal.trial_view import AgentState, TrialView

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
RUNNING_STEPS = (
    "The four advocates argue first. Then the three judges rule."
    " This page reloads itself every 10 seconds."
)
TRIAL_FAILED = "The trial failed."
JUDGE_FAILED = "This trial is incomplete, so no verdict and no ruling is shown."
ADVOCATE_FAILED = (
    "This trial is incomplete, so no verdict, no ruling and no argument is shown."
)
LAST_COMPLETE = "Last complete trial"
SEPARATE = "This is a separate trial from the {} one above."
READ_FAILED = "The database cannot be read."
NOT_SAVED = "This trial was not saved in the database."
NOT_RELIABLE = (
    "The newest stored trial cannot be shown reliably, so another one is shown."
)
NO_COMPLETE = "There is no complete trial to show."

HEAD = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tribunal</title>
<style>
{read_asset("page_style.css")}</style>"""
RELOAD_TAG = '<meta http-equiv="refresh" content="10; url={}">'
BUTTON = (
    '<form method="post" action="{}">'
    '<button type="submit">Start a trial</button></form>'
)


@dataclass(frozen=True)
class PageState:
    """What every visitor sees. It is replaced as a whole, never changed."""

    last: LastTrial
    progress: TrialProgress | None = None
    failure: str = ""
    failed_trial: TrialView | None = None
    is_failure_saved: bool = True

    @property
    def is_running(self) -> bool:
        return self.progress is not None

    @property
    def has_failed(self) -> bool:
        return self.failure != "" or self.failed_trial is not None


def refusal_messages(refusal: str) -> list[str]:
    """Return the reason of a refused press. An unknown code gives no message."""
    if refusal not in REFUSAL_TEXTS:
        return []
    return [NOT_STARTED + REFUSAL_TEXTS[Refusal(refusal)]]


def build_page(
    state: PageState, labels: PageLabels, messages: list[str], address: str = "/"
) -> str:
    """Return the page. Its button and its reload lead to the address."""
    top = ["<h1>Tribunal</h1>", question_line(labels)]
    button = [BUTTON.format(address), *message_lines(messages)]
    if state.is_running:
        screens = [running_screen(state.progress, labels, [*top, *button])]
    elif state.failed_trial is not None:
        warnings = [] if state.is_failure_saved else [NOT_SAVED]
        header = [*top, date_line(state.failed_trial), *button]
        header.extend(message_lines(warnings))
        screens = [failed_screen(state.failed_trial, labels, header)]
    elif state.failure != "":
        hall = build_hall([*top, *button], [], labels)
        screens = [screen([hall, notice(state.failure, "")])]
    else:
        screens = []

    if screens:
        screens.append(last_screen(state, labels, [question_line(labels)], []))
    else:
        screens.append(last_screen(state, labels, top, button))
    reload_tag = [RELOAD_TAG.format(address)] if state.is_running else []
    body = ["</head>", "<body>", PICTURES, "<main>", *screens, "</main>"]
    return "\n".join([HEAD, *reload_tag, *body, "</body>", "</html>"])


def running_screen(
    progress: TrialProgress, labels: PageLabels, header: list[str]
) -> str:
    results = [progress.result_of(agent) for agent in labels.agents.values()]
    done = [result for result in results if result.state is AgentState.DONE]
    lines = [notice(RUNNING, RUNNING_STEPS), *model_list(done)]
    return screen([build_hall(header, results, labels), *wrapped(lines)])


def failed_screen(view: TrialView, labels: PageLabels, header: list[str]) -> str:
    """Show what section 3 of SPEC.md allows after a failed agent."""
    failed = [item for item in view.results if item.state is AgentState.FAILED]
    has_arguments = all(result.fields for result in view.advocates)
    names = " ".join(f"{result.agent.title} failed." for result in failed)
    group = view.judges if has_arguments else view.advocates
    text = JUDGE_FAILED if has_arguments else ADVOCATE_FAILED

    trial = TrialParts(view, labels, "failed")
    lines = [build_hall(header, view.results, labels)]
    lines.extend(wrapped([notice(names, text), *model_list(group)]))
    lines.append(trial.facts())
    if has_arguments:
        lines.append(trial.arguments())
    return screen(lines)


def last_screen(
    state: PageState, labels: PageLabels, top: list[str], button: list[str]
) -> str:
    """Show the last COMPLETE trial, marked as separate below another one."""
    last = state.last
    checks = {
        READ_FAILED: last.is_database_readable,
        NOT_RELIABLE: last.is_newest_reliable,
        NOT_SAVED: last.is_saved,
        NO_COMPLETE: last.view is not None,
    }
    messages = message_lines([text for text, is_fine in checks.items() if not is_fine])
    if last.view is None:
        return screen([build_hall([*top, *button, *messages], [], labels)])

    lines = []
    if state.is_running or state.has_failed:
        separate = SEPARATE.format("running" if state.is_running else "failed")
        lines.append(
            f'<div class="last"><h2>{LAST_COMPLETE}</h2><p>{separate}</p></div>'
        )
    header = [*top, date_line(last.view), *button, *messages]
    trial = TrialParts(last.view, labels, "last")
    lines.append(build_hall(header, last.view.results, labels))
    return screen([*lines, trial.facts(), trial.judgment(), trial.arguments()])


def screen(lines: list[str]) -> str:
    return "\n".join(['<section class="screen">', *lines, "</section>"])


def wrapped(lines: list[str]) -> list[str]:
    return ['<div class="wrap summary">', *lines, "</div>"]


def question_line(labels: PageLabels) -> str:
    return f'<h2 class="question">{escape(labels.question)}</h2>'


def date_line(view: TrialView) -> str:
    return f'<p class="when">{view.date_text}</p>'


def message_lines(texts: list[str]) -> list[str]:
    return [f'<p class="message">{escape(text)}</p>' for text in texts]


def notice(title: str, text: str) -> str:
    rest = f"<p>{escape(text)}</p>" if text else ""
    return f'<div class="notice"><strong>{escape(title)}</strong>{rest}</div>'
