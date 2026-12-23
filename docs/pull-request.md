# Tribunal, version 1: seven agents examine one case

## What was built

A command line app, started with `python -m tribunal`. Four advocates argue
one case, two for each side. Three judges then rule separately, each from a
different principle. The app shows the verdicts side by side and never
combines them.

- Every answer is checked in code. A failed or invalid one is retried up to
  two times.
- Each agent has a main model and a backup, named in `config.json`. The
  screen and the protocol say which model answered.
- Every run that reaches a model call writes `protocol.md` and `budget.json`.

The database and the web page were cut from version 1, because they are not
needed to compare the verdicts.

## Evidence

- **Tests:** 301 pass. They use a fake client and never call a real model.
- **Broken on purpose:** one mistake for each of the 12 criteria, and two for
  R5. The tests caught every one. Nine extra mistakes were not caught. See
  [broken-on-purpose.md](broken-on-purpose.md).
- **Real runs:** three, all kept in `runs/`.

| Run | Status | What happened |
| --- | --- | --- |
| `20261223-151821-7ee66f` | INCOMPLETE | Every call failed on a certificate error |
| `20261223-152044-c0e93f` | INCOMPLETE | Three advocates passed the 60 second limit, then the backup refused with error 429 |
| `20261223-160310-5e2817` | COMPLETE | Seven valid answers from the main models, in 8 calls, at cost 0 |

After the second run the limit became 300 seconds, hidden reasoning was
turned off and the models were changed. In the third run, one closing was
over 120 words. The check rejected it, and the retry was valid.

## What I checked myself

- I searched all 6 files in `runs/` for my real key, and found it in none.
- I read the protocol of the COMPLETE run. Judge A's second reason says Jon
  killed "by deception", but it cites F6 and F7, which do not say that. The
  format check cannot catch this.

## What is still untested

- The real client has no locked tests: errors, missing values, the network
  timeout and the reasoning setting. It was checked with a scratch script and
  used in the real runs.
- `__main__.py` has no locked tests beyond a check that it exists.
- The argument order has no locked test.
- Unexpected errors in one agent have no locked test.
- The test for combined verdicts knows a list of words. Steering in other
  words would pass.
- No real run has finished on a backup model.
- No test can check that a reason is true to the facts it cites.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
