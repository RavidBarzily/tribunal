"""Serves the public page: python -m tribunal.web_server"""

import logging
import os
import sys
import time
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs

from tribunal.neon_database import NeonDatabase
from tribunal.project_run import RUNS_DIR, MissingKey, make_client, run_project_case
from tribunal.web_page import TribunalPage

LOCAL_PORT = "8000"

logger = logging.getLogger(__name__)


class PageHandler(BaseHTTPRequestHandler):
    """Answers one request. The server holds the page."""

    def do_GET(self) -> None:
        path, _, query = self.path.partition("?")
        if path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        refusal = parse_qs(query).get("refused", [""])[0]
        # A model can return a character that UTF-8 cannot hold. It is kept as code.
        content = self.server.page.show(refusal).encode("utf-8", "backslashreplace")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        if self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        refusal = self.server.page.press(self.headers, self.client_address[0])
        # A redirect lets the visitor reload the page without a second press.
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", f"/?refused={refusal}" if refusal else "/")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        """Log nothing, because every line would hold the visitor's address."""


class PageServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], page: TribunalPage) -> None:
        super().__init__(server_address, PageHandler)
        self.page = page

    def handle_error(self, request: Any, client_address: Any) -> None:
        """Log the error without the address, which Python prints by default."""
        logger.error("Answering a request failed: %s", type(sys.exception()).__name__)


def find_server_address() -> tuple[str, int]:
    """Listen to everyone on Render, and only to this computer in a local run."""
    host = "0.0.0.0" if "RENDER" in os.environ else "127.0.0.1"
    return host, int(os.environ.get("PORT", LOCAL_PORT))


def main() -> int:
    """Serve the page until the process is stopped, and return the exit code."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        client = make_client()
        page = TribunalPage(
            partial(run_project_case, client),
            RUNS_DIR,
            client.read_free_requests,
            NeonDatabase(),
            time.time,
        )
        host, port = find_server_address()
        server = PageServer((host, port), page)
    except (MissingKey, OSError, ValueError) as error:
        logger.error("The server did not start: %s", error)
        return 1

    with server:
        logger.info("The page is on http://%s:%d", host, port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            logger.info("The server was stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
