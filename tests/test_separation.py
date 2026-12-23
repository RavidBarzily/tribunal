"""R5 and behaviors 2 and 3: what each agent receives, and what it never sees."""

import json
import re
from pathlib import Path

from answers import (
    ADVOCATES,
    AGENTS,
    BROKEN_JSON,
    JUDGES,
    advocate_answer,
    answer_texts,
    mark,
    with_value,
)
from fake_client import Call, FakeClient, prompt_body
from run_helpers import (
    CASE_PATH,
    PROMPTS_DIR,
    case_background,
    case_facts,
    flat,
    make_client,
    numbered_case,
    read_arguments,
    run_case,
)

OTHER_CASE = """# Charge sheet: The broken bridge

## Case record

- **Defendant:** Ada Miller
- **What happened:** Ada Miller broke the only bridge to the village.
- **Question:** Was Ada Miller justified in breaking the bridge?

## Agreed factual record

- The river was rising.
- The bridge was old.
- Nobody was on the bridge.

## Open questions

- **Urgency:** Was there time to ask?
"""


def run_with_late_retry(tmp_path: Path, group: tuple[str, ...]) -> FakeClient:
    """Make the first agent retry after the rest of its group has answered."""
    late_agent, *other_agents = group
    client = make_client({late_agent: [BROKEN_JSON] * 2})

    def wait_for_others(call: Call) -> None:
        if call.agent != late_agent:
            return
        for agent in other_agents:
            client.finished[agent].wait(timeout=2)

    client.before_reply = wait_for_others
    run_case(tmp_path, client)
    assert len(client.calls_of(late_agent)) == 3
    return client


def assert_group_is_separate(client: FakeClient, group: tuple[str, ...]) -> None:
    group_calls = [call for call in client.calls if call.agent in group]
    for call in group_calls:
        received = call.system_prompt + call.user_message
        seen = [
            agent for agent in group if agent != call.agent and mark(agent) in received
        ]
        assert seen == [], f"{call.agent} received the answer of {seen}"


def test_agent_gets_own_prompt_and_case(tmp_path: Path) -> None:
    client = make_client()
    run_case(tmp_path, client)
    prompts = {agent: prompt_body(PROMPTS_DIR, agent) for agent in AGENTS}
    case_lines = CASE_PATH.read_text(encoding="utf-8").splitlines()

    for call in client.calls:
        received = call.system_prompt + call.user_message
        owners = [agent for agent, prompt in prompts.items() if prompt in received]
        assert owners == [call.agent]
        for line in case_lines:
            assert line.removeprefix("- ") in call.user_message
        for number, fact in enumerate(case_facts(), start=1):
            assert re.search(rf"\bF{number}\b.*{re.escape(fact)}", call.user_message)


def test_agent_input_is_exact(tmp_path: Path) -> None:
    client = make_client()
    run_case(tmp_path, client)
    case_text = numbered_case()
    all_arguments = {
        agent.replace("_", " "): advocate_answer(agent) for agent in ADVOCATES
    }

    for call in client.calls:
        assert call.system_prompt.strip() == prompt_body(PROMPTS_DIR, call.agent)
        assert call.user_message.startswith(case_text)
        arguments = read_arguments(call.user_message.removeprefix(case_text))
        expected = all_arguments if call.agent in JUDGES else {}
        assert len(arguments) == len(expected)
        assert dict(arguments) == expected


def test_judge_gets_four_arguments(tmp_path: Path) -> None:
    client = make_client()
    run_case(tmp_path, client)

    expected_texts: list[str] = []
    for agent in ADVOCATES:
        expected_texts.extend(answer_texts(advocate_answer(agent)))

    judge_calls = [call for call in client.calls if call.agent in JUDGES]
    assert len(judge_calls) == 3
    for call in judge_calls:
        missing = [text for text in expected_texts if text not in call.user_message]
        assert missing == []


def test_advocate_never_sees_argument(tmp_path: Path) -> None:
    client = run_with_late_retry(tmp_path, ADVOCATES)
    assert_group_is_separate(client, ADVOCATES)


def test_judge_never_sees_ruling(tmp_path: Path) -> None:
    client = run_with_late_retry(tmp_path, JUDGES)
    assert_group_is_separate(client, JUDGES)


def test_other_case_needs_no_code_change(tmp_path: Path) -> None:
    case_path = tmp_path / "charge_sheet.md"
    case_path.write_text(OTHER_CASE, encoding="utf-8")
    fact_path = ("argument", 0, "facts")
    cites_fourth_fact = with_value(advocate_answer("jon_snow"), fact_path, ["F4"])
    client = make_client({"jon_snow": [json.dumps(cites_fourth_fact)]})

    result = run_case(tmp_path, client, case_path=case_path)

    assert result.status == "COMPLETE"
    assert len(client.calls_of("jon_snow")) == 2
    screen = flat(result.screen)
    assert "Ada Miller broke the only bridge to the village." in screen
    assert "Nobody was on the bridge." in screen
    assert case_background() not in screen
