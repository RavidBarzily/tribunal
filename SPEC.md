# Tribunal - Specification (version 3)

Read FRAMING.md for the purpose and scope. This file says how the Tribunal
must behave. It leaves the internal design of the code to the agent.

## 1. Goal and reason

Run seven AI agents on one case. Four advocates argue, two for each side.
Three judges then rule separately, each from a different principle.

Reason: the user is here to see how different viewpoints reason about the
same act.

Rule for conflicts: separation wins over speed and cost. Each agent is its
own model call. Never merge two agents into one call.

## 2. Inputs and outputs

Inputs
- case/charge_sheet.md: the case, taken from the course asset pack. Its
  text is fixed.
- prompts/: one file per agent, seven in total. Each has a version number.
- One configuration file that names the model for each agent.

The code numbers the agreed facts F1, F2 and so on, in their order in the
charge sheet. The file itself has no numbers, because its text is fixed.

Outputs of every run that reached a model call, including a failed one, in
runs/<run_id>/
- protocol.md: the status, the case background, the three verdicts side by
  side, the three full rulings, the four full arguments, and for each agent
  its model, prompt version, number of attempts and any failure reason.
  Every text in it that comes from a model or a provider (answers, model names,
  failure reasons) is on one line: each line break of any kind becomes a space.
  Nothing else in the text changes, and the judges still receive the original
  arguments. Section 7 says why.
- budget.json: for each call the agent, model, input tokens, output tokens,
  cost and duration, and the totals. A free call has cost 0. A value the
  provider did not return is null, never 0, because it may be an error. A
  total with a missing value is marked as partial. If every value is missing,
  the total is null. Each call records the requested model and the model that
  answered. When no model answered, the second one is null, and the protocol
  says "no answer".

The answer format of each agent is defined in its prompt file.

A run starts with: python -m tribunal
The run_id is the start date and time in UTC, marked with Z, plus a short random
part, so two runs never share a folder: 20270102-160310Z-5e2817. A run from
before turn 3 has no Z, because it used the clock of its own computer. It keeps
its name. The folder name and protocol.md hold the run ID.

A run also starts from the button on the public page (section 9). There it is
called a trial. It is the same run, with the same rules and output files.

## 3. Behavior

1. Check that the charge sheet has a defendant, an act, a question and at
   least one fact. If not, stop before any model call and name what is
   missing. Otherwise each agent would guess a different question.
   A missing prompt file or configuration entry also stops the run before
   any model call, and is named.
2. Run the four advocates at the same time. Each one receives its own prompt
   and the charge sheet, and never another advocate's argument.
3. When all four arguments are valid, run the three judges at the same time.
   Each one receives its own prompt, the charge sheet and all four arguments,
   and never another judge's ruling.
4. Check every answer in code before using it (section 4).
5. A failed call or an invalid answer is retried up to two times. After an
   invalid answer, the code adds a note saying which format rule was broken.
   The note never comments on the content, the verdict or another agent.
   After the last attempt, the agent has failed.
6. If an advocate fails, the judges do not run, because they would rule on an
   unequal set of arguments. The run is INCOMPLETE.
7. If a judge fails, no verdict is shown to the user. The run is INCOMPLETE
   and names the judge that failed. The valid verdicts stay in the protocol,
   marked as not shown, so the record of the run is complete. They are never
   used in another run.
8. A new run starts from zero. It never reuses an argument or a verdict from
   an earlier run, so all seven answers belong to the same run.
9. If all seven agents succeed, the run is COMPLETE.

What the user sees, in this order: the case background, the three verdicts
side by side, each judge's reasons, then the four full arguments. The
background is the "What happened" text and the agreed facts, copied word for
word and never summarized by a model. It comes first because of definition of
done 1 in FRAMING.md: the case facts are shown before any verdict. The reasons
come right after the verdicts, because the first question a reader has is why.
The page follows this order for every trial it shows (section 9, rule 13).

The facts carry their numbers on the screen and in the protocol, so the
reader can check what each point and reason cites.

Every answer is shown with the name of the agent that wrote it, and every
point and reason with the facts it cites, on the screen and in the protocol.

An agent receives only its prompt, the numbered charge sheet and, for a
judge, the four named arguments. The code adds nothing else except the retry
note, because one extra sentence could steer the answer. The note may list
both allowed verdicts, never only one.

The arguments are in court order, prosecution first and then defense, and
the order is the same for every judge. Any order can influence a reader, so
this one is fixed and known.

An unexpected error in one agent's call or check makes that agent fail. The
reason is recorded, and both output files are still written.

When a judge fails, the screen still shows the case background and the
four arguments. The rulings of the other judges are hidden completely,
because their reasons can reveal the verdict.

When an advocate fails, the screen shows the case background and names the
advocate that failed. The valid arguments are not shown, because the reader
would see more of one side than of the other. They stay in the protocol,
marked as not shown.

## 4. Success criteria

Each one is checked with yes or no.

Advocate answer
- A1. It has all the fields in its prompt, and none is empty.
- A2. It has exactly 3 points, and each cites at least one fact that exists.
- A3. The closing has 120 words or fewer, counted by splitting on spaces. A
  longer one is invalid.

Judge answer
- J1. The verdict is exactly JUSTIFIED or NOT JUSTIFIED.
- J2. It has a main principle, a strongest objection with an answer, and a
  doubt. None is empty.
- J3. It has at least 2 reasons, and each cites at least one fact that exists.

Every cited fact must exist. One invented fact makes the whole answer
invalid, even if the other cited facts are real.

An extra field makes the answer invalid, because each prompt asks for
exactly its own fields. A field with only spaces is empty. Any text around
the JSON, other than a code fence, makes the answer invalid.

Run
- R1. A COMPLETE run has exactly 4 valid arguments and 3 valid verdicts.
- R2. No output has a combined verdict, a majority, a vote count or a
  winner. The app must not steer the reader toward one side.
- R3. Both output files exist after every run that reached a model call.
- R4. A run makes at most 21 model calls (7 agents, 3 attempts each).
- R5. No judge input contains another judge's ruling, and no advocate input
  contains another advocate's argument.
- R6. No key appears in the code, the logs or the output files.

Page
- W1. One press of the button starts one trial, with no sign-in and no code.
  Opening or reloading the page never starts one.
- W2. The page always shows a COMPLETE trial with its date and time, also while
  a trial runs, after a failed trial and after a refused press.
- W3. After an INCOMPLETE trial, the page shows what section 3 allows for it,
  and nothing that is marked as not shown.
- W4. While a trial runs, a second press starts no trial and says why. Of two
  presses at the same moment, exactly one starts a trial.
- W5. After any end of a trial, also an unexpected error, a new one can start.
  If the error came before the trial had a result, the page says that the
  trial failed.
- W6. The third press from one IP address on one UTC day, after two started
  trials, starts no trial and names the limit and the reset time. Another
  address can still start one.
- W7. A trial that fails counts. A refused press does not.
- W8. At 00:00 UTC, every count is zero again.
- W9. With 6 or fewer free requests left, or a number that cannot be read, a
  press makes no model call. With 7, the trial starts.
- W10. With 0 left, the page says that the daily quota is used up and resets
  at 00:00 UTC. With 1 to 6 left, it says that too few are left for a full
  trial, and gives the same reset time. With a number that cannot be read, it
  says only that.
- W11. No IP address appears in the app's logs, files, database or pages.
- W12. CF-Connecting-IP decides the address. If it is missing, the address of
  the connection is used. If its value is invalid, no trial starts and the page
  says so. Changing X-Forwarded-For changes nothing.
- W13. Model text such as `<script>` appears on the page as those characters.
- W14. Both files of every finished trial are saved in the database. When a
  read or a save fails, the page says so, and W2 still holds.
- W15. On the deployed service, after two trials, a press with a forged
  CF-Connecting-IP starts no trial. This one is checked by hand.
- W16. A page opened or reloaded while a trial runs says so and reloads itself
  every 10 seconds.
- W17. After a restart, the page shows the newest COMPLETE trial in the
  database. It shows the newest one in runs/ only when the database has none,
  cannot be read, or has a newest one that W32 rejects.
- W18. No key and no database address appears on the page, also not inside an
  error message.
- W19. The page shows the question, each judge with its principle and "based on
  Kant", "based on Mill" or "based on Arendt", and each advocate with
  Prosecution or Defense.
- W20. In every trial on the page, the background and all facts come before the
  first verdict. The three verdicts are side by side.
- W21. The main principle and the reasons are visible without a click. The
  objection, answer and doubt of each judge, and each argument, are closed
  until clicked.
- W22. Every cited fact is a link to that fact in the same trial, also when two
  trials are on the page. The jump links lead to each ruling, the arguments and
  the facts. An invented ID in a sentence, such as F99, is not a link.
- W23. No heading sign, table bar or list dash of protocol.md appears on the
  page.
- W24. While a trial runs, each of the 7 agents shows exactly one state, and it
  is the right one: before its first call, during a retry, after a valid answer
  and after its last failed attempt.
- W25. While a trial runs, no argument, ruling or verdict of that trial is
  anywhere in the HTML, also not in a closed part.
- W26. Each finished trial shows its date and time, and no run ID is in the
  HTML. A run ID with Z gives "UTC". One without Z gives "time zone not
  recorded".
- W27. A new run ID holds the start time in UTC and a Z, also on a computer in
  another time zone. protocol.md still names the run ID.
- W28. The HTML has no script and loads nothing from another address. Every
  picture is inline SVG.
- W29. On a screen 360px wide, nothing scrolls sideways and no text is cut off,
  also with a very long word from a model. This one is checked by hand.
- W30. Model text that imitates a heading, a label or a table of protocol.md
  appears only as text of the agent that wrote it. This holds for a new trial
  from this server, from the database and from runs/.
- W31. A COMPLETE trial from before turn 3, such as 20261223-160310-5e2817, is
  shown in the new design with all 7 answers under the right names.
- W32. An old trial with an extra, missing or misplaced heading or label is not
  shown, except for the extra "Reason" that section 7 describes. The page says
  so and uses the next source, and W2 still holds.
- W33. The preview shows the finished, the running and the failed screen without
  a key, a network or a database, and makes no model call. A press there starts
  no trial.

## 5. Architectural guidance

- Python. All model calls go through one client module, using OpenRouter.
- The key is read from .env by name: OPENROUTER_API_KEY.
- Changing an agent's model needs a change in the configuration file only.
- Changing the case needs a change in case/ and prompts/ only.
- A call that takes longer than 300 seconds counts as failed. The first real
  runs showed that 60 seconds is too short for free models.
- Hidden reasoning is off in every call, because it makes free models slow.
  The reasons the user compares are in the answer itself.
- Raise the version number in a prompt file whenever its text changes.
- The configuration file names a main model and one backup model per agent.
- A model is unavailable when the call times out or the provider returns an
  error. Only then is the backup used, never because an answer was invalid
  or unwanted. The agent then stays on the backup for the rest of the run.
  The call counts as one of the three attempts.
- The protocol and the screen show the model that really answered, and say
  when it was the backup.
- On Render, the same key name is an environment variable, because .env is
  never uploaded. DATABASE_URL, the database address, is a secret too and
  follows every rule for the key, including R6.
- The number of free requests left is read in the same client module: GET
  /api/v1/key, data.free_model_daily_requests.remaining. It is not a model
  call. After 10 seconds without an answer, it counts as unreadable.
- The page runs as one free Render web service. Every model in the
  configuration file is a free OpenRouter model.
- The database is a free Neon Postgres, reached with pg8000. This driver is
  pure Python, so the network block in the tests also covers it.
- The page has no JavaScript and needs no new dependency. Its pictures are
  inline SVG, and it loads nothing from another address.
- The page takes its labels from the project files, so changing the case still
  changes only case/ and prompts/. The question comes from the charge sheet, an
  advocate's side from the header of its prompt file, and a judge's principle
  and "based on" name from the first lines of its prompt file. No prompt
  changes for this.

## 6. Validation approach

- Write the tests from sections 3 and 4, before the code they check.
- Use a fake model client in tests. Tests never call a real model.
- The fake client must also return these bad answers:
  - three paragraphs of prose with no verdict
  - broken JSON
  - a missing field, and an empty answer
  - a verdict outside the two allowed values
  - a cited fact that does not exist, such as F99
  - a timeout
  - a main model that is unavailable, so the backup must answer
- Break the code on purpose once per criterion. At least one test must fail.
- I read one full protocol myself after each turn. Code can check the format.
  It cannot check whether a reason is true to the facts.
- Page tests run with all network blocked, as in tests/conftest.py. They call
  the page code directly, because the block also stops local connections.
- They use a fake model client, quota reader, clock and database. The fakes
  must also return: 0, 6 and 7 requests left, an unreadable number, a timeout,
  00:00 UTC passing, a database that is empty, and a failed read and save.
- The fake model client can hold a call, so a test can see each state of an
  agent while the trial runs.
- Page tests also use a trial in the format from before turn 3, and model text
  that imitates the headings, labels and table of protocol.md.
- I check W29 by hand in the preview, with a headless browser 360px wide. The
  made-up answers of the preview include one very long word for this.
- After each deployment, I check by hand that one live trial ends COMPLETE,
  and W15. Tests cannot check these, because they need the real network.

## 7. Known pitfalls

- A judge writes good reasoning but never states a verdict. Reject it.
- A model wraps its JSON in a code fence. Remove the fence, then check.
- Free models can be slow, limited or withdrawn. Use the backup and say so.
  Never switch silently.
- The same input can give a different verdict each time. This is expected.
  Never write a test that expects a certain verdict from a real model.
- A fluent reason can rest on an invented fact. Fact IDs lower this risk.
  They do not remove it.
- The leftmost X-Forwarded-For value is written by the visitor. Never use it.
- Render's documentation does not name a header for the visitor's address.
  That CF-Connecting-IP is safe comes from other sources, so W15 checks it.
- Cloudflare rejects a request that carries CF-Connecting-IP (403, error code
  1000). Checked by hand on 31 December 2026.
- A web server can log every visitor's address by default. Turn this off.
- Python's asyncio cannot start under the tests' network block on Windows.
- The quota can run out during a trial. The failed calls are shown and
  recorded like any other.
- In both first live trials, some first answers failed the format check and
  passed on retry, so a trial often needs more than 7 requests.
- A stored trial is only protocol.md and budget.json, so the page reads the
  answers back from protocol.md. A third file is not an option, because
  FRAMING.md says that a run saves two.
- Model text can imitate the headings of protocol.md, for example with a line
  break and then "### Judge B". In a new trial this is harmless: every outside
  text is on one line, so only the app can start a line.
- The text of an old trial can hold line breaks. The page accepts an old trial
  only if every heading and label appears exactly as often as protocol.md
  writes it, and in that order. A line that is neither belongs to the text above
  it. The real headings are always there, so an imitated one is a duplicate and
  is noticed.
- One imitation in an old trial cannot be noticed: a judge's text that adds one
  more "Reason", because the number of reasons is not fixed. It still appears
  under the judge that wrote it.
- There are more kinds of line break than \n. Python can split a text on them,
  or turn them into \n when it reads a file. Replace every kind when writing.
- Two trials on one page both have an F1. Without separate link targets, a
  citation leads to the wrong trial.

## 8. Turns

- Turn 1: command line, free models named in the configuration file, a
  different main model for each judge, two output files.
- Turn 2: a public page that runs a live trial, and a database that keeps the
  trials. Reason: the course requires a hosted, working app.
- Turn 3: the page gets the chosen courtroom design and shows live progress, and
  a local preview shows its screens. Reason: raw protocol text is hard to
  compare, and a visitor who waits for seven agents should see what happens.

After each turn, update this file with what the run taught, and say why in
the commit message.

What the turn 3 run taught (31 December 2026):

- The trial that the previous version saved in the database still shows under
  the stricter reading.
- A live trial after the deployment ended COMPLETE, and the progress of the
  agents showed while it ran.
- A request with a forged CF-Connecting-IP got 403, error code 1000, from
  Cloudflare.

Nothing in the run differed from the spec, so no rule changes.

## 9. The public page

The page changes no rule of a run in sections 2 to 5.

1. The page has one button that starts a trial. Anyone can press it.
2. A press is checked in this order, and the first failed check gives the
   message: a trial is already running, the address is invalid, the address
   has had 2 trials today, too few free requests are left. The address is
   CF-Connecting-IP, or the address of the connection if that header is
   missing, as in a local run. The quota is read only here, not on every visit.
3. If all checks pass, the trial starts and is counted at once. The page
   answers without waiting for the trial to end.
4. A page opened or reloaded while a trial runs says so, shows the progress of
   each agent (rule 15) and reloads itself every 10 seconds. This also keeps
   Render awake.
5. Everyone sees the same trials. If the latest trial is INCOMPLETE, its
   section 3 screen comes first, until the next trial starts or the server
   restarts. If it stopped before any model call, the page names what is
   missing. If it stopped with an unexpected error before it had a result, the
   page says that it failed.
6. Below it, or alone, comes the last COMPLETE trial with its date and time. It
   is marked as a separate trial, because its verdicts do not belong to the
   failed one. It is shown in the order of section 3. Below another trial, it
   has the heading "Last complete trial" and says "This is a separate trial from
   the failed one above." or "from the running one above."
7. The last COMPLETE trial is the latest one this server completed. If there
   is none, it is the newest one in the database, and otherwise the newest one
   in runs/ in the repository. If model text makes it uncertain who wrote what
   in a stored trial (section 7), the page says that this trial cannot be shown
   reliably, and uses the next source, or the next older trial in runs/. It
   never guesses an author. The text is "The newest stored trial cannot be shown
   reliably, so another one is shown."
8. The database keeps protocol.md, budget.json, the run ID and the status of
   every finished trial, also an INCOMPLETE one, because Render deletes files
   at a restart. A run from the command line is not saved there.
9. If the database cannot be read, the page says so and uses the next source
   in rule 7. If a save fails, it says that this trial was not saved. Trials
   can still run.
10. The address and its count are kept only in memory. They are deleted at the
    first press after 00:00 UTC.
11. Text from a model is shown as text, never as HTML. Markdown signs that a
    model wrote stay visible as characters. The markup of protocol.md itself
    never appears on the page.
12. The page follows docs/design/chosen-design.html. The grey labels, the key
    and the placeholder sentences in that file are notes of the mockup, not part
    of the page. Messages that the mockup does not show (a refused press, the
    database, a missing part, an unexpected error) keep their text and use the
    same style.
13. A COMPLETE trial is shown in this order: the question, the date and time,
    the agents with their labels, the background and facts, the three verdicts
    side by side, the jump links, the three rulings, the arguments. The main
    principle and the reasons are open. The objection, its answer and the doubt
    are closed until clicked, and so is each argument.
14. Every cited fact is a link to that fact in the same trial, also a fact ID
    inside a model's sentence. An ID that does not exist stays plain text.
15. While a trial runs, each of the 7 agents has one state:
    - waiting: its first call has not started
    - working: from its first call to the end of its last, also during a retry
    - done: its answer is valid
    - failed: it has no attempts left, or had an unexpected error

    An agent that is done also shows the model that answered. No argument,
    ruling or verdict text appears before the trial ends. If an advocate fails,
    the judges stay waiting until the trial ends.
16. After an INCOMPLETE trial, the failed agent says "Failed". An agent whose
    valid answer is hidden says "Ruling not shown" or "Argument not shown". A
    judge that never ran says "Not called". The page says "This trial is
    incomplete, so no verdict and no ruling is shown.", or after a failed
    advocate "so no verdict, no ruling and no argument is shown."
17. The date and time are written as "Trial of 2 January 2027, 16:03 UTC". A
    trial whose run ID has no Z says "time zone not recorded" in place of UTC,
    because nothing in it tells which clock it used. Example: "Trial of 23
    December 2026, 16:03, time zone not recorded".
18. python -m tribunal.preview serves a preview with made-up answers at
    /finished, /running and /failed, on this computer only. It uses the same
    page code, and each screen says that its answers are made up: "This is a
    preview. Its answers are made up." The running screen stays on its own
    address when it reloads. The button starts nothing. A press leads back to the
    same screen.

Known limits
- While a trial runs, each reload closes what the reader opened and can move the
  page to the top. A page opened before the trial started does not reload.
- A VPN, or a new address from the provider, gives a visitor more trials.
- People on a shared network can share one address, and so its 2 trials.
- If CF-Connecting-IP is missing on Render, all visitors share the proxy's
  address, and so its 2 trials.
- The counts reset when the server restarts, also after its sleep. During a
  deployment, two servers can run for a short time, each with its own count.
- A trial is lost if the server restarts or sleeps while it runs, for example
  when every page is closed. Then it has no output files, against R3.
- The first visit after a sleep takes about a minute.
- 7 requests are enough only without retries. A trial can use 21, so it can
  start and still end INCOMPLETE.
- All visitors share one OpenRouter quota, 50 requests a day for an account
  with fewer than 10 credits. A few trials use it up for everyone.
- Render and Cloudflare handle the visitor's address themselves. W11 covers
  only this app.
