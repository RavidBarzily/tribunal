# Turn 1 application code, in two parts

All files are new and under `tribunal/`. No new dependency: the standard library is enough. python-dotenv waits for the client step.

## Decide first
1. **Part 1 cannot run the charge sheet tests.** `test_charge_sheet.py` imports `run_helpers.py`, which imports `tribunal.run` (part 2). I suggest checking the reader in part 1 with a read-only command, and running its tests in part 2. I will not add a stub.
2. **`test_start_command_exists` needs `__main__.py`, which needs the real client.** Without the client, that file would exist only to pass the test. I suggest leaving it out, so this one test stays red until the client step. The alternative is a command that says "client not written yet" and exits with an error.
3. **SPEC section 5 says a new case changes only `case/` and `prompts/`.** The config is keyed by advocate name, so new advocates also need new config keys. I suggest accepting this and correcting SPEC.md later.

## Part 1: reader and validation
- `__init__.py`: empty package marker.
- `charge_sheet.py`: `load_charge_sheet`, `ChargeSheet`, `ChargeSheetError`. It adds one field to the approved interface, `numbered_text`: the full sheet with F1, F2 and so on, which the agents receive.
- `validation.py`: `check_advocate`, `check_judge`, `InvalidAnswer`, and shared helpers for the fence, JSON, exact fields, texts and cited facts. Error texts name the rule and never quote the model.
- **Must pass:** all of `test_advocate_answer.py` and `test_judge_answer.py`. Then I stop for your review.

## Part 2: the run
- `model_client.py`: `ModelReply`, `ModelUnavailable`, the `ModelClient` interface and the 60 second constant. No OpenRouter code.
- `setup.py`: `load_agents` reads the prompts, versions and config, and lists what is missing. Agent names come from the files, never from code.
- `agent_run.py`: `run_agent` (three attempts, retry note, switch to backup), `call_with_limit` (time limit), and removal of the key from error texts.
- `run.py`: `run_tribunal`, `RunResult`, `SetupError`, the run ID, and advocates then judges, each group in parallel.
- `report_parts.py`: text blocks shared by screen and protocol (background, verdict row, ruling, argument).
- `protocol.py`: `build_protocol`. `budget.py`: `build_budget`. `screen.py`: `build_screen`.
- **Must pass:** every test file, except the one test in decision 2. Then I stop for your review.

## Choices SPEC.md leaves open (approving the plan accepts these)
- **Argument order:** alphabetical for every judge and on the screen. This puts both prosecution advocates first, which could influence judges.
- **Retry note:** sent only right after an invalid answer. If the next call is unavailable, the backup gets no note. If several rules are broken, the note names the first one found.
- **Failure reasons:** the protocol lists every failed attempt, even if the agent later succeeded. The text of invalid answers is not saved.
- **Screen:** a last section lists the model behind each agent, also in an INCOMPLETE run. It names a failed agent, but the reason is only in the protocol.
- **Protocol rows:** judges that never ran show "no answer", 0 attempts and "not run". An agent with no reply shows main or backup by its last request.
- **Closing length:** any whitespace separates words, so a double space adds no word.
- **Repeated JSON field:** invalid, because Python would silently keep only the last verdict.
- **Setup problems:** an unreadable config file, a prompt with no version, or a count other than 4 advocates and 3 judges stops the run and is named.
- **Slow calls:** after 60 seconds the run moves on, but Python may close late while the old call ends. The client step should add its own network timeout.
- **Unexpected code errors:** these stop the run loudly, possibly without output files. Only `ModelUnavailable` and timeouts count as failed calls.

## Checks
- `python -m pytest <files> -p no:cacheprovider` after each part, and I show the real output.
- I check the CLAUDE.md size limits (30 lines, 200 lines, three levels) before showing each file.
- No commit, no `.env`, no real model call, no subagents. I stop after two failed attempts at one problem.
