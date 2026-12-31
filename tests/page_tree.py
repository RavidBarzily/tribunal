"""Reads HTML into elements, so a test can look at one part of a page."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser

VOID_TAGS = {"base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "wbr"}


@dataclass(eq=False)
class Element:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    parent: "Element | None" = None
    children: list["Element | str"] = field(default_factory=list)

    def walk(self) -> Iterator["Element"]:
        """Give this element and all elements in it, in page order."""
        yield self
        for child in self.children:
            if isinstance(child, Element):
                yield from child.walk()

    def with_tag(self, *tags: str) -> list["Element"]:
        return [element for element in self.walk() if element.tag in tags]

    def with_class(self, name: str) -> list["Element"]:
        return [
            element
            for element in self.walk()
            if name in element.attrs.get("class", "").split()
        ]

    def only(self, class_name: str) -> "Element":
        """Return the one element with this class."""
        found = self.with_class(class_name)
        assert len(found) == 1, f"{len(found)} elements have the class {class_name}"
        return found[0]

    def with_id(self) -> dict[str, "Element"]:
        return {
            element.attrs["id"]: element
            for element in self.walk()
            if "id" in element.attrs
        }

    def is_closed(self) -> bool:
        """Tell whether a reader must click before this element is visible."""
        parent = self.parent
        while parent is not None:
            if parent.tag == "details" and "open" not in parent.attrs:
                return True
            parent = parent.parent
        return False


class TreeReader(HTMLParser):
    """Builds the elements, and refuses a tag that is not closed."""

    def __init__(self) -> None:
        super().__init__()
        self.root = Element("document")
        self._curr = self.root

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        element = Element(tag, values, self._curr)
        self._curr.children.append(element)
        if tag not in VOID_TAGS:
            self._curr = element

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        assert tag == self._curr.tag, f"</{tag}> closes <{self._curr.tag}>"
        assert self._curr.parent is not None
        self._curr = self._curr.parent

    def handle_data(self, data: str) -> None:
        self._curr.children.append(data)


def read_page(html: str) -> Element:
    reader = TreeReader()
    reader.feed(html)
    reader.close()
    assert reader._curr is reader.root, f"<{reader._curr.tag}> is not closed"
    return reader.root
