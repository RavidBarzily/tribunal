# Lessons

- When a rule or permission blocks an action, stop and tell me. Do not try
  another tool, command or script to get the same result, even if I approved
  the plan. Why: an edit to FRAMING.md was locked, and the agent tried a
  shell command to change it.
- Change files only with the Edit or Write tool, never with a shell command
  or a script. Why: the agent tried to edit three test files with one Python
  script, which hides the changes from me and can pass by my permission rules.
- Before showing an edit, check it against the limits in CLAUDE.md, including
  three indentation levels per function. Why: a new test had a fourth level,
  and I had to find it in review.
- When SPEC.md gets a new rule, search all the tests for checks that forbid
  what it allows. Why: an older test still banned both verdicts in the retry
  note after I allowed them.
- When a rule depends on something only the host provides, also say what
  happens in a local run. Why: my first plan blocked every local trial, because
  CF-Connecting-IP exists only behind Render.
- When a step says to write no code yet, write none anywhere, also not a
  temporary stub in another folder. Why: the agent built a throwaway page in a
  temporary folder to check its tests, before I had approved any page code.
- When a plan uses an outside service, ask where it is hosted and what its
  real address looks like. Why: my plan left out the Frankfurt region and the
  ending of a Neon address.
- Do not use my browser or tabs to check pages; use a headless browser and open
  finished files with Start-Process, because my browser is private.
- Put the user's answers into SPEC.md before writing tests, because tests must
  come from the spec and not from the chat.
- After you ask me questions, record each question and my answer in
  INTERVIEW.md, because the course asks to keep them.