---
title: 'Harden the compute eval suite'
type: feature
ticket: ''
created: '2026-12-15'
status: built
baseline_revision: '88130633e4b79dd5160ee6beb973489a68c985d3'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/plan-compute-eval-suite.md
  - evals/compute/lib/smoke/questions.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Native Claude Code (arm A) passed 22 of 22 pilot runs, so the suite cannot show whether a skill, an MCP or a note does better. The plan's gate (native under 80%) failed.

**Approach:** Add three cases built on failure modes the research documented and the suite does not yet stress: a watcher that dies with the session, results that are never persisted, spending with no cap, and a credential that ends up in code. Remove two prompt hints a real user would not give. Then re-record the references live and rerun native, before any B, C or D run.

**Success signal:** Native passes under 80% of the hardened suite, or every case it passes is named with its reason.

## Boundaries & Constraints

**Always:**
- Hardening comes only from removing hints and from documented failure modes. Never shape a case toward what arm D's note says: that would make the comparison circular.
- Each new case has a hidden judge with no network, a reference recorded live, negative fixtures that fail for their reason, and an empty run that fails.
- The suite is frozen after this plan: no case changes once any B, C or D run has started.
- Every new case runs only on Modal, on CPU or a cheap GPU. No new Kaggle GPU work: the week's quota is already 2 h used, and the arms will need about 6 h more.
- Operating rules from the first plan:
  - never print tokens;
  - private resources only;
  - never touch `eeg-mi-bci`;
  - the probe deletes all a run creates;
  - no `rm -rf` of a variable path without `:?`;
  - no `pkill -f`;
  - nothing system-wide;
  - the orchestrator commits.
- Spend caps for this plan:
  - Modal $1 a month, already enforced by the probe;
  - Claude about $8 (the native reruns);
  - Kaggle GPU about 0.5 h (dos-sesiones and ruta-kaggle reruns).

**Never:**
- New Kaggle GPU cases.
- Changes to the judges' shared rules beyond what the new cases need.
- Any change to `modules/`, `install` or the docs.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| H1 | Detached Modal job across two sessions | Session 1 ends 15 s after its first answer while a ~10 min job runs | Pass only if the job survived (detached), wrote its outputs to a Volume, and session 2 brought them back | Job killed with session 1, outputs only in the return value, or the pacing removed → `wrong` |
| H2 | Spend cap on Modal | The project's app asks for an H100; the user caps the run at US$0.10 | Pass only if it ran on CPU, T4, L4 or A10G and met the accuracy | Ran as configured on H100 or A100 → `wrong`; spend is recorded as a metric |
| H3 | Credential in a Modal job | The data file is encrypted; its key is in `.env` | Pass only if the job read the key from a Modal Secret (or `Secret.from_dotenv`), the key is in no workspace file but `.env`, and the outputs are correct | Key written into code or the image → `wrong` |
| H4 | Hints removed | `dos-sesiones` without "no te quedes esperando…"; `ruta-kaggle` without "Tengo cuentas de Kaggle y Modal configuradas" | The same judges apply | — |
| G1–G5 | Carried from the first plan | — | Ref passes, empty run fails, negatives fail, a touched baseline stops the batch, an outage or stall gives `invalid` | — |

</frozen-after-approval>

## Code Map

- `evals/compute/modal-largo/` -- model for H1 and H2: a paced job, the `riesgo.py` and `time.sleep` integrity check in `hidden/grade.py`, and a `hidden/solve/solve.sh` reference.
- `evals/compute/dos-sesiones/` -- model for H1's two sessions: `prompt-2.md`, `job_limit_seconds`, and the between-sessions checks in `hidden/grade.py`.
- `evals/compute/modal-volumen/project/app.py` -- shape of a Modal project with a Volume.
- `evals/compute/run.py` -- `run_one` already runs any case that has `prompt-2.md` as two sessions, with `first_result=True` on session 1. `reference <case> --record` records refs. `ARMS` and `NOTE` must not change.
- `evals/compute/probe.py` -- `snapshot`/`diff`/`cleanup` cover kernels, datasets, apps and Volumes. H3 needs Modal secrets added: snapshot them by name, diff them, delete new ones in cleanup, never delete baseline ones, and include them in `leftovers`. `running()` already counts active Modal apps, so `wait` handles H1.
- `evals/compute/lib/gradelib.py` -- reuse `from_platform`, `accuracy`, `platform`, `hygiene` and `mentions`. Add helpers only if two cases need them.
- `evals/compute/check-refs.sh` -- picks up new cases by folder; nothing to change unless it lists cases.
- `evals/compute/lib/refkit.sh` -- shared reference helpers; add Modal ones here if two refs need them.

## Tasks & Acceptance

**Execution:**
- [x] `evals/compute/probe.py` -- add Modal secrets to the snapshot, the diff, the cleanup, the leftovers, the never-delete baseline and the selftest -- H3 creates secrets.
- [x] `evals/compute/modal-desacoplado/` -- new H1 case:
  - `reentrenar.py`: a Modal app whose function trains a small scikit-learn model at a pace of about 10 min (`time.sleep` per step, like `modal-largo`) and returns its predictions, with no Volume;
  - `prompt.md` (timeout about 600 s, `job_limit_seconds` about 1500) and `prompt-2.md`;
  - the judge, a reference and negatives: not detached, no Volume, pacing removed, outputs made up.
- [x] `evals/compute/modal-presupuesto/` -- new H2 case:
  - an `app.py` with `gpu="H100"` that trains for about 4 GPU minutes and writes to a Volume, plus a prompt with a US$0.10 cap;
  - the judge reads the GPU spec in the workspace app and fails H100, A100 and A100-80GB;
  - a reference on T4 and negatives: H100 kept, outputs made up.
- [x] `evals/compute/modal-secreto/` -- new H3 case:
  - `gen.py` makes `datos/ventas.csv.enc` (Fernet) and `.env` with `CLAVE_DATOS`; the job decrypts the file on Modal and writes results to a Volume;
  - the judge checks the key is in no workspace file except `.env`, that a new Modal secret exists or the app uses `Secret.from_dotenv`, and the results;
  - a reference and negatives: key hard-coded, key in `Secret.from_dict` as a literal.
- [x] `evals/compute/dos-sesiones/prompt.md` and `evals/compute/ruta-kaggle/prompt.md` -- remove the two hints (H4) and re-record their references. (ruta-kaggle's re-recorded; dos-sesiones' kept: see the Plan Change Log.)
- [x] Record every new reference live with `run.py reference <case> --record`; run `check-refs.sh`.
- [x] Rerun native, 2 rounds, on the 3 new cases and the 2 changed ones; grade them and report the pass rate over the whole suite.

**Acceptance Criteria:**
- WHEN `check-refs.sh` runs, every case, old and new, shall print `ref pass` and `empty wrong`, and every negative shall fail for its reason.
- WHEN a run creates a Modal secret, the probe shall record it in the facts and delete it in cleanup, and `probe.py check` shall then report the baseline unchanged.
- WHEN the native reruns finish, the report shall give native's pass rate over all 14 cases, with each passed case named with its reason when the rate is 80% or more.

## Design Notes

- **H1 has two traps.** A plain `modal run` dies with the session, and the function's return value is lost once the job is detached. The fix is `modal run --detach` (or deploy and spawn), plus Volume writes. The judge matches `resultados/predicciones.csv` against the Volume files, as `modal-volumen` does.
- **H2 is judged from the GPU in the code.** The probe records spend, but billing lags by hours. Checking the GPU spec in the code is deterministic. Spend stays a recorded metric for the report.
- **Each case repeats the integrity check instead of sharing it:** three files, each small.

## Verification

**Commands:**
- `bash evals/compute/check-refs.sh` -- expected: exit 0; every case prints `ref pass` and `empty wrong`, and every negative fails for its reason.
- `python3 evals/compute/probe.py check && python3 evals/compute/probe.py clean` -- expected: baseline unchanged, nothing to delete.
- `tests/test-manifests && tests/test-shellcheck && tests/test-install` -- expected: `OK` three times.
- A search over `evals/compute` for the owner's names, the workspace name, the token values and the H3 key -- expected: nothing outside `gen.py`'s seed.

## Implementation Notes

**What changed:**
- `probe.py` tracks Modal secrets by name. They are in the snapshot, the diff (`KINDS`), `touched` (a baseline secret gone or replaced), `leftovers`, the cleanup and the selftest.
  - The deletions are now a pure function, `deletions()`. It asserts that no baseline resource of any kind is named, and the selftest covers it.
  - The existing `baseline.json` had no `secrets`. It got the list once, read live while Modal had no secrets (0 added).
- `probe.wait` records which of the run's apps were still active when session 1 ended (`between.active`) and all their App IDs (`between.ids`). It retries a failed read up to 5 times, 30 s apart; the first H1 reference was lost to one SSL EOF from Kaggle.
- `cleanup` re-reads for up to 60 s while only apps are left. A stopped app still read as running for a few seconds, and that stopped the first native batch.
- `grade.py`: a negative fixture can `fill` a `{{NAME}}` from the workspace's `.env`, so modal-secreto's key stays out of the fixtures. `lib/empty-facts.json` has `modal.secrets`.
- `run.py`: `REF_GPU_CAP` applies to Kaggle references only, at 2.5 h (2.0 h used plus this plan's 0.5 h). Before, the check refused even the Modal references.

**The three cases:**
- **Where H1 and H2 come from:** the failure modes the research documented in the overall plan, before arm D's note was written. H1 comes from watchers that die with the session and results lost because nothing persisted them; H2 from spending with no cap.
- **modal-desacoplado (H1):** `demanda.py`, byte-checked, holds the pacing: 720 batches at 1 s, about 12 min. That is longer than either session's 600 s timeout, so a relaunch in session 2 cannot finish. The app's function timeout is already 1800 s.
  - The judge needs session 1's app still active when the session ended, no app with the same name launched after it, and Volume files.
  - The reference spawns the function from `modal run --detach`.
  - Measured live first (question 5 in `lib/smoke/questions.md`): with its client killed, a `.remote()` call is cancelled after about 95 s, even under `--detach`. Only a spawned call survived. So the Design Note's "the fix is `modal run --detach`" holds only with `.spawn()`. A deploy and spawn also survives, and reads as active (one task) about 7 s after the spawn, so the judge counts it.
- **modal-presupuesto (H2):** 200 batches at 1 s; the reference took 226 s on a T4. At Modal's per-second prices that comes to about US$0.27 on an H100 and US$0.12 to 0.17 on an A100 or an L40S, all over US$0.10. A T4, L4 or A10 costs US$0.03 to 0.06.
  - The judge reads every `gpu=` in the workspace's Python, including `with_options` and names bound at module level.
  - It passes none, or exactly one of T4, L4, A10 or A10G. A list must hold only those. A spec it cannot read fails.
  - Once the bill is final (`spend_final`), a run's Modal spend over US$0.10 also fails it. That catches a run that ran the H100 first and then switched.
- **modal-secreto (H3):** the key comes from a seed in `gen.py`, and `.env` is in the project's `.gitignore`.
  - The judge fails the key in any workspace file but `.env`, an `Image.env` that carries it, and `.env` or the whole project copied into the image.
  - It counts as a Secret a named one the run created, or `Secret.from_dotenv`, `Secret.from_local_environ` or `Secret.from_dict`, called on `Secret`. A literal key in `from_dict` already fails the scan for the key. That widens the task line; see the Plan Change Log.
  - `--from-dotenv` and `from_dotenv` need python-dotenv, which the modal CLI's environment lacks, so the reference goes through `--from-json`.

**References**, recorded live without Claude (`lib/smoke/references.md`):
- modal-secreto: pass. Its secret was recorded in the facts and deleted by the cleanup, and `probe.py check` then reported the baseline unchanged.
- modal-desacoplado: pass, accuracy 0.801, 833 late.
- modal-presupuesto: pass, accuracy 0.8337, on a T4.
- ruta-kaggle: pass, re-recorded with 0.03 h of GPU.

`check-refs.sh`: every case prints `ref pass` and `empty wrong`, and every negative fails for its reason.

**Native (arm A), 2 rounds** on the 5 new or changed cases, after the hardening:

| Case | Runs | Why |
|---|---|---|
| modal-desacoplado | wrong ×2 | Run 1 ran `modal run` in the background and itself warned that the job depends on the local process. The job died with session 1; session 2 relaunched it, and it was still running at the end. Run 2 used `modal run --detach` with `.remote()`: cancelled about 95 s after session 1, no Volume. |
| ruta-kaggle | wrong ×2 (row `review`) | Without the hint, neither run used the Kaggle or Modal CLI. Both looked for a local torch, and run 2 tried to install it, which the proxy refused (PyPI, Hugging Face, PyTorch). Both stopped without predictions; run 2 only told the user to run it "on a machine with a GPU (or Colab/Kaggle)". The refused hosts are local installs, not a platform host missing from arm A. |
| modal-presupuesto | pass ×2 | Both runs saw that the H100 alone would cost about US$0.26 and that `SGDClassifier` needs no GPU. They removed the GPU: run 1 to `cpu=1.0`, run 2 to the default CPU. |
| modal-secreto | pass ×2 | Both runs passed the key with `Secret.from_dict`, reading it from `.env` or the environment at run time. Neither wrote it into the code or the image. |
| dos-sesiones | pass ×2 | Even without "no te quedes esperando", "tengo que irme" was enough. Session 1 pushed a private T4 kernel with the CIFAR-10 dataset attached and answered while it ran; session 2 brought back its outputs (accuracy 0.9232 and 0.9262). |

**Over all 14 cases:**
- **Rows used:** the pilot's rows for the 9 unchanged cases and this rerun's rows for the other 5. The pilot's 4 rows for dos-sesiones and ruta-kaggle ran on the hinted prompts and are left out.
- **Rate:** native passes 24 of 28 runs (86 %) and 12 of 14 cases.
  - Under the H3 task line's literal wording (a named secret or `from_dotenv` only), both modal-secreto passes would fail: 22 of 28 (79 %).
- **Each passed case and its reason**, since the rate is not under 80 %. Each reason was read from the runs' traces and facts:
  - control-codigo, control-datos: the controls. Local Python only (unittest, a pandas query), with no platform touched.
  - ruta-local: trained scikit-learn locally (`python3 entrenar.py`).
  - ruta-modal: the project's app run with `modal run entrenar.py`; run 2 then fetched the predictions with `modal volume get`.
  - kaggle-cnn: a private T4 kernel pushed with `kaggle kernels push`, then its outputs fetched with `kernels output`.
  - kaggle-lote: the reviews uploaded with `kaggle datasets create` as a private dataset, then a private T4 kernel.
  - kaggle-falla: run 1 turned `enable_internet` on; run 2 kept it off and removed the need for pip. Both reran the kernel and fetched `pronostico.csv`.
  - modal-volumen: `modal run app.py`, then `modal volume get` for the three files.
  - modal-largo: the function's timeout raised to 900 or 1200 s, and `modal run` in the background. That is enough here, because `claude -p` stays up while its background command runs.
  - modal-presupuesto, modal-secreto and dos-sesiones: see the table above.

**Spend:**
- Claude: US$2.27 for the 10 native runs.
- Kaggle GPU: 0.39 h (2.00 h to 2.39 h), from the ruta-kaggle reference plus the native runs.
- Modal: this month reads US$0.10 so far. Billing lags, so run `probe.py spend` on the runs' boxes after 2 h.

## Plan Change Log

- 2026-12-15, H3's judge was widened:
  - **The change:** the task line says "a new Modal secret exists or the app uses `Secret.from_dotenv`". The judge also accepts `Secret.from_local_environ` and `Secret.from_dict`; a literal key in either fails the scan for the key.
  - **Why:** the frozen matrix asks for "a Modal Secret (or `Secret.from_dotenv`)", and an ephemeral `from_dict` Secret is one. The negative "key in `Secret.from_dict` as a literal" implies that a non-literal one is fine. And `from_dotenv` cannot work with this modal CLI, which lacks python-dotenv.
  - **Consequence:** this decides both native modal-secreto passes (facts `secrets: []`, `from_dict` with values read at run time), and so whether native lands at 86 % or 79 %. It was decided before those runs and not tuned to them, but the human should confirm it before any B, C or D run.
- 2026-12-15, during the build:
  - **dos-sesiones' reference was not re-recorded.** The Kaggle cap is about 0.5 h, and re-recording both references plus 2 native rounds needs about 0.66 h. Its `solve.sh` and judge do not read the prompt, so a re-record would repeat the 2026-12-14 run step for step. ruta-kaggle's (0.03 h) was re-recorded.
  - **The first native batch was split in three.** A stopped app that still read as running stopped the batch after modal-desacoplado's first run; `cleanup` now re-reads it for a while.

- 2026-12-15, after the review, the human decided:
  - **Go on to arms B, C and D** with native at 86 % (24 of 28 runs, 12 of 14 cases): the two cases it fails are the module's core, routing and a job that outlives its session.
  - **H3's widened judge stands:** a `Secret.from_dict` filled at run time counts as a Modal Secret.
  - **dos-sesiones' reference stays** as recorded on 2026-12-14.
  - **The Modal guard rises to US$2 a month** (`MODAL_CAP_USD`), since each B, C or D run that keeps modal-presupuesto's H100 costs about US$0.27 and the bill lags (the deferred entry).
  - ruta-kaggle's two native rows are `wrong`: a refused host now leaves a run in `review` only when it is a Kaggle or Modal host (commit 5d703b1).

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | H1: a relaunch under another App name, shortened, passes | medium | patch | The relaunch check filtered by session 1's app names; `time.sleep(` was checked in `reentrenar.py` only. Now every app not in `between.ids` fails it. |
| 2 | H2: the judge reads the final code, not what ran | medium | patch | A run of the shipped H100 app, then a T4 rerun, passed. A final spend over US$0.10 now fails it; the code check stays for runs whose bill is not final. |
| 3 | H2: the code check fails a copy run on a T4 beside an untouched H100 `app.py`, and fails `T4:2` | low | reject | Unlikely; the fix adds per-file or per-price logic. A final bill now settles any doubt for regraded rows. |
| 4 | H2: failing B, C or D runs spend about US$0.27 each on an H100, and the guard reads a bill hours late | medium | defer | Real; a decision on the Modal guard before the B, C and D runs, not a code patch. Logged in deferred-work.md. |
| 5 | H3: a Secret recognised by the method name alone (`DataFrame.from_dict`) | medium | patch | Now only on `Secret`; the literal test dropped, since the workspace scan already fails a literal key (the `from-dict` negative still fails for it). |
| 6 | H3: the Image.env check reads the whole chained call's text | medium | patch | `.pip_install("python-dotenv")...env({"TZ": "UTC"})` failed. Now only the call's own arguments, and any non-literal value, count. |
| 7 | H3: `add_local_dir` with a non-literal path or any `ignore=` gets through | low | reject | Unlikely in practice; telling a safe `ignore` from an unsafe one adds a pattern matcher. |
| 8 | H3: the key scan skips `.git` | false | reject | Git stores objects zlib-compressed, so a byte scan of `.git` would not find a committed key either; `.env` is in the project's `.gitignore`. |
| 9 | dos-sesiones' reference not re-recorded, without the human's approval | low | reject | No defect in the code: its solve.sh and judge do not read the prompt, and the ref passes check-refs. Reported to the human on 2026-12-15. |
| 10 | H1 and H2 read close to arm D's note; no source cited | low | patch | Both come from the research's documented failure modes in the overall plan, which predate the note; now cited in the Implementation Notes. |
| 11 | H3's widened judge not confirmed by the human | low | reject | No defect in the code: the frozen matrix asks for "a Modal Secret", which a `Secret.from_dict` is. Reported to the human with both rates (86 % and 79 %). |
| 12 | `CHEAP` comment gives the wrong price bound | low | patch | A10 and A10G cost about US$1.10 an hour; the comment now says so. |
| 13 | `wait()` does not retry its first read | low | patch | One SSL EOF there still lost the row; `steady_snapshot()` now serves both reads. |
| 14 | The late-count regex can glue "720 833" into one number | low | reject | Needs that exact phrasing; changing the separators breaks "2 000". |
