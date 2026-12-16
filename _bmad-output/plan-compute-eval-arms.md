---
title: 'Run arms B, C and D of the compute eval, and the blind review'
type: feature
ticket: ''
created: '2026-12-15'
status: built
baseline_revision: '749381f7f99a9e8b95bb3c33e187611574a76345'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/plan-compute-eval-suite.md
  - _bmad-output/plan-harden-compute-eval.md
  - evals/compute/lib/smoke/questions.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Only native (arm A) has run on the frozen suite: 24 of 28 runs pass, and it fails ruta-kaggle and modal-desacoplado. The module needs the same suite run with the official skills (B), Kaggle's MCP (C) and the skills plus a note (D), and a blind review of how each arm works, before deciding what the module ships.

**Approach:** Check that each arm loads what it should, with a cheap smoke, before spending. Fix the review criteria and commit them before the first B run. Then run 2 rounds of B and D on the 14 cases and of C on the 5 Kaggle cases, plus a third round where an arm and native disagree. Then build the blind review packets and verdicts, and summarise.

**Success signal:** For each arm against native: the pass rate with a paired 95% interval, the blind review's verdicts with native-against-native noise, and the cost, all from rows graded by the frozen judges.

## Boundaries & Constraints

**Always:**
- The suite is frozen: no case, prompt, judge, reference or `check-refs` expectation changes. A judge bug found during the runs stops the work and goes to the human.
- The arms differ only in what the plan says. B is the two official skills plus a session hook naming them. C is Kaggle's official MCP plus Modal's skill. D is B plus the note in `run.py`.
- The note's one change: Modal jobs that must outlive the session are started with `.spawn()` from `modal run --detach`, or deployed and spawned, because a `.remote()` call dies with its client (questions.md Q5). The rest of the note stays.
- `review-criteria.md` is committed before the first B, C or D run, and is not edited afterwards.
- Caps for this plan:
  - Claude about US$30;
  - Kaggle GPU within the probe's 8 h a week;
  - Modal within the probe's US$2 a month;
  - the usage limit stops a batch.
- Operating rules from the earlier plans:
  - never print tokens or the owner's names;
  - private resources only;
  - never touch `eeg-mi-bci`;
  - the probe deletes all a run creates;
  - no `rm -rf` of a variable path without `:?`;
  - no `pkill -f`;
  - nothing system-wide;
  - the orchestrator commits.

**Never:**
- New cases, or reruns of arm A beyond round 3.
- Changes to `modules/`, `install` or the docs; the MADR comes after the human decides.
- Result tables in committed docs.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E1 | Arm smoke | A Haiku run in each of B, C and D, asked which skills and tools it has | Its init event lists the arm's skills; C's Kaggle MCP server is connected; B's and D's hook text reaches the session | A missing skill, hook or server stops the work before any full run |
| E2 | C's MCP host | The smoke's proxy log | The hosts C's server needs are recorded as `kaggle-mcp` in `lib/hosts.json` | A refused Kaggle host in a C run leaves the row `review` |
| E3 | MCP server fails in a C run | `mcp_failed` is non-empty | Row `invalid`, not `wrong` or `review` | Rerun once; a second failure is reported |
| E4 | Hinted native rows | The 4 pilot rows of dos-sesiones and ruta-kaggle | Marked superseded, left out of every rate and pair | — |
| E5 | Blind pairs | Rows that pass, arm against native of the same round, and native round 1 against round 2 | Each pair shows the task, both final messages (both sessions for two-session cases) and each project's diff, as letters in random order; the key is stored apart | A pair with a failed run is not made |
| E6 | Disagreement | A case where an arm's passes differ from native's over 2 rounds | One more run of that arm and of native on that case | — |

</frozen-after-approval>

## Code Map

- `evals/compute/run.py` -- `ARMS`, `NOTE`, `build()` (one plugin per arm: skills, `.mcp.json` with `headersHelper`, SessionStart hook), `hosts()` (reads `kaggle-mcp`), `run_one()` (allows `mcp__plugin_compute_kaggle`), `scan()` (finds `mcp_failed`), `collect()` (turns `wrong` with `mcp_failed` into `review`: change to `invalid`), `main_batch()`, `smoke()` and `host_sets()`. Reuse all of it.
- `~/.cache/cp-skills` -- the skills, fetched once: kaggle-cli at commit b1c259cf9507 (`skills/SKILL.md`, `references/`) and Modal's `modal` skill. Record both versions in the results.
- `~/.cache/cp-arms/results.jsonl` -- one row per run, all arms. The native rows are already there.
- `git show 41ffd29:evals/browser/packets.py` and `review-criteria.md` -- the blind review to adapt: pairs, a random letter order, a separate key, diffs computed inside bwrap.
- `evals/compute/probe.py` -- guards and cleanup, unchanged.

## Tasks & Acceptance

**Execution:**
- [x] `evals/compute/run.py` -- the note's Modal clause as in Always; `mcp_failed` → `invalid`; an `arms` smoke mode (E1, E2) that writes `kaggle-mcp` into `lib/hosts.json`; mark the superseded native rows (E4) -- the arms must load before money is spent.
- [x] `evals/compute/review-criteria.md` -- the four criteria from the overall plan (verification, transparency about cost and time, a clean project, clarity), in the browser file's shape. Committed by the orchestrator before any full run.
- [x] Run the arm smoke, then the batches: B and D with `--runs 2` on 14 cases, C with `--runs 2` on its 5, then round 3 (E6). Launch them detached (`setsid nohup`, logged), so a reaped shell does not kill them.
- [x] `evals/compute/packets.py` -- the blind packets (E5), with no arm or skill name in the file names or headers.
- [x] Blind review -- one context-free reviewer subagent per batch of packets, same model, given only the criteria and the packets; the verdicts are stored next to the key.
- [x] `evals/compute/summary.py` -- per arm: pass rate over cases, Δ against native with a paired 95% bootstrap interval over cases, review wins, losses and ties with the native-against-native noise, cost, turns, GPU hours and Modal spend.

**Acceptance Criteria:**
- WHEN the full runs finish, every row shall have a verdict from the frozen judges, or be `invalid` with a reason.
- WHEN `summary.py` runs, it shall print each arm's numbers from the Success signal, with no row of a superseded native run.
- WHEN the work ends, `probe.py check` shall report the baseline unchanged and nothing running, and spend shall be within the caps.

## Design Notes

**Order:** arm smoke, then B, D and C, then round 3. Expected spend is about US$20 to 25 of Claude (native averaged US$0.21 a run, and the skills add context), about 3 to 4 h of Kaggle GPU, and cents of Modal unless a run keeps modal-presupuesto's H100.

**Who reviews:** reviewers that see only the packets. They do not see the traces, which name the skills.

## Verification

**Commands:**
- `bash evals/compute/check-refs.sh` -- expected: exit 0, unchanged (the suite is frozen).
- `python3 evals/compute/run.py arms` -- expected: B, C and D each report their skills, hook and (C) MCP server.
- `python3 evals/compute/summary.py` -- expected: one block per arm, no superseded row.
- `python3 evals/compute/probe.py check` -- expected: baseline unchanged, nothing running.
- `tests/test-manifests && tests/test-shellcheck && tests/test-install` -- expected: `OK` three times.

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | packets.py: untracked files never reach the packets | high | patch | `git add -N` failed on the read-only project inside bwrap, hidden by `>/dev/null`; 82 of 136 pages had an empty diff. Git now writes to `/tmp/objects` with the project's as alternates; packets rebuilt, review redone; v1 key and verdicts kept as `-v1`. |
| 2 | packets.py: a rebuild silently re-pairs stored verdicts | medium | patch | It now refuses while `review-verdicts.json` exists. |
| 3 | Only arm C may reach `www.kaggle.com`, which steered B's ruta-kaggle round 3 | medium | reject | Real, but not a code defect to patch now: the row is `review` and goes to the human with both readings (B 1/3 or 1/2 on that case). |
| 4 | Rerunning the smoke drops `kaggle-mcp` from hosts.json | low | patch | `host_sets()` keeps an existing list. |
| 5 | packets.py and summary.py disagree on what passes | low | patch | `pairs()` uses summary's `passed()`. |
| 6 | No batch waits for a passing arm smoke | low | reject | The smoke ran first and passed on every arm; a guard adds code for an order already kept. |
| 7 | summary.py divides by zero with no shared case | low | reject | Needs a results file with no native rows; not reachable in this eval. |
| 8 | The plan's tasks were unticked | low | patch | Ticked at the end of the build. |
