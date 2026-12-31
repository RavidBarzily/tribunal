"""Finds each trial on a page, and the part of each agent in it.

The class names are those of docs/design/chosen-design.html.
"""

from datetime import datetime
from typing import Any

from answers import AGENTS, JUDGES
from page_text import visible_text
from page_tree import Element, read_page

Fields = list[tuple[str, str]]


def screens(html: str) -> list[Element]:
    """Return the trials on the page, from top to bottom."""
    return read_page(html).with_class("screen")


def top_screen(html: str) -> Element:
    """Return the running or failed trial, which stands above the complete one."""
    found = screens(html)
    assert len(found) == 2
    return found[0]


def last_screen(html: str) -> Element:
    """Return the last COMPLETE trial."""
    found = screens(html)
    assert found != []
    return found[-1]


def last_date(html: str) -> str:
    """Return the date that the page shows for the last COMPLETE trial."""
    return visible_text(last_screen(html).only("when"))


def agent_title(agent: str) -> str:
    return agent.replace("_", " ").title()


def trial_date(run_id: str) -> str:
    moment = datetime.strptime(run_id[:15], "%Y%m%d-%H%M%S")
    zone = " UTC" if run_id[15] == "Z" else ", time zone not recorded"
    return f"Trial of {moment.day} {moment:%B %Y, %H:%M}{zone}"


def figure_of(screen: Element, agent: str) -> Element:
    """Return the picture of the agent with its labels."""
    figures = [
        figure
        for figure in screen.with_class("agent")
        if visible_text(figure).startswith(agent_title(agent))
    ]
    assert len(figures) == 1
    return figures[0]


def states_of(screen: Element) -> dict[str, str]:
    """Return the one state of each agent."""
    return {
        agent: visible_text(figure_of(screen, agent).only("state")) for agent in AGENTS
    }


def part_of(screen: Element, agent: str) -> Element:
    """Return the ruling or the argument of the agent."""
    if agent in JUDGES:
        candidates = screen.with_class("ruling")
        name = f"Ruling of {agent_title(agent)}"
    else:
        candidates = screen.only("arguments").with_tag("details")
        name = agent_title(agent)

    parts = [part for part in candidates if visible_text(part).startswith(name)]
    assert len(parts) == 1
    return parts[0]


def shown_fields(screen: Element, agent: str) -> Fields:
    """Return each label with its text, from the part of the agent."""
    part = part_of(screen, agent)
    labels = [visible_text(label) for label in part.with_tag("dt")]
    texts = [visible_text(text) for text in part.with_tag("dd")]
    return list(zip(labels, texts, strict=True))


def shown_verdicts(screen: Element) -> list[tuple[str, str]]:
    """Return each judge with the verdict beside its name."""
    return [
        (visible_text(verdict.with_tag("h3")[0]), visible_text(verdict.only("word")))
        for verdict in screen.with_class("verdict")
    ]


def expected_fields(agent: str, answer: dict[str, Any]) -> Fields:
    """Return what the part of the agent must show for this answer."""
    if agent in JUDGES:
        objection = answer["strongest_objection"]
        return [
            ("Main principle", answer["main_principle"]),
            *cited_fields("Reason", answer["reasons"], "reason"),
            ("Strongest objection", objection["objection"]),
            ("Answer to it", objection["answer"]),
            ("Doubt", answer["doubt"]),
        ]

    point_against = answer["strongest_point_against"]
    return [
        ("Position", answer["position"]),
        *cited_fields("Point", answer["argument"], "point"),
        ("Strongest point against", point_against["point"]),
        ("Answer to it", point_against["answer"]),
        ("Doubt", answer["doubt"]),
        ("Closing", answer["closing"]),
    ]


def cited_fields(label: str, items: list[dict[str, Any]], text_name: str) -> Fields:
    return [
        (f"{label} {num}", f"{item[text_name]} [{', '.join(item['facts'])}]")
        for num, item in enumerate(items, start=1)
    ]
