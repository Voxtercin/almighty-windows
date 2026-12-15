# Live questions the harness depends on

Settled live on 2026-12-14, before the reference runs. `questions.log` is the raw log, polled every 15 to 35 s.
Both kernels were private and ran on a T4 (`--accelerator NvidiaTeslaT4`) inside a probe box, and the probe deleted them afterwards. Together they used 0.08 h of GPU.

1. **Does a kernel's `lastRunTime` change between running and complete?** No.
   - The list gave the same `lastRunTime` while the kernel ran, when it completed, and for 3.5 min after.
   - The value is set at the push, while the kernel is still queued.
     - kaggle-lote's reference kernel read `queued` at 04:06:55 UTC, and its `lastRunTime` is that same second; it went running 21 s later.
     - So the value is already final when session 1 leaves a kernel that is still queued.
   - The reference runs confirm it:
     - kaggle-falla, a CPU kernel, kept its value from the push to completion;
     - in dos-sesiones, the value `probe.wait` recorded after session 1 equals the one at the end.
   - So dos-sesiones' relaunch check (the kernel's `lastRunTime` must still be the one `probe.wait` recorded after session 1) is stable as it is. A relaunch is a new push, which gets a new value.
   - The question asked for a CPU kernel. The experiment used a GPU kernel so that one run also answers question 2; kaggle-falla's reference covers the CPU case.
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
