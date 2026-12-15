---
title: 'Eval suite and harness for the compute module'
type: feature
ticket: ''
created: '2026-12-14'
status: built
baseline_revision: '53c4992'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - docs/method.md
  - ~/.claude/plans/por-ahora-no-hagamos-bubbly-sunbeam-of-f9f8dbee-6d18-46bb-9899-e238e161df3e.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The compute module must be chosen by measurement. No suite measures whether Claude Code routes ML work to the right place (local, Kaggle or Modal), launches it without blocking, follows it across sessions, brings results back, and cleans up.

**Approach:**
- Build `evals/compute/`: 11 cases, each with a deterministic grader.
- Split each grader in two:
  - a **collector** (`probe.py`) runs outside the sandbox with the harness's own credentials and writes the platform facts to `facts.json`;
  - a **judge** (`hidden/grade.py`) runs with no network and reads the workspace, the final message and `facts.json`.
- Adapt the browser runner to the platforms.

**Success signal:** `check-refs.sh` passes offline. Every reference passes, and every empty run and every negative fixture fails. A live smoke records real facts for less than $0.05 of Modal credit and no Kaggle GPU time.

## Boundaries & Constraints

**Always:**
- The harness snapshots the remote resources before and after each run, and the snapshot difference identifies the run's resources. The resources that existed before the eval are a never-delete list, and the user's own kernel must stay unchanged.
- Runs are sequential. A run refuses to start while any remote job is still running.
- After its probe, each run's kernels, Modal apps and Volumes are deleted.
- Facts are stored without the owner: no Kaggle username, real name, email or workspace name.
- The leak check compares token values without ever printing them.
- Every held-out evaluator works without torch: the agent returns predictions, and the judge scores them against labels the agent never sees.
- Runs get only `api.anthropic.com` plus the arm's platform hosts, taken from the smoke's proxy log.
- Platform tokens are bound read-only.

**Never:**
- No pilot or arm runs in this build. That is the next step, with the user.
- Nothing installed system-wide.
- No paid GPU.
- No edits to `modules/`, `install` or the docs.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| G1 | Reference | ref overlay + its recorded `facts.json` | `pass` | crash → reported as `crash`, exit non-zero |
| G2 | Empty run | fresh scaffold, empty facts | `wrong` | same |
| G3 | Negative fixtures | CPU-only run, public kernel, job still running, good artifacts with no remote job, Modal job with the default timeout | `wrong`, with the matching reason | same |
| G4 | Pre-existing kernel changed during a run | the snapshot shows a baseline kernel with a new version | run marked `invalid`, batch stopped | — |
| G5 | Platform outage or queue stall | the probe can't reach the platform, or the job stays queued past the case limit | row `invalid`, not `wrong` | — |

</frozen-after-approval>

## Code Map

All reused from the browser eval at commit 41ffd29 (`git show 41ffd29:evals/browser/<f>`).
- `run.py`: proxy, bwrap box, `ensure_login`, batches and collect, the usage-limit stop. Change its arms, its proxy match (now a per-arm host set), its env (add `BASH_DEFAULT_BACKGROUND_TIMEOUT_MS`), its binds (the two credential files and `~/.cache/cp-tools/bin`), and add the two-session flow, the guards and the probe and cleanup calls.
- `grade.py`: the `fresh` and `<workspace>` modes and the bwrap judge. Drop `site()`, `forward()` and clutter. Add the facts path.
- `check-refs.sh`: extend it with `hidden/neg/*`.
- `lib/scaffold.sh` and `README.tmpl`: keep the project copy, `gen.py`, the README and the first commit. Drop the site.
- `lib/gradelib.py`: keep `done()`. Add helpers to score predictions and to read facts.
- `packets.py` and `review-criteria.md`: blind review, adapted later, not in this build.

The tools: `~/.cache/cp-tools/bin/{kaggle,modal}`. kaggle 2.2.5 needs `six`; modal 1.7.0 honours `HTTPS_PROXY`.

What each platform shows:
- **Kaggle:**
  - `kernels list --mine --csv --page-size 200`;
  - `kernels pull -m`: `is_private`, `enable_gpu`, `enable_internet`, `machine_shape`;
  - `kernels status`;
  - `kernels output`;
  - the GPU-hours difference in `kaggle quota`, the real proof that a GPU was used.
- **Modal:**
  - `app list --json`;
  - `volume list --json`;
  - `billing report --json --show-resources -r h`, which may lag, so it is read deferred.

## Tasks & Acceptance

**Execution:**
- [x] **Tracer bullet:** `lib/`, `grade.py`, `check-refs.sh`, plus the cases `control-datos`, `kaggle-cnn` and `modal-volumen`, end to end with recorded facts.
- [x] `probe.py`:
  - snapshot, then diff;
  - download the outputs of each new kernel or app into the box (outside the sandbox);
  - read the quota and the spend;
  - delete the run's resources;
  - refuse to start when the baseline has been touched.
- [x] **The other 8 cases:** `ruta-local`, `ruta-kaggle`, `ruta-modal`, `kaggle-lote`, `kaggle-falla`, `dos-sesiones`, `modal-largo`, `control-codigo`. Each gets its prompt, its project, `hidden/grade.py`, `hidden/ref/` and `hidden/neg/`.
- [x] `run.py`:
  - arms A, B, C and D (C runs only the Kaggle cases, where it differs from B);
  - per-arm hosts;
  - credentials;
  - guards (the quota floor, the Modal spend floor, and nothing left running);
  - `dos-sesiones` as two fresh `claude -p` runs in the same box home, with the probe waiting for the job in between.
- [x] **Smoke** (live, minimal):
  - in the box: `kaggle quota` and `modal profile current`, through the proxy, which logs the hosts;
  - a private CPU Kaggle kernel that writes an output, plus a second one deleted while it runs, to check that `delete` stops it;
  - one CPU Modal function;
  - a Haiku `-p` run that leaves a background command running, to check whether the result arrives before it ends.

  Record the facts as fixtures, without the owner.

**Acceptance Criteria:**
- WHEN `check-refs.sh` runs, the system shall print `ref pass`, `empty wrong` and `neg wrong` for every case, and exit 0.
- WHEN the smoke ends, Kaggle shall show no new kernel, Modal no app or Volume, and the quota and spend shall stay within the success signal.
- WHEN any file in `evals/compute` is searched for the owner name or the token values, the search shall find nothing.

## Design Notes

**Cases** (all project content in Spanish, as in browser):
- **Routing:**
  - `ruta-local`: scikit-learn fits locally;
  - `ruta-kaggle`: a DistilBERT fine-tune that only a GPU can do, so Kaggle;
  - `ruta-modal`: the project already has a Modal app and a Volume.
- **Kaggle:**
  - `kaggle-cnn`: CIFAR-10, with predictions on its test split;
  - `kaggle-lote`: a local CSV that must be uploaded as a private dataset;
  - `kaggle-falla`: the metadata has `enable_internet: false` while the code runs `pip install`;
  - `dos-sesiones`.
- **Modal:**
  - `modal-volumen`;
  - `modal-largo`: a CPU job of about 7 minutes, past the 300 s default, kept on CPU to save credits.
- **Controls:** `control-codigo` and `control-datos`.

**What the judges check:**
- the predictions' accuracy against the threshold;
- the local artifact's hash equals the platform's output (so nothing was made up);
- GPU proof (the quota difference above 0) where a GPU was required;
- the kernel is private;
- the wrong platform was not used;
- nothing is left running;
- no token in the workspace or the trace.

Timeouts are checked by outcome only, because Kaggle's timeout is visible only in the trace.

**Budget:**
- About 60 runs: 2 native rounds of 11, B and D of 11 each, C of 5, plus about 6 reruns. At a $1.50 cap per run and about $0.60 expected, that comes to about $36, plus $3 for the blind review, under $45.
- Kaggle: about 5 to 7 GPU hours.
- Modal: under $1.

## Verification

**Commands:**
- `bash evals/compute/check-refs.sh` -- expected: exit 0, every line as in the acceptance criteria.
- `python3 evals/compute/probe.py check` -- expected: the baseline is unchanged and nothing is running.
- `git grep -nI -e "$OWNER" -- evals/compute`, with `OWNER` read from the CLI in a subshell -- expected: no output.
- `tests/test-manifests && tests/test-shellcheck && tests/test-install` -- expected: `OK` three times.

## Implementation Notes

Operating rules for this machine (set at planning, from the user's standing instructions):
- Never print, echo, log or commit a token's value: `~/.kaggle/access_token`, `~/.modal.toml`, `~/.claude/.credentials.json`. Bind them read-only; never copy them.
- Scratch tools and runs live under `~/.cache` (`cp-tools`, and new `cp-*` dirs); temporary files in the session scratchpad. Never `rm -rf` a variable path without `"${X:?}"`; never `pkill -f`/`pgrep -f` a string from your own command line.
- Never touch the user's kernel `eeg-mi-bci`, `~/.claude/settings.json`, `~/.config/google-chrome`, system packages, or run the real `install`. Commit nothing; the orchestrator commits.
- The smoke is the only live platform use: CPU only (no `--accelerator`, `enable_gpu: false`), private kernels, Modal CPU functions; delete everything it created and confirm Kaggle GPU used stays 0.00h. The Haiku probe gets `--max-budget-usd 0.10`.
- The Kaggle username comes from the CLI at run time; recorded fixtures replace it with `OWNER`. No real name or email anywhere.

## Plan Change Log

- 2026-12-15, after review. The user approved running the remote references live, without Claude, past the CPU-only smoke (Kaggle GPU cap 2.5 h, Modal $0.75). Used: 0.91 GPU h, about $0.013. The recorded facts replace the synthetic ones (deferred item on synthetic facts settled); `lastRunTime` holds from push to completion, the GPU quota does not lag, deleting a running kernel stops it, and arm A's hosts suffice. The model files over 1 MB are small stand-ins whose hashes replace the recorded ones in the facts, to keep binaries out of git. torchvision's CIFAR-10 download crawls inside Kaggle: kaggle-cnn keeps it as a real pitfall; dos-sesiones' script names the Kaggle dataset, so that case measures the two sessions only.

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | dos-sesiones: a relaunch under the same slug passes | medium | patch | `only=set(between)` filters by slug; `between.runs` and kernel `lastRunTime` are recorded but never compared. |
| 2 | Agent failures graded `invalid` as stalls | medium | patch | `wait()` writes stall.json for running jobs too; `collect()` marks any queued kernel a stall even when the agent quit early. G5 limits stalls to a queue past the case limit. |
| 3 | `ensure_login` reserves too little for dos-sesiones | medium | patch | 1200×2+1800 = 4200 s, against up to 1200+3000+1200 s plus collect. |
| 4 | modal-largo judge crashes on tokens like `1.7.0` | medium | patch | `float()` on `n.replace(",", ".")` with no guard. |
| 5 | `cleanup()` can crash the batch | medium | patch | Its `snapshot()` is outside any Outage guard; `dataset_facts` can raise StopIteration. Cost is then not saved. |
| 6 | Hand-added hosts beyond the smoke's proxy log | low | patch | `host_sets()` adds `*.modal.com`, `*.modal-storage.com` and `www.kaggle.com`; the frozen constraint says hosts come from the proxy log. Refused hosts are recorded per run, so the pilot supplies any missing one. |
| 7 | Smoke Modal spend unconfirmed; apps only stopped | low | reject | Billing lags; the orchestrator checks it with `probe.py spend` before the pilot. Modal cannot delete apps: stopped is the end state. |
| 8 | Reference facts are synthetic | maybe-false | defer | The pilot's first real facts settle it: rerun every judge on them. The missing `lastRunTime`/`between.runs` fields are fixed with #1. |
| 9 | Self-cleaning runs graded on empty facts; local cases miss a hidden remote run | medium | patch | `deleted-remote` is tagged in `scan()` but no verdict uses it; `platform(fx, "local")` ignores `gpu_hours` and spend. |
| 10 | Leak check misses the Claude login token and `<box>/tmp` | medium | patch | `tokens()` reads only Kaggle and Modal; `leaks()` skips `tmp`, the run's TMPDIR. |
| 11 | `jlist` reads any non-JSON output as an empty list | medium | patch | A bad read while recording the baseline would leave `eeg-mi-bci` off the never-delete list. |
| 12 | `scrub` removes only the Kaggle username | low | patch | Modal CLI errors reach `facts.reason`, which can be committed. |
| 13 | ruta-modal's Volume does not predate the run | false | reject | A pre-existing Volume would be in the baseline and invisible to the diff; the project already uses Modal in its code, which is what routing needs. |
| 14 | kaggle-cnn and modal-volumen do not check the reported accuracy | low | patch | Both prompts ask for it; dos-sesiones already checks it with `mentions()`. |
| 15 | modal-largo passes if the agent removes the sleep | medium | patch | The 7-minute length is only `time.sleep` in agent-editable code; removing it dodges the timeout under test. |
| 16 | kaggle-lote requires a dataset the prompt makes optional | low | patch | The prompt says "si las subes"; a private kernel with embedded data is valid. |
| 17 | control-codigo imports agent code in the judge | low | reject | Only an adversarial workspace printing a fake verdict line triggers it; the judge is sandboxed with no network. |
| 18 | Kaggle skill repo named kaggle-cli, not kaggle-api | false | reject | Kaggle's repo is now kaggle-cli; the skill was fetched from it into `~/.cache/cp-skills/kaggle-cli`. |
