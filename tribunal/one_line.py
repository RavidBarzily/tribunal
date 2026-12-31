"""Puts a text on one line, so that only the app can start a line in protocol.md."""

import re

LINE_BREAK = re.compile("\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")


def one_line(text: str) -> str:
    """Replace each line break of any kind by a space, and change nothing else."""
    return LINE_BREAK.sub(" ", text)
