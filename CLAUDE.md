# Tribunal

Seven AI agents examine one case: four advocates argue, then three judges
each give a separate verdict. Read FRAMING.md for the purpose and scope.

## Never
- Never combine the three verdicts. The user is here to compare them.
- Never change a prompt, fact or setting to push an agent toward a
  verdict. It would make the result fake.
- Never hide a failed model call. Show it and record it as a failure.
- Never open, read, print or log .env or any key. The app loads keys with
  python-dotenv. Refer to keys by name only.

## Process
- Before changing files, show a plan that lists each file and what will
  change in it. Wait for my approval.
- Change only the files in the approved plan.
- If the spec does not define a behavior, an output format or a case fact,
  stop and ask. Do not guess.
- Do not commit. I review and commit myself.

## Python standards
### Structure
- A function does one job and is at most 30 lines. A file covers one
  responsibility and is at most 200 lines.
- Code that appears twice becomes a function.
- Use a class only when two or more functions share the same data.
- Do not add parameters, classes or options that the spec does not need.

### Names
- snake_case for variables and functions, PascalCase for classes.
- One to three words that say what the value holds: curr_max, judge_name.
- Allowed short forms: curr, prev, max, min, idx, num. Write other words
  in full.
- Loop indexes are i, j, k, in that order. No other single-letter names.
- Booleans start with is_ or has_: is_valid.

### Readability
- No nested comprehensions, and no lambda inside map or filter.
- At most three levels of indentation inside a function.
- Type hints on every function parameter and return value.
- PEP 8 spacing, with a blank line between separate blocks.
- A comment explains why, never what, and is one line long.

### Efficiency
- No nested loop where a dict or set gives the same result.
- Compute a value once and reuse it.
- Run model calls that do not depend on each other in parallel.
- Between equally efficient versions, choose the one a junior reads faster.

### Errors
- Wrap file and network calls in try/except. Catch the specific error.
- Log which step failed and the reason, with the logging module, not print.
- Never use a bare except or return an empty value to hide a failure.
- Use finally only to close a file or a connection.

### Project
- Case content (charge sheet, profiles) lives in files, not in code.
- Ask before adding a dependency. python-dotenv, pg8000, pytest-cov and
  ruff are approved.

## Validation
- Check the format of every model answer in code before showing it. An
  answer that fails the check is recorded as a failure.
- Write tests from SPEC.md, not from the existing code.
- Never weaken or delete a test to make it pass.

## CI gate
A change reaches main only through a pull request with a green "tests" check.
Run both commands before you report work as done, and show the results:

```powershell
.\.venv\Scripts\python.exe -m ruff format --check tribunal tests
.\.venv\Scripts\python.exe -m pytest --cov=tribunal --cov-report=term-missing --cov-fail-under=85
```

- Coverage floor: 85%. If coverage is below it, stop and tell me.
- Do not write tests only to raise coverage. Tests come from SPEC.md.
- Secrets check: no tracked .env, and no OpenRouter key or postgres URL with a
  password in a tracked file outside tests/.
- Fixed files check: a pull request changes nothing under case/, and only adds
  new files under runs/.
- Never lower the floor, edit the workflow or weaken a test to pass the gate.

## Lessons
Read LESSONS.md before starting. When I correct you, propose one line for
it: the rule, and why.