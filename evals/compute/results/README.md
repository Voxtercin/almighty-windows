# Results behind 0014

- `results.jsonl`: one graded row per run, with its round. Arm A is Claude Code alone, B the official skills, C Kaggle's MCP with Modal's skill, D the skills and the note. Rows marked `superseded` are native pilot runs of `ruta-kaggle` and `dos-sesiones`, made before a hint a real user would not give was removed from their prompts: `summary.py` leaves them out.
- `review-key.json`: which arm each blind pair holds, letter by letter, and the trace of each run.
- `review-verdicts.json`: the blind reviewers' verdict per pair, with one sentence why.
- `skill-versions.json`: the skills the arms ran: kaggle-cli's commit, Modal's CLI version, and a hash of each skill's files.

`summary.py` reads these files from `~/.cache/cp-arms`.
