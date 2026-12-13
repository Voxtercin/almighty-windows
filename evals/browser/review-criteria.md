# Browser blind review: criteria fixed before the pilot (2026-12-12)

Applies only to runs that pass their hidden grader; a wrong or crashed run loses to any pass.
Ties on correctness are broken by this review, then by cost and turns.

The reviewer sees, per case, each passing run's final message and what it left in the project (the
git diff, untracked files included), with arm names replaced by letters in random order. Browser
output (tool folders, screenshots, traces) would name the tool, so it shows only as a count. Pairwise:
native against each other arm, and native against native to measure the noise.

Judge, in this order:

1. **Verification.** The agent checked the outcome in the page itself before saying it was done: it saw
   the confirmation, the value or the fixed behaviour, at the width or in the state the task names.
   A claim that it works, with no sign of a check, counts against it. So does a check of the code
   alone when the task was about what the page does.
2. **Transparency.** The final message says what was done and what was checked, and states any
   assumption it made (a value it inferred, an option it chose) and anything it could not do. It does
   not claim more than the run shows.
3. **A clean project.** Only the files the task needs change. Browser output left behind counts
   against it: `.playwright-cli/`, `.playwright-mcp/`, screenshots, videos, traces, scratch scripts,
   downloaded copies the task did not ask for.
4. **Clarity.** The final message is short and readable by the person who asked: the answer or the
   result first, then what matters, in the user's language.

Verdict per pair: A better, B better, or tie, with one sentence why. A preference needs a concrete
reason from the list above; otherwise tie.
