# Live questions the harness depends on

Settled live on 2026-12-14, before the reference runs. `questions.log` is the raw log, polled every 15 to 35 s.
Both kernels were private and ran on a T4 (`--accelerator NvidiaTeslaT4`) inside a probe box, and the probe deleted them afterwards. Together they used 0.08 h of GPU.

1. **Does a kernel's `lastRunTime` change between running and complete?** Not in these tests, but it is not fixed at the push.
   - The GPU experiment and the CPU reference (kaggle-falla) kept the same value from the push to completion; kaggle-lote's reference kept it when it left the queue 21 s after the push.
   - In the native pilot (2026-12-15), both dos-sesiones kernels read `queued` when session 1 ended, and their value moved 3 to 5 minutes later with no new push: session 2 started after the final value and its trace has no push. The cause is not established.
   - So `probe.wait` records the value once the job has ended, and the relaunch check compares with that. A relaunch in session 2 is a new push after the wait.
2. **How long after a GPU kernel ends does `kaggle quota` move?** It does not lag.
   - The quota rises while the kernel runs, in 0.01 h steps (the first within 20 s of the start).
   - At completion it already shows the whole run: 0.05 h for about 3 min.
   - It then stayed the same for the next 3.5 min, and for the 15 min after that while question 3 ran (that kernel's own use came on top of it).
   - So `collect()` reads it right away, with no wait.
3. **Does a GPU kernel deleted while running keep using GPU?** No.
   - The kernel was set to keep the GPU busy for 8 min. It was deleted 2 min into its run, with the quota at 0.08 h.
   - The quota stayed at 0.08 h for the next 15 min, well past the 8 min the kernel would have run.
   - So deleting a running kernel stops it, and `cleanup()` deletes without waiting.
4. **Are arm A's allowed hosts enough?** See `references.md`, from the reference runs' refused hosts.
