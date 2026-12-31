"""Builds the parts of a finished trial: facts, verdicts, rulings and arguments."""

import re
from html import escape

from tribunal.page_labels import PageLabels
from tribunal.page_scene import answered_by, draw_agent, group_by_side
from tribunal.report_parts import AnswerField
from tribunal.trial_view import AgentResult, TrialView

FACT_ID = re.compile(r"\bF\d+\b")
# The objection, its answer and the doubt are the last three texts of a ruling.
NUM_CLOSED_FIELDS = 3


class TrialParts:
    """The parts of one trial. The prefix keeps its link targets apart from others."""

    def __init__(self, view: TrialView, labels: PageLabels, prefix: str) -> None:
        self._view = view
        self._labels = labels
        self._prefix = prefix

    def facts(self) -> str:
        items = [
            f'<li id="{self._fact_target(fact_id)}"><b>{fact_id}</b>'
            f"<span>{escape(fact)}</span></li>"
            for fact_id, fact in self._view.facts.items()
        ]
        return "\n".join(
            [
                f'<section class="floor" id="{self._prefix}-facts"><div class="wrap">',
                '<h2 class="part">Case background</h2>',
                f'<p class="background">{escape(self._view.background)}</p>',
                '<ul class="facts">',
                *items,
                "</ul></div></section>",
            ]
        )

    def judgment(self) -> str:
        """Return the verdicts side by side, the jump links and the rulings."""
        judges = self._view.judges
        return "\n".join(
            [
                '<section class="wrap judgment"><h2 class="part">Verdicts</h2>',
                '<div class="verdicts">',
                *[self._verdict(judge) for judge in judges],
                "</div>",
                self._jump_links(judges),
                '<div class="rulings">',
                *[self._ruling(judge) for judge in judges],
                "</div></section>",
            ]
        )

    def arguments(self) -> str:
        lines = [
            f'<section class="wrap arguments" id="{self._prefix}-arguments">',
            '<h2 class="part">Arguments</h2>',
        ]
        for side, advocates in group_by_side(self._view.advocates, self._labels):
            if side != "":
                lines.append(f'<h3 class="side">{side.title()}</h3>')
            lines.extend(self._argument(advocate) for advocate in advocates)
        return "\n".join([*lines, "</section>"])

    def _verdict(self, judge: AgentResult) -> str:
        return (
            f'<div class="verdict">{draw_agent(judge.agent)}'
            f"<h3>{escape(judge.agent.title)}</h3>"
            f'<p class="lens">{self._label_spans(judge)}</p>'
            f'<p class="word">{escape(judge.verdict)}</p></div>'
        )

    def _jump_links(self, judges: list[AgentResult]) -> str:
        targets = {self._ruling_target(judge): short_name(judge) for judge in judges}
        targets |= {
            f"{self._prefix}-arguments": "Arguments",
            f"{self._prefix}-facts": "Facts",
        }
        links = [f'<a href="#{target}">{name}</a>' for target, name in targets.items()]
        return "\n".join(
            ['<nav class="jump" aria-label="Parts of this trial">', *links, "</nav>"]
        )

    def _ruling(self, judge: AgentResult) -> str:
        open_fields = judge.fields[:-NUM_CLOSED_FIELDS]
        closed_fields = judge.fields[-NUM_CLOSED_FIELDS:]
        return "\n".join(
            [
                f'<article class="ruling" id="{self._ruling_target(judge)}">',
                f"<h4>Ruling of {escape(judge.agent.title)}</h4>",
                self._field_list(open_fields),
                '<details class="more">',
                "<summary>Objection, answer and doubt</summary>",
                self._field_list(closed_fields),
                "</details>",
                model_line(judge),
                "</article>",
            ]
        )

    def _argument(self, advocate: AgentResult) -> str:
        return (
            f"<details><summary>{draw_agent(advocate.agent)}"
            f"<span><b>{escape(advocate.agent.title)}</b>"
            f"{self._label_spans(advocate)}</span></summary>\n"
            f'<div class="body">{self._field_list(advocate.fields)}\n'
            f"{model_line(advocate)}</div></details>"
        )

    def _label_spans(self, result: AgentResult) -> str:
        lines = self._labels.label_lines(result.agent)
        return " ".join(f"<span>{escape(line)}</span>" for line in lines)

    def _field_list(self, fields: list[AnswerField]) -> str:
        items = [
            f"<dt>{item.label}</dt><dd>{self._link_facts(item.text)}"
            f"{self._cites(item.facts)}</dd>"
            for item in fields
        ]
        return "\n".join(["<dl>", *items, "</dl>"])

    def _cites(self, facts: list[str]) -> str:
        if not facts:
            return ""
        return f' <span class="cites">[{self._link_facts(", ".join(facts))}]</span>'

    def _link_facts(self, text: str) -> str:
        """Return the text as HTML, with a link at each fact that exists."""
        # Escaping comes first. It adds no text that looks like a fact ID.
        return FACT_ID.sub(self._fact_link, escape(text))

    def _fact_link(self, match: re.Match[str]) -> str:
        fact_id = match.group()
        if fact_id not in self._view.facts:
            return fact_id
        return f'<a href="#{self._fact_target(fact_id)}">{fact_id}</a>'

    def _fact_target(self, fact_id: str) -> str:
        return f"{self._prefix}-{fact_id.lower()}"

    def _ruling_target(self, judge: AgentResult) -> str:
        return f"{self._prefix}-ruling-{judge.agent.name}"


def short_name(judge: AgentResult) -> str:
    return escape(judge.agent.title.replace("Judge", "Ruling"))


def model_line(result: AgentResult) -> str:
    text = answered_by(result)
    return f'<p class="model">{text[0].upper()}{text[1:]}</p>'
