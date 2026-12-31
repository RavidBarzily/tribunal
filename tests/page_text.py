"""Reads the text that a visitor sees from the HTML of a page."""

from html.parser import HTMLParser

from run_helpers import flat

HIDDEN_TAGS = {"script", "style", "title"}
INLINE_TAGS = {"a", "b", "code", "em", "i", "small", "span", "strong", "td", "th"}


class PageReader(HTMLParser):
    """Collects the text a visitor sees, with a line break around each block."""

    def __init__(self) -> None:
        super().__init__()
        self.text = ""
        self._open_tag = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN_TAGS or tag == "pre":
            self._open_tag = tag
        self.text += " " if tag in INLINE_TAGS else "\n"

    def handle_endtag(self, tag: str) -> None:
        if tag == self._open_tag:
            self._open_tag = ""
        self.text += " " if tag in ("td", "th") else ""
        self.text += "" if tag in INLINE_TAGS else "\n"

    def handle_data(self, data: str) -> None:
        if self._open_tag in HIDDEN_TAGS:
            return
        # A browser keeps the line breaks of a text only inside <pre>.
        self.text += data if self._open_tag == "pre" else data.replace("\n", " ")


def page_lines(html: str) -> str:
    reader = PageReader()
    reader.feed(html)
    reader.close()
    return reader.text


def visible_text(html: str) -> str:
    return flat(page_lines(html))
