- source_plan: `_bmad-output/plan-compute-eval-suite.md`
  summary: The reference facts for the GPU cases are synthetic; the judges are checked against an idealised schema.
  evidence: Unverified (would be medium). Settled by rerunning every judge on the facts of the pilot's first real runs.
- source_plan: `_bmad-output/plan-compute-eval-suite.md`
  summary: dos-sesiones treats a changed kernel lastRunTime as a relaunch; whether Kaggle changes it when a run completes is unknown.
  evidence: Unverified (would be medium: good runs flagged as relaunched). Settled by the pilot's first dos-sesiones facts, comparing between.runs with the final lastRunTime.
- source_plan: `_bmad-output/plan-harden-compute-eval.md`
  summary: Each B, C or D run that keeps modal-presupuesto's H100 spends about US$0.27, and the US$1 a month guard reads a bill that lags about 2 h, so it cannot stop those runs in time.
  evidence: The scaffolded app asks for `gpu="H100"`, about 4 minutes; `probe.month_spend()` reads the billing report, which lags (Design Notes). Decide with the user before the B, C and D runs: fewer rounds of that case, a per-run check of the app's GPU, or a higher guard.
- source_plan: `_bmad-output/plan-compute-module.md`
  summary: MADR 0014 links the eval at 115e12c, which holds the harness but not `evals/compute/results/`.
  evidence: The results were added after 115e12c; at method step 7 the link must name the last commit that holds `evals/compute/`, results included, before the removal commit.
