"""Reads the text that a visitor sees from a page, or from one part of it."""

from page_tree import Element, read_page
from run_helpers import flat

# A picture is hidden too, because the letters in it are not text of the page.
HIDDEN_TAGS = {"script", "style", "svg", "title"}
INLINE_TAGS = {"b", "code", "em", "i", "small", "span", "strong", "td", "th"}


def page_lines(source: str | Element) -> str:
    """Return the text with a line break around each block."""
    return node_text(read_page(source) if isinstance(source, str) else source)


def visible_text(source: str | Element) -> str:
    return flat(page_lines(source))


def node_text(node: Element | str, is_pre: bool = False) -> str:
    if isinstance(node, str):
        # A browser keeps the line breaks of a text only inside <pre>.
        return node if is_pre else node.replace("\n", " ")
    if node.tag in HIDDEN_TAGS:
        return " "

    is_pre = is_pre or node.tag == "pre"
    text = "".join(node_text(child, is_pre) for child in node.children)
    if node.tag == "a":
        # A link can stand inside a sentence, so it adds no space.
        return text
    if node.tag in ("td", "th"):
        return f" {text} "
    return f" {text}" if node.tag in INLINE_TAGS else f"\n{text}\n"
