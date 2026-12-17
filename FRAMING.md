# Tribunal - Framing (draft 2)

## Purpose
The Tribunal exists so a curious person can see
how different viewpoints reason about the same act, and why.

## Problem
A curious person wants to see how different viewpoints reason about the
same act: what Jon Snow did. They may not have seen the series. When they
ask an AI, it usually gives one answer. Even when it gives two sides, it
can favor one of them, by following the common opinion or its own
cautious tone. The user gets a tilted picture without knowing it.

## Stakeholders
- The curious user, who reads the arguments and verdicts
- The lecturer, who reviews the repository
- OpenRouter and the free model providers, whose limits can stop a run
- Me, who builds it and has to keep it free to run
- The thinkers behind the judges, who must not be misquoted

## Constraints
- Time: the submission deadline (date not confirmed yet).
  Working target: the last class, 12 January 2027.
- Money: zero. Only free models and free hosting.
- Who builds it: me alone, with course material, my own research and AI agents.
- Fixed by the course: the case, the charge sheet, the protocol and the
  panel (4 advocates, 3 judges). I cannot add judges or change the case.

## Assumptions
### About the user:
- Reads English.
- Can use a simple web page without instructions.
- Is willing to wait while seven agents answer.

### About the agents:
- Free models can return a verdict in the required format.
- The three judges will reason differently, even if their verdicts match.
- Each advocate stays on its own side.
- The agents use only the facts in the charge sheet and do not invent any.
- Separate roles, and later different models, reduce the tilt of a single
  AI answer. They do not remove it.

## Definition of done
1. The case facts are shown before any verdict.
2. Four arguments are shown: two for, two against.
3. Three verdicts are shown side by side. Each has JUSTIFIED or
   NOT JUSTIFIED, a main principle, and at least two fact-based reasons.
4. No combined or final verdict appears anywhere.
5. Verdicts are shown only when all three are valid, because the value is
   in comparing them. A failed judge is retried up to two times. If it
   still fails, the user sees that the run is incomplete and which judge
   failed.
6. Every run, including an incomplete one, saves two files: a protocol
   and a budget (tokens, cost).

## Out of scope (version 1)
- Arguing with a judge
- The user acting as a judge or adding an opinion
- Entering a different case
- Combining the three verdicts into one

## Open question
The course site names the Socrates case, the asset pack names Jon Snow.
Waiting for the lecturer. Only the case content would change.