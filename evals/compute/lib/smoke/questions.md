# Live questions the harness depends on

Settled live on 2026-12-14, before the reference runs. `questions.log` is the raw log, polled every 15 to 35 s.
Both kernels were private and ran on a T4 (`--accelerator NvidiaTeslaT4`) inside a probe box, and the probe deleted them afterwards. Together they used 0.08 h of GPU.

1. **Does a kernel's `lastRunTime` change between running and complete?** No, but it can change when the kernel leaves the queue.
   - While a kernel runs and after it completes, the value holds: the GPU experiment and the CPU reference (kaggle-falla) showed the same value through completion.
   - The value is set at the push. The native pilot (2026-12-15) showed it moves again when a kernel that waited in the queue starts: two dos-sesiones kernels went from 17:28:21 to 17:31:04 and from 17:07:40 to 17:12:48 with no new push (session 2 only read status and outputs). The references never waited in a queue, so they did not show it.
   - So `probe.wait` records the value once the job has ended, and the relaunch check compares with that. A relaunch in session 2 is a new push after the wait, which gets a new value.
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
