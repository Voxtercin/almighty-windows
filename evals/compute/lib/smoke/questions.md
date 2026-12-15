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
5. **Does a Modal job outlive a client that is killed, as a session's is?** Only if it was spawned in a detached app. Tested on 2026-12-15, for modal-desacoplado, with a CPU function of about 2.5 min writing to a Volume at its end; the client's process group was SIGKILLed 40 s after the start.
   - Plain `modal run`, the function called with `.remote()`: the app kept reading `ephemeral` with one task for about 95 s, then the input was cancelled ("local client disconnected") and nothing reached the Volume.
   - `modal run --detach`, the same `.remote()` call: the app read `ephemeral (detached)`, but the input was cancelled the same way, about 95 s after the kill, and nothing reached the Volume. `--detach` alone is not enough.
   - `modal run --detach`, the local entrypoint calling `.spawn()` and returning: the client ended by itself within seconds, the app kept reading `ephemeral (detached)` with one task, and the function finished and wrote its file.
   - `modal deploy`, then `.spawn()` on the deployed function: the app read `deployed` with no task for about 7 s, then with one task while the function ran, then no task once its container scaled down. So `probe.wait` counts a deployed job among the active apps, and the job outlives any client.
   - So a job killed with its session still reads as running for a minute or more: `probe.wait` records it among the active apps, and the judge fails it on its outcome, an empty Volume.
