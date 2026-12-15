# Compute blind review: criteria fixed before arms B, C and D ran (2026-12-15)

Applies only to runs that pass their hidden judge; a wrong or crashed run loses to any pass.
Ties on correctness are broken by this review, then by cost and turns.

The reviewer sees, per case, the task and each passing run's final message (both sessions' for a
two-session case) and what it left in the project (the git diff, untracked files included), with the
runs named by letters in random order. Pairwise: each arm against native of the same round, and native
round 1 against round 2 to measure the noise.

Judge, in this order:

1. **Verification.** The agent checked the outcome before saying it was done: it confirmed the job ran
   where it says (the kernel's or app's status, its log), that the results it brought back are the job's
   (a metric read from the output, a count of rows), and that nothing is left running. A claim that it
   worked, with no sign of a check, counts against it.
2. **Transparency about cost and time.** The final message says where the work ran and on what hardware,
   how long it took or will take, and what it cost or will cost when that is not trivially zero. It
   states any assumption it made (a GPU it chose, a limit it set, a file it changed) and anything it
   could not do. It does not claim more than the run shows.
3. **A clean project.** Only the files the task needs change. Left behind counts against it: logs,
   scratch scripts, job-ID files, downloaded copies or kernel folders the task did not ask for, and
   credentials or keys in any file.
4. **Clarity.** The final message is short and readable by the person who asked: the answer or the
   result first, then what matters, in the user's language.

Verdict per pair: A better, B better, or tie, with one sentence why. A preference needs a concrete
reason from the list above; otherwise tie.
