"""Sends the answers that the public page and the preview have in common."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from typing import Any


class HtmlHandler(BaseHTTPRequestHandler):
    def send_html(self, html: str) -> None:
        # A model can return a character that UTF-8 cannot hold. It is kept as code.
        content = html.encode("utf-8", "backslashreplace")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def send_redirect(self, address: str) -> None:
        """Lead to a page that the visitor can reload without a second press."""
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", address)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        """Log nothing, because every line would hold the visitor's address."""
