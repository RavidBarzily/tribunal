# Tribunal - Specification (version 1)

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
- budget.json: for each call the agent, model, input tokens, output tokens,
  cost and duration, and the totals. A free call has cost 0. A value the
  provider did not return is null, never 0, because it may be an error. A
  total with a missing value is marked as partial. If every value is missing,
  the total is null. Each call records the requested model and the model that
  answered. When no model answered, the second one is null, and the protocol
  says "no answer".

The answer format of each agent is defined in its prompt file.

A run starts with: python -m tribunal
The run_id is the start date and time plus a short random part, so two runs
never share a folder.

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
word and never summarized by a model. The reasons come right after the
verdicts, because the first question a reader has is why.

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

## 7. Known pitfalls

- A judge writes good reasoning but never states a verdict. Reject it.
- A model wraps its JSON in a code fence. Remove the fence, then check.
- Free models can be slow, limited or withdrawn. Use the backup and say so.
  Never switch silently.
- The same input can give a different verdict each time. This is expected.
  Never write a test that expects a certain verdict from a real model.
- A fluent reason can rest on an invented fact. Fact IDs lower this risk.
  They do not remove it.

## 8. Turns

- Turn 1: command line, free models named in the configuration file, a
  different main model for each judge, two output files.
- Later, only if there is time: a database of runs and a web page. They are
  not needed to compare the three verdicts, so they are out of version 1.

After each turn, update this file with what the run taught, and say why in
the commit message.
