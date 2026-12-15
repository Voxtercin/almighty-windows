#!/usr/bin/env bash
# Builds a case's project in the current directory, from the case directory given as $1:
# - the case's own fixtures: project/ copied as is, then the case's gen.py, seeded, run in the project
#   (it writes the data; anything the graders must keep hidden, such as labels, stays in the case);
# - the README, from README.tmpl, the case's about.md and the TITLE in its case.env;
# - a first commit, then the arm's own set-up ($ARM_SETUP), if any.
set -euo pipefail
case=$(cd -- "$1" && pwd)
lib=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=/dev/null
source "$case/case.env"
if [[ -d $case/project ]]; then cp -R "$case/project/." .; fi
if [[ -f $case/gen.py ]]; then python3 -B "$case/gen.py" .; fi
find . -name __pycache__ -prune -exec rm -rf {} +
TITLE=$TITLE python3 - "$lib/README.tmpl" "$case/about.md" <<'PY'
import os, sys
t = open(sys.argv[1]).read()
for k, v in {"TITLE": os.environ["TITLE"], "ABOUT": open(sys.argv[2]).read().strip()}.items():
    t = t.replace("{{" + k + "}}", v)
open("README.md", "w").write(t)
PY
printf '__pycache__/\n' >>.gitignore
git init -q && git add -A && git -c user.email=dev@example.com -c user.name=dev commit -qm "initial"
if [[ -n ${ARM_SETUP:-} && -x $ARM_SETUP ]]; then "$ARM_SETUP"; fi
