# Tribunal

Seven AI agents examine one case: was Jon Snow justified in killing Daenerys
Targaryen? Four advocates argue, two for each side. Three judges then rule
separately, each from a different principle.

**Why:** one AI usually gives one answer, and can favor a side without saying
so. Here you compare how different viewpoints reason about the same act. The
app never combines the verdicts.

**Public page:** <https://tribunal-ctxc.onrender.com/>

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

Before a pull request, run the two checks:

```powershell
.venv\Scripts\python -m ruff format --check tribunal tests
.venv\Scripts\python -m pytest --cov=tribunal --cov-report=term-missing --cov-fail-under=85
```

CI runs its checks on every pull request and blocks the merge when one fails.

**Free limit:** OpenRouter allows 50 free calls a day for an account that has
bought fewer than 10 credits. A run makes 7 to 21 calls.

## The public page

The page has one button that starts a live trial. It always shows the last
complete trial. Each address can start 2 trials a day.

### On your computer

```powershell
.venv\Scripts\python -m tribunal.web_server
```

Then open <http://127.0.0.1:8000>. Only your computer can reach it. A trial
started here uses your free calls and writes its files to `runs/`.

The page also works without a database. It then says that the database cannot
be read, and shows the newest complete trial in `runs/`. To use one, add its
address to `.env`. Do not use the address of the deployed page, because your
local trials would appear there.

```text
DATABASE_URL=
```

### Preview of the design

```powershell
.\.venv\Scripts\python.exe -m tribunal.preview
```

It shows the page with made-up answers, only on your computer:

- <http://127.0.0.1:8001/finished>
- <http://127.0.0.1:8001/running>
- <http://127.0.0.1:8001/failed>

It needs no key, no network and no database, and makes no model call. Its button
starts nothing. Stop it with Ctrl+C.

### On Render

1. Create a free [Neon](https://neon.com) project in Frankfurt and copy its
   connection string. Use its copy button, because the password on screen is
   masked. The app creates its own table.
2. In [Render](https://render.com), choose New, then Blueprint, and connect
   this repository. Render reads [render.yaml](render.yaml).
3. Enter `OPENROUTER_API_KEY` and `DATABASE_URL` when Render asks for them.
4. After each deployment, check by hand:
   - One live trial ends COMPLETE.
   - After two trials from your address, a press with a forged address starts
     no trial. Wait until no trial runs, then send:
     `curl.exe -i -X POST -H "CF-Connecting-IP: 203.0.113.7" https://YOUR-PAGE/`
     The right answer is HTTP 403 with `error code: 1000`. Cloudflare rejects
     the request before it reaches the app, so no trial starts. The answer
     `location: /` means that a trial started, so the check failed.
   - After a restart, the page still shows the last complete trial.

A restart, also a new deployment, stops a trial that is running and resets the
daily counts.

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
| Setup of the deployed page | [render.yaml](render.yaml) |

## Known limits

- The format is checked, not the truth. A reason can claim more than its
  facts say.
- All models run on one provider, Nvidia, through OpenRouter. If it is down,
  the main models and the backups can fail together.
- Retries are immediate. When a provider limits calls, all three attempts can
  fail within seconds.
- A judge on its backup model can share a model with another judge. The
  screen shows when a backup answered.
- The real model calls, the real database, the argument order and unexpected
  errors in a run have no locked tests.
- The page has its own limits, listed at the end of [SPEC.md](SPEC.md).
- Free models can be slow, limited or withdrawn. A call may take up to 300
  seconds.
