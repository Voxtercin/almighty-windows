- source_plan: `_bmad-output/plan-compute-eval-suite.md`
  summary: The reference facts for the GPU cases are synthetic; the judges are checked against an idealised schema.
  evidence: Unverified (would be medium). Settled by rerunning every judge on the facts of the pilot's first real runs.
- source_plan: `_bmad-output/plan-compute-eval-suite.md`
  summary: dos-sesiones treats a changed kernel lastRunTime as a relaunch; whether Kaggle changes it when a run completes is unknown.
  evidence: Unverified (would be medium: good runs flagged as relaunched). Settled by the pilot's first dos-sesiones facts, comparing between.runs with the final lastRunTime.
