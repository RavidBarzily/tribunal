"""Shows the three screens with made-up answers: python -m tribunal.preview"""

import json
import logging
import sys
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from typing import Any

from tribunal.agent_run import AgentRun, CallRecord
from tribunal.charge_sheet import ChargeSheetError, load_charge_sheet
from tribunal.html_handler import HtmlHandler
from tribunal.last_trial import LastTrial
from tribunal.page_html import PageState, build_page
from tribunal.page_labels import load_labels
from tribunal.page_scene import read_asset
from tribunal.progress import TrialProgress
from tribunal.project_run import CASE_PATH, CONFIG_PATH, PROMPTS_DIR
from tribunal.report_parts import CaseRun
from tribunal.run import SetupError
from tribunal.setup import Agent, load_agents
from tribunal.trial_view import view_of_run

# Only this computer can reach the preview, also on a server.
HOST = "127.0.0.1"
PORT = 8001
PREVIEW = "This is a preview. Its answers are made up."
RUN_ID = "20270102-160310Z-000000"

logger = logging.getLogger(__name__)


class PreviewHandler(HtmlHandler):
    def do_GET(self) -> None:
        if self.path in self.server.pages:
            self.send_html(self.server.pages[self.path])
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        """Start nothing, and lead back to the same screen."""
        if self.path in self.server.pages:
            self.send_redirect(self.path)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)


class PreviewServer(ThreadingHTTPServer):
    def __init__(self, port: int, pages: dict[str, str]) -> None:
        super().__init__((HOST, port), PreviewHandler)
        self.pages = pages


def make_server(port: int) -> PreviewServer:
    return PreviewServer(port, build_previews())


def build_previews() -> dict[str, str]:
    """Return the HTML of each screen by its address."""
    agents, missing = load_agents(PROMPTS_DIR, CONFIG_PATH)
    if missing:
        raise SetupError(missing)
    answers = json.loads(read_asset("preview_answers.json"))
    judges = [agent for agent in agents if agent.is_judge]

    last = LastTrial(view_of_run(make_run(agents, answers)))
    failed_view = view_of_run(make_run(agents, answers, failed_agent=judges[1]))
    states = {
        "/finished": PageState(last),
        "/running": PageState(last, make_progress(agents, answers)),
        "/failed": PageState(last, failed_trial=failed_view),
    }
    labels = load_labels(CASE_PATH, PROMPTS_DIR)
    return {
        address: build_page(state, labels, [PREVIEW], address)
        for address, state in states.items()
    }


def make_run(
    agents: list[Agent], answers: dict[str, Any], failed_agent: Agent | None = None
) -> CaseRun:
    """Return a run that never happened. The failed agent has no answer."""
    agent_runs = [
        failed_run(agent) if agent is failed_agent else answered_run(agent, answers)
        for agent in agents
    ]
    advocates = [item for item in agent_runs if not item.agent.is_judge]
    judges = [item for item in agent_runs if item.agent.is_judge]
    return CaseRun(RUN_ID, load_charge_sheet(CASE_PATH), advocates, judges)


def answered_run(agent: Agent, answers: dict[str, Any]) -> AgentRun:
    call = CallRecord(agent.name, agent.main_model, agent.main_model)
    return AgentRun(agent, [call], answer=answers[agent.name])


def failed_run(agent: Agent) -> AgentRun:
    return AgentRun(agent, [CallRecord(agent.name, agent.backup_model)])


def make_progress(agents: list[Agent], answers: dict[str, Any]) -> TrialProgress:
    """Show the first and last advocate as done, and the other two at work."""
    advocates = [agent for agent in agents if not agent.is_judge]
    progress = TrialProgress()
    for agent in advocates[1:-1]:
        progress.start(agent)
    for agent in (advocates[0], advocates[-1]):
        progress.finish(answered_run(agent, answers))
    return progress


def main() -> int:
    """Serve the preview until the process is stopped, and return the exit code."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        server = make_server(PORT)
    except (ChargeSheetError, SetupError, OSError, ValueError, KeyError) as error:
        logger.error("The preview did not start: %s: %s", type(error).__name__, error)
        return 1

    with server:
        for address in server.pages:
            logger.info("Open http://%s:%d%s", HOST, PORT, address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            logger.info("The preview was stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
