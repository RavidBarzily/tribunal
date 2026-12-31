# Interview - how the framing and specification were decided

An AI assistant interviewed me, one question at a time. I answered in
Hebrew, and it helped me write the English. This file records what was
asked, what I decided, and which choices were the assistant's proposals.

## Framing (17 December 2026)

1. **Who is the user, and what is their problem?**
   A curious person who may not have seen the series and wants to see
   different views. So the case background must be shown.
2. **Why is asking one AI not enough?**
   Even when it gives two sides, it can favor one of them. The user gets a
   tilted picture without knowing it.
3. **What must the user see?**
   I first asked for three opposing opinions. We changed this, because there
   are only two verdicts and forcing judges to disagree would be fake. The
   reasoning must differ, not the verdict.
4. **What if one judge fails?**
   Show no verdict until all three are valid. It is like a burger without
   the patty: the comparison is the product.
5. **What are the limits?**
   Free models only. No added judges and no change to the case.

## Specification (22 December 2026)

6. **One model could write all three rulings in one call, faster. Allowed?**
   No. The whole point is separate agents.
7. **The question is missing from the charge sheet. Run anyway?**
   No. Stop before any model call, because it would not work well.
8. **Who allowed changes to the lecturer's material?**
   I asked this about the prompts. The assistant checked and found a problem
   in its own work: it had added fact numbers to the charge sheet, whose text
   is fixed. I agreed to remove them, and the code adds them instead.
9. **An advocate fails. Do the judges still rule?**
   No, stop. The assistant's reason, which I agreed with: the judges would
   hear more of one side than of the other.
10. **A cost is missing. Write 0?**
    No, write that it is unknown. We got no information, and it can be an
    error.
11. **A judge fails. What happens to the two valid verdicts?**
    I first chose to discard them, so that every run starts from zero. Then I
    asked why a failure should not be documented. The assistant proposed to
    keep them in the protocol, marked as not shown and never reused, and I
    took that version.
12. **In what order does the user read the result?**
    I put the arguments before the judges' reasons. The assistant argued that
    the first question after a verdict is why, and I agreed to move the
    reasons up.
13. **A closing has 124 words and the limit is 120. Accept it?**
    No. The lecturer set the limit, so it is a hard rule.
14. **Do we tell the agent why its answer was rejected?**
    Yes. The assistant added the limit: only which format rule was broken.
15. **May the app say "2 of 3 judges ruled NOT JUSTIFIED"?**
    No. I do not want the app to interfere.
16. **A free model is unavailable. May another model answer?**
    Yes, as long as the app says so.

## Turn 3 (31 December 2026)

The design:

17. **Which design should the page have?**
    Three mockups were made, and I chose option 1, the courtroom. It is now
    docs/design/chosen-design.html.

From the SPEC session. In all four I took an assistant's recommendation:

18. **How do we tell new UTC run IDs from old local ones?**
    New IDs get a Z.
19. **How can I view the page without real model calls?**
    With a local preview.
20. **A reload closes what the reader opened while a trial runs. Accept it?**
    Yes. It is recorded as a known limit.
21. **A stored trial cannot be read reliably. What then?**
    Say so and use the next source.

From the test session. The assistant asked these seven because SPEC.md did not
define them, and I took its recommended option each time:

22. **What marks the last complete trial when another trial stands above it?**
    The heading "Last complete trial" and a sentence: "This is a separate trial
    from the failed one above." or "from the running one above." When it stands
    alone, neither appears.
23. **Which text says that a stored trial cannot be shown reliably?**
    "The newest stored trial cannot be shown reliably, so another one is shown."
24. **The newest complete trial in runs/ is also rejected. What comes next?**
    The next older complete trial in runs/, until one can be shown.
25. **What does the page say when an advocate failed, not a judge?**
    "This trial is incomplete, so no verdict, no ruling and no argument is
    shown."
26. **Which text says that the answers in the preview are made up?**
    "This is a preview. Its answers are made up."
27. **What happens after a press in the preview?**
    It leads back to the same screen, with no message.
28. **How should the date of an old trial read?**
    With a comma: "Trial of 23 December 2026, 16:03, time zone not recorded".

## Proposed by the assistant, and I kept them

We did not discuss these in depth. I will check them against the first run.

- Two retries after a failed attempt.
- Each point and each reason cites a fact number.
- The case background is copied word for word, never summarized by a model.
- Words are counted by splitting on spaces.
- The retry note may never comment on content, the verdict or other agents.
- A 60 second limit for each call.
- The backup is used only when the main model is unavailable, and the agent
  then stays on it.
- The order of the turns: command line, then several models and a database,
  then the web page.

## Still unknown (questions raised by the assistant)

- Can free models count to 120 words and return valid JSON every time?
- Will the three judges really reason differently on the same model?
- Are two retries enough?

The first real run should answer these.