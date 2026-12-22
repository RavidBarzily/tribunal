# Plan: tests for turn 1, before any application code

## Context

SPEC.md section 6 says tests are written from the spec, before the code. This
step creates only those tests. The application code comes later and must match
the names in part 2. No application code, stub or existing file is touched.

## What changed since the approved version

The plan now matches SPEC.md as of commit 072a73c.

**Interface**
- `ModelReply` has a new field `model: str`, the name the provider reports.
- `budget.json` calls have a new field `requested_model`. `model` is the reported name, or null when no reply came (your decision). The protocol then shows "no answer" if the agent never got a reply.
- New `SetupError` in `tribunal/run.py`, with a list that names each missing prompt file or configuration entry.
- `run_id` has the form `20261222-143005-a1b2c3`: local date, time, six random hex characters.
- A total with every value missing is `{"value": null, "is_partial": true}`.

**New tests**

| Source | Test |
|---|---|
| Your model change | `test_reported_model_is_recorded` |
| Your decision on null | `test_no_reply_has_null_model` |
| Extra field | `test_extra_field` |
| Only spaces | `test_blank_field` |
| Text around the JSON | `test_text_around_json` |
| All values missing | `test_total_without_values_is_null` |
| Start command | `test_start_command_exists` |
| Run ID | `test_run_id_form`, `test_run_ids_differ` |
| Missing prompt or configuration | `test_missing_prompt_is_named`, `test_missing_config_is_named` |

**New file:** `tests/test_setup.py`, for the last three rows. **Removed:** the open questions, all answered.

## 1. Files to create (all under `tests/`)

| File | Purpose |
|---|---|
| `conftest.py` | Blocks network sockets, replaces the key variable with a fake value, gives paths to `case/` and `prompts/` |
| `fake_client.py` | Fake model client: plays scripted answers per agent and records every call |
| `answers.py` | Builds valid answers and each bad answer from section 6 |
| `run_helpers.py` | Runs one case in a temporary folder and reads the two output files |
| `test_charge_sheet.py` | Behavior 1 and fact numbering |
| `test_setup.py` | Missing prompt files and configuration entries, start command, run ID |
| `test_advocate_answer.py` | A1 to A3 |
| `test_judge_answer.py` | J1 to J3 |
| `test_run_flow.py` | Behaviors 2, 3, 6, 7, 8, 9, and R1, R4 |
| `test_separation.py` | R5: what each agent receives |
| `test_retry.py` | Behavior 5 and the retry note |
| `test_backup.py` | Backup model and the 60 second limit |
| `test_protocol.py` | `protocol.md`, R3 |
| `test_budget.py` | `budget.json`, R3 |
| `test_screen.py` | What the user sees, R2 |
| `test_no_key.py` | R6 |

The tests read the real `case/` and `prompts/` and never write there. Changed
cases, prompts, configuration and runs go to pytest's temporary folder.
Pytest 9.1.1 is already installed, so nothing needs installing.

## 2. What the tests will import (the code must match this)

SPEC.md leaves these names and formats open. **Approving the plan approves them.**

```python
# tribunal/charge_sheet.py
@dataclass
class ChargeSheet:
    background: str          # the "What happened" text, word for word
    facts: dict[str, str]    # {"F1": "Daenerys had claimed...", ...}

class ChargeSheetError(Exception):
    missing: list[str]       # from "defendant", "act", "question", "fact"

def load_charge_sheet(case_path: Path) -> ChargeSheet: ...

# tribunal/validation.py
class InvalidAnswer(Exception): ...   # its text names the broken format rule
def check_advocate(raw_text: str, fact_ids: set[str]) -> dict[str, Any]: ...
def check_judge(raw_text: str, fact_ids: set[str]) -> dict[str, Any]: ...

# tribunal/model_client.py
CALL_TIMEOUT_SECONDS: float = 60      # read at call time, so a test can shorten it

@dataclass
class ModelReply:
    text: str
    model: str               # the name the provider reports
    input_tokens: int | None
    output_tokens: int | None
    cost: float | None

class ModelUnavailable(Exception): ...   # the provider returned an error

class ModelClient(Protocol):
    def complete(self, model: str, system_prompt: str, user_message: str) -> ModelReply: ...

# tribunal/run.py
class SetupError(Exception):
    missing: list[str]       # such as "prompt: judge_b", "config: judge_b", "config: judge_b.backup"

@dataclass
class RunResult:
    status: str       # "COMPLETE" or "INCOMPLETE"
    run_dir: Path     # runs/<run_id>, such as runs/20261222-143005-a1b2c3
    screen: str       # the full text the command line prints

def run_tribunal(case_path: Path, prompts_dir: Path, config_path: Path,
                 runs_dir: Path, client: ModelClient) -> RunResult: ...
```

Rules that go with these names:

- The client is synchronous and calls run in threads. The runner, not the client, enforces the 60 seconds as a total limit.
- `system_prompt` holds the agent's prompt. `user_message` holds the case material. A retry note is added at the end of `user_message`.
- "Act" in behavior 1 means the "What happened" line. A label with no text after it counts as missing.
- `run_tribunal` raises `ChargeSheetError` or `SetupError` before any call.
- "Main or backup" follows the requested model. The model name shown is always the reported one, or "no answer".
- `python -m tribunal` needs the file `tribunal/__main__.py`.

Data shapes:

```text
config.json   {"agents": {"jon_snow": {"main": "model-x", "backup": "model-y"}, ...}}

budget.json   {"calls":  [{"agent", "requested_model", "model", "input_tokens",
                           "output_tokens", "cost", "duration_seconds"}, ...],
               "totals": {"input_tokens": {"value": 10, "is_partial": false},
                          "output_tokens": ..., "cost": ..., "duration_seconds": ...}}
              every value missing: {"value": null, "is_partial": true}

protocol.md   one table row per agent:
              | agent | model | main or backup | prompt version | attempts | failure reason |
              hidden verdicts and hidden arguments carry the words "not shown"
```

"Side by side" is tested as: one line of text holds all three verdicts.

## 3. Tests

"B" is a behavior number in section 3. "S" is a section.

| ID | Test | Code mistake that makes it fail |
|---|---|---|
| B1 | `test_real_case_has_eight_facts` | Facts are skipped, or open questions are counted as facts |
| S2 | `test_facts_keep_order_and_text` | Wrong numbering, or text damaged by wrong file encoding |
| B1 | `test_missing_part_is_named` (4 parts, absent and blank) | A missing part is not checked or not named |
| B1 | `test_all_missing_parts_are_named` | The check stops at the first missing part |
| B1 | `test_incomplete_case_makes_no_call` | The case is checked after the advocates start |
| B1 | `test_missing_prompt_is_named` (no call made) | The run starts with six agents, or the error names nothing |
| B1 | `test_missing_config_is_named` (whole entry, main, backup; no call made) | A missing backup is noticed only when it is needed |
| S2 | `test_start_command_exists` (`tribunal.__main__` is found, not run) | `python -m tribunal` cannot start |
| S2 | `test_run_id_form` | No start date and time, or no random part |
| S2 | `test_run_ids_differ` (five quick runs) | Two runs in the same second share a folder |
| A1 | `test_advocate_valid_answer` | The check rejects correct answers |
| A1 | `test_advocate_missing_field` (each field) | A field is not checked |
| A1 | `test_advocate_empty_field` (each field, inner ones too) | Only presence is checked |
| A2 | `test_advocate_point_count` (2 and 4) | "At least 3" is used instead of exactly 3 |
| A2 | `test_advocate_bad_facts` (none, F99, F1 with F99) | Only one real fact is required, so an invented one passes |
| A3 | `test_closing_limit` (120 valid, 121 invalid) | Off by one, or characters are counted |
| S6 | `test_unreadable_answer` (prose, broken JSON, empty; both roles) | A parse error crashes the run or is accepted |
| S6 | `test_wrong_json_type` (list, text in place of the points) | A type error escapes instead of `InvalidAnswer` |
| S4 | `test_extra_field` (top level and inner; both roles) | Only the required fields are checked |
| S4 | `test_blank_field` (each text field; both roles) | Spaces count as text |
| S4 | `test_text_around_json` (before, after, around a fence; both roles) | The code picks the JSON out of the prose |
| S7 | `test_code_fence` (valid accepted, invalid rejected) | The fence is not removed, or skips the check |
| J1 | `test_allowed_verdicts` (both) | One allowed verdict is rejected |
| J1 | `test_other_verdicts` (GUILTY, lower case, extra words) | A loose match, such as "contains JUSTIFIED" |
| J2 | `test_judge_missing_field`, `test_judge_empty_field` | A field, or the objection's answer, is not checked |
| J3 | `test_reason_count` (1 invalid; 2 and 3 valid) | Wrong minimum, or "exactly 2" |
| J3 | `test_judge_bad_facts` (none, F99, F1 with F99) | Only the first reason is checked |
| B2 | `test_advocates_run_together` | Calls run one after another |
| B3 | `test_judges_run_together` | Calls run one after another |
| B3 | `test_judges_wait_for_advocates` | Judges start before all four arguments are valid |
| R1, B9 | `test_complete_run` (4 arguments, 3 verdicts) | Wrong status or a lost answer |
| B6 | `test_failed_advocate_stops_judges` | Judges rule on three arguments |
| B7 | `test_failed_judge_is_incomplete` | Two verdicts count as COMPLETE |
| R4 | `test_call_limit` (all succeed on attempt 3: 21 calls) | Too many or too few attempts |
| B8 | `test_new_run_starts_from_zero` | Cached answers, or an earlier run is overwritten |
| B2, B3 | `test_agent_gets_own_prompt_and_case` | A wrong prompt, or facts sent without numbers |
| B3 | `test_judge_gets_four_arguments` | An argument is dropped |
| R5 | `test_advocate_never_sees_argument` (also on a late retry) | Shared message history between advocates |
| R5 | `test_judge_never_sees_ruling` (also on a late retry) | Shared message history between judges |
| S5 | `test_other_case_needs_no_code_change` (3 facts, F4 invalid) | Case content or fact count is written in the code |
| B5 | `test_success_on_third_attempt` | Fewer than two retries |
| B5 | `test_fails_after_three_attempts` | Endless or extra retries |
| B5 | `test_note_names_broken_rule` | No note, or the same note for every error |
| B5 | `test_note_has_no_content` | The note repeats the answer, its verdict or another agent |
| B5 | `test_no_note_after_unavailable` | A note is added when no format rule was broken |
| S5 | `test_backup_after_provider_error` | The backup is not used |
| S5 | `test_agent_stays_on_backup` | The agent returns to the main model |
| S5 | `test_backup_only_for_one_agent` | One failure moves all agents to the backup |
| S5 | `test_no_backup_after_invalid_answer` | An unwanted answer triggers the backup |
| S5 | `test_unavailable_uses_an_attempt` | The backup gets three new attempts |
| S5 | `test_slow_call_fails` (real hanging call, short limit) | No total time limit |
| S5 | `test_time_limit_is_sixty` | The limit has another value |
| S5 | `test_model_comes_from_config` | A model name is written in the code |
| R3 | `test_both_files_exist` (complete, advocate failed, judge failed) | Files are written only on success |
| S2 | `test_protocol_has_all_parts` | A part, ruling or argument is missing or shortened |
| S2 | `test_protocol_background_is_exact` | Text is summarized or its characters are damaged |
| S2 | `test_protocol_agent_rows` (model, version, attempts, failure) | A wrong or fixed value is recorded |
| B7 | `test_hidden_verdicts_are_marked` | Valid verdicts are lost or not marked |
| S3 | `test_hidden_arguments_are_marked` (advocate failed) | Valid arguments are lost or not marked |
| S5 | `test_protocol_and_screen_name_backup` | A silent model switch |
| S5 | `test_reported_model_is_recorded` (reported differs from requested; protocol, screen, budget) | The requested name is recorded as the one that answered |
| S2 | `test_no_reply_has_null_model` (budget null, protocol "no answer") | The requested name is shown for a model that never answered |
| S2 | `test_budget_lists_every_call` | Failed or retried calls are left out |
| S2 | `test_budget_totals` | Wrong sums, or a full total marked partial |
| S2 | `test_free_call_costs_zero` | 0 is treated as missing and becomes null |
| S2 | `test_missing_value_is_null` (each value; total partial) | Missing becomes 0 |
| S2 | `test_total_without_values_is_null` | The sum of nothing is written as 0 |
| S3 | `test_screen_order` | Arguments come before the reasons |
| S3 | `test_verdicts_side_by_side` | Verdicts are listed one below another |
| B7 | `test_screen_after_judge_fails` (background, judge named, 4 arguments, no ruling) | A verdict or reason leaks, or the arguments vanish too |
| S3 | `test_screen_after_advocate_fails` (background, advocate named, no argument) | The screen shows three arguments, one side more than the other |
| R2 | `test_no_combined_verdict` (3-0 and 2-1; screen and both files) | A majority, count, winner or final verdict is printed |
| R6 | `test_key_not_in_output` (error text holds the fake key; files, screen, logs) | Provider errors are copied without removing the key |
| R6 | `test_no_key_in_code` (scan `.py` files for the `sk-or-` pattern) | A key is pasted into the code |

## 4. What the tests cannot check, and how you check it

| Item | Your check |
|---|---|
| Reasons are true to the facts | Read one full protocol and compare each cited fact with the charge sheet |
| R2, steering in other words | The test only knows a list of words. Read the screen of a 2-1 run and ask whether it favors a side |
| R6, your real key | Tests never see it. After a real run, search `runs/` and the logs for the first characters of your key |
| Retry note, any comment on content | Read the text of each note in the code once |
| Real OpenRouter client: errors, reported model, tokens, cost, timeout | Do one real run. Then put a false model name in the configuration and check that the backup answers and is named |
| All calls go through one client module | Search the code for `openrouter`; only `model_client.py` should call it |
| `python -m tribunal` runs and prints the screen text (a test would need `.env` and the network) | Run it once in PowerShell and check that quotes such as ’ look right |
| Tests really catch mistakes | Break the code once per criterion, as section 6 says |

## 5. Open questions

None.

## Verification

Run once, at the end, from the project folder:

`python -m pytest tests -p no:cacheprovider`

- The cache option stops pytest from creating a folder outside `tests/`.
- Expected: every test file stops with `ModuleNotFoundError: No module named 'tribunal'`. Pytest reports these as collection errors, one per file, not one per test.
- Limit of this check: it proves the files load up to the missing module. It cannot prove that the test logic is right. That is first shown when the code exists.
- I will show the real output, then stop. No commit.
- Two failed attempts at one problem, or any need to change an existing file: I stop and ask.
