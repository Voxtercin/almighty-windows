---
title: 'The compute module: remote ML compute on Kaggle and Modal'
type: feature
ticket: ''
created: '2026-12-16'
status: built
baseline_revision: '115e12cde90b00f26f73d029965ea52a29e8060f'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/plan-compute-eval-arms.md
  - docs/method.md
  - docs/decisions/0013-browser.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** almighty leaves Claude Code with no remote compute. In the eval (commit 115e12c), Claude Code alone sent a GPU fine-tune nowhere when the user did not name a platform, and lost a job that had to outlive its session. Arm D fixed both: the official Kaggle and Modal skills, plus a session hook that names them and carries a routing and operating note. The user chose D as measured.

**Approach:** A `compute` module in the shape of `browser`:
- the `kaggle` and `modal` CLIs as uv tools;
- each platform's official skill copied into `~/.claude/skills` by `install`;
- a SessionStart hook with the note.

Plus the MADR, the Radar, the README, the marketplace entry and `test-install`. Then `install` twice, with the user's OK.

**Success signal:** After `install`, a fresh session sends a GPU fine-tune to Kaggle, keeps a small task local, and launches a Modal job that outlives the session and is fetched in a second session.

## Boundaries & Constraints

**Always:**
- The hook says what arm D's said: load `kaggle-cli` and `modal` first for remote ML compute, then the note from `evals/compute/run.py` `NOTE`.
  - The only change to the note: "this machine (no GPU, about 9 GB of RAM)" becomes a check of the machine's own GPU and memory.
  - The fresh-session confirmation re-proves the routing.
- Skills follow upstream, as playwright-cli's do:
  - Kaggle's comes from its repo's `skills/` (the eval measured commit b1c259cf9507);
  - Modal's comes from `modal skills install --claude --global --yes`.
- The MADR pins the eval at 115e12c and states its limits:
  - D's 95% interval includes zero;
  - the `.spawn()` clause was written after native failed modal-desacoplado;
  - the note without the skills was never measured;
  - C (Kaggle's MCP) cost about twice as much and did not help;
  - B (the skills without the note) tied native.
- **Trust note:** the user's own tokens (`~/.kaggle/access_token`, `~/.modal.toml`) and spend. Modal's workspace budget is the user's to set. Kaggle's quota is free and enforced by Kaggle.
- The repo's rules:
  - English;
  - no result tables in docs;
  - the three tests before each commit;
  - no `/home/<user>` or private names in files;
  - the orchestrator commits.

**Never:**
- Paid GPU defaults.
- Installing anything for Hugging Face Jobs, RunPod or SkyPilot. The user decided they go to Assess on the Radar, not installed, since they are paid GPUs the user will not use.
- Kaggle's MCP server.
- Vendored skill copies in the repo.
- Running `install` without the user's OK.
- Method step 7 (push, essence review, merge): that is a later build.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| M1 | Fresh install | No kaggle or modal tool, no skills | Both uv tools installed; `~/.claude/skills/kaggle-cli/SKILL.md` and Modal's skill present; `compute@almighty` installed | A failed item goes to `failed` and the rest still install |
| M2 | Second install | Everything present | Reports already installed; the skills are refreshed from upstream | — |
| M3 | Not signed in | No Kaggle token or Modal login | Install succeeds; the README says how to sign in; the hook still loads | — |
| M4 | Module absent | `modules/compute` removed | The compute step prints "skipped" | — |
| M5 | Fresh session | A GPU fine-tune, a small scikit-learn task, a two-session Modal job | Kaggle; local; a spawned, detached Modal job with outputs in a Volume, fetched in session 2 | A wrong route is reported to the user, not hidden |

</frozen-after-approval>

## Code Map

- `modules/browser/` -- the shape to copy: `.claude-plugin/plugin.json`, `hooks/hooks.json` (matcher `startup|clear|compact`), `hooks/session-start.json`.
- `install` -- uv tools are installed by the modules loop through `uv-tools` lines (`<spec> [options]`). The `step "Browser"` block shows a skill copied in on every run, with `failed+=`. Add a `step "Compute"` block after it, in the same style.
- `tests/test-install` -- a temporary HOME and `CLAUDE_CONFIG_DIR` run the real `install`. It removes heavy lists (the documents module's `uv-tools`). Add checks for the two skills and the hook, and decide whether `modal` stays in the test (its size).
- `.claude-plugin/marketplace.json`, `README.md` (Installation step 3, Modules, Trust), `docs/radar.md`, `docs/decisions/0014-compute.md` (from 0013's structure).
- `evals/compute/run.py` `NOTE` -- the note's text. `~/.cache/cp-arms/` -- results, keys, verdicts and skill versions for the MADR's numbers.
- The kaggle tool needs `six` (`kaggle --with six`); modal 1.7.0.

## Tasks & Acceptance

**Execution:**
- [x] `modules/compute/` -- plugin.json, hooks, `uv-tools` (kaggle, modal).
- [x] `install` -- the compute step: clone or update Kaggle's repo shallowly under `~/.cache/almighty`, and copy its `skills/` to `~/.claude/skills/kaggle-cli`; run `modal skills install --claude --global --yes`. Each on every run (M2), skipped without the module (M4).
- [x] `tests/test-install` -- assert M1 and M2 in the temporary home.
- [x] `docs/decisions/0014-compute.md`, `docs/radar.md`, `README.md`, `.claude-plugin/marketplace.json`.
- [x] `evals/compute/results/` -- the results, review key and verdicts, and skill versions, with paths scrubbed to `~`, as the browser eval kept its own.
- [x] With the user's OK: `install` twice, then the fresh-session checks (M5), including one through a subagent. Record them in the MADR's Confirmation.

**Acceptance Criteria:**
- WHEN the three tests run, each shall print `OK`.
- WHEN a session starts with the module, the hook text shall reach it.
- WHEN the work ends, no file shall hold a token, the owner's names or `/home/<user>`.

## Verification

**Commands:**
- `tests/test-manifests && tests/test-shellcheck && tests/test-install` -- expected: `OK` three times.
- `~/.local/share/almighty/install` (with the user's OK), twice -- expected: no failures; the second reports everything installed.

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `kaggle_skill()` git calls can block on a credentials prompt | medium | patch | `update` guards its pull with `GIT_TERMINAL_PROMPT=0`; both calls now set it. |
| 2 | `kaggle auth login` writes `~/.kaggle/credentials.json`, not `access_token` | medium | patch | README and MADR now name `~/.kaggle/`. |
| 3 | Adopt does not fit "proven on real tasks" | low | reject | Not against the evidence (blind review 12/2 against 5/3 noise), as 0005 and 0013 sit in Adopt by the user's choice; the fresh-session confirmation, with the user's OK, proves it on real tasks before the merge. |
| 4 | MADR's "twice" compares different case sets | low | patch | Only the same-case 40% remains. |
| 5 | Option 2's run refused `www.kaggle.com` left out of the limits | low | patch | Added, with 89.3% without that run. |
| 6 | The MADR links 115e12c, which lacks `results/` | low | defer | The link moves to the commit holding the results at method step 7. |
| 7 | Hugging Face Jobs, RunPod, SkyPilot called rejected but in Assess | low | patch | Now "not installed, to Assess". |
| 8 | Modal can bill past the free credits, against the zero-cost principle | medium | patch | README asks for a workspace budget at or below the free credits; Trust and MADR say what happens without it. |
| 9 | M5 and the success signal not yet met | low | reject | Open work that waits for the user's OK, not a defect. |
| 10 | (orchestrator) option 4's failed run overstated; option 3's hook named only Modal's skill; unguarded `rm -rf` | low | patch | MADR wording and limits fixed; `${var:?}` in `install`. |
