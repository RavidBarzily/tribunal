"""Builds the hall of a trial: its header, and the seven agents in their places."""

import logging
from html import escape
from pathlib import Path

from tribunal.page_labels import PageLabels
from tribunal.setup import SIDES, Agent
from tribunal.trial_view import NO_ANSWER, AgentResult, AgentState

STAND_CLASSES = {"prosecution": "pros", "defense": "def", "": "other"}
UNKNOWN_PICTURE = "agent-unknown"
BACK_WALL = """<svg class="back wide" aria-hidden="true"><use href="#hall"/></svg>
<svg class="back narrow" aria-hidden="true"><use href="#hall-narrow"/></svg>"""
# Each state has a class for its niche, and drawings on top of the picture.
STATE_LOOKS: dict[AgentState, tuple[str, list[tuple[str, str]]]] = {
    AgentState.WAITING: ("is-waiting", []),
    AgentState.WORKING: ("is-working", [("torch", "mark")]),
    AgentState.DONE: ("is-done", [("seal", "mark")]),
    AgentState.FAILED: ("is-failed", [("crack", "crack"), ("torch-out", "mark")]),
}

logger = logging.getLogger(__name__)


def read_asset(file_name: str) -> str:
    """Return a design file of the page, which stands beside this code."""
    try:
        return (Path(__file__).parent / file_name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        logger.error("Reading %s failed: %s", file_name, error)
        raise


PICTURES = read_asset("page_pictures.svg")


def build_hall(
    header: list[str], results: list[AgentResult], labels: PageLabels
) -> str:
    """Return the header above the agents. Without agents, only the header."""
    lines = ['<div class="hall">', BACK_WALL, '<header class="top">', *header]
    lines.append("</header>")
    if results:
        lines.append(build_scene(results, labels))
    lines.append("</div>")
    return "\n".join(lines)


def build_scene(results: list[AgentResult], labels: PageLabels) -> str:
    advocates = [result for result in results if not result.agent.is_judge]
    judges = [result for result in results if result.agent.is_judge]
    stands = [
        build_stand(STAND_CLASSES[side], side.title(), members, labels)
        for side, members in group_by_side(advocates, labels)
    ]
    # The judges sit between the two sides.
    stands.insert(1, build_stand("bench", "Judges", judges, labels))
    return "\n".join(['<div class="scene">', *stands, "</div>"])


def group_by_side(
    advocates: list[AgentResult], labels: PageLabels
) -> list[tuple[str, list[AgentResult]]]:
    """Return each side with its advocates, and "" for an advocate without a side."""
    groups: dict[str, list[AgentResult]] = {side: [] for side in (*SIDES, "")}
    for advocate in advocates:
        side = labels.known_agent(advocate.agent).side
        groups[side if side in SIDES else ""].append(advocate)
    return [(side, members) for side, members in groups.items() if members]


def build_stand(
    css_class: str, heading: str, results: list[AgentResult], labels: PageLabels
) -> str:
    figures = [build_figure(result, labels) for result in results]
    title = f"<h3>{heading}</h3>" if heading else ""
    return "\n".join(
        [
            f'<section class="stand {css_class}">{title}<div class="row">',
            *figures,
            "</div></section>",
        ]
    )


def build_figure(result: AgentResult, labels: PageLabels) -> str:
    """Return the picture of one agent, with its name, labels and state."""
    css_class, marks = STATE_LOOKS.get(result.state, ("", []))
    drawings = [draw_agent(result.agent), *[draw(*mark) for mark in marks]]
    lines = labels.label_lines(result.agent)
    spans = [f"<span>{escape(line)}</span>" for line in lines]
    if result.state is not AgentState.NONE:
        spans.append(f'<span class="state">{result.state}</span>')
    return (
        f'<figure class="{f"agent {css_class}".strip()}">'
        f'<div class="niche">{"".join(drawings)}</div>'
        f"<figcaption><b>{escape(result.agent.title)}</b>{''.join(spans)}</figcaption>"
        "</figure>"
    )


def draw_agent(agent: Agent) -> str:
    """Draw the agent, or a neutral person if the case has no picture for it."""
    name = f"agent-{agent.name}"
    return draw(name if f'id="{name}"' in PICTURES else UNKNOWN_PICTURE, "fig")


def draw(name: str, css_class: str) -> str:
    return f'<svg class="{css_class}" aria-hidden="true"><use href="#{name}"/></svg>'


def answered_by(result: AgentResult) -> str:
    """Say which model answered, and whether it was the backup."""
    if result.model == NO_ANSWER:
        return NO_ANSWER
    model_kind = "backup" if result.is_backup else "main"
    return f"answered by {escape(result.model)} ({model_kind} model)"


def model_list(results: list[AgentResult]) -> list[str]:
    """Name the model of each agent whose answer is not on the screen."""
    items = [
        f"<li><b>{escape(result.agent.title)}</b> {answered_by(result)}</li>"
        for result in results
    ]
    return ['<ul class="answers">', *items, "</ul>"] if items else []
