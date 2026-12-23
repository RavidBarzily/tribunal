# Tribunal

Seven AI agents examine one case: was Jon Snow justified in killing Daenerys
Targaryen? Four advocates argue, two for each side. Three judges then rule
separately, each from a different principle.

**Why:** one AI usually gives one answer, and can favor a side without saying
so. Here you compare how different viewpoints reason about the same act. The
app never combines the verdicts.

## How to run

You need Python 3.13 from [python.org](https://www.python.org/downloads/).
The first real run failed on a certificate error, and this build avoids it.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Create a file named `.env` in the project folder, and put your own
[OpenRouter](https://openrouter.ai) key after the name. Git ignores this file.

```text
OPENROUTER_API_KEY=
```

Then start a run, or run the tests. The tests need no key and no network.

```powershell
.venv\Scripts\python -m tribunal
.venv\Scripts\python -m pytest
```

**Free limit:** OpenRouter allows 50 free calls a day for an account that has
bought fewer than 10 credits. A run makes 7 to 21 calls.

## Sample result

From the COMPLETE run
[20261223-160310-5e2817](runs/20261223-160310-5e2817/protocol.md):

| | Judge A | Judge B | Judge C |
| --- | --- | --- | --- |
| Verdict | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |
| Main principle, shortened | No one may execute another on his own authority, without a lawful public process | An act is right when it prevents the greatest harm to everyone, counted fairly | Power must rest on people acting together, not on one person's violence |

The same case can give different verdicts in another run.

**My reading of this protocol:** Judge A's second reason says Jon killed "by
deception", but cites F6 and F7, which do not say that. The format check
cannot catch this. It checks that a cited fact exists, not that it supports
the reason.

## Where things are

| What | Where |
| --- | --- |
| Purpose and scope | [FRAMING.md](FRAMING.md) |
| How the decisions were made | [INTERVIEW.md](INTERVIEW.md) |
| Required behavior | [SPEC.md](SPEC.md) |
| Tests | [tests/](tests/) |
| What the tests catch and miss | [docs/broken-on-purpose.md](docs/broken-on-purpose.md) |
| Lessons from the work | [LESSONS.md](LESSONS.md) |
| Real runs, with protocol and budget | [runs/](runs/) |
| Case and prompts | [case/](case/), [prompts/](prompts/) |
| Model of each agent | [config.json](config.json) |

## Known limits

- The format is checked, not the truth. A reason can claim more than its
  facts say.
- All models run on one provider, Nvidia, through OpenRouter. If it is down,
  the main models and the backups can fail together.
- Retries are immediate. When a provider limits calls, all three attempts can
  fail within seconds.
- A judge on its backup model can share a model with another judge. The
  screen shows when a backup answered.
- The real client, the argument order and unexpected errors have no locked
  tests.
- Free models can be slow, limited or withdrawn. A call may take up to 300
  seconds.
