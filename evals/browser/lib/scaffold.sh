#!/usr/bin/env bash
# Builds a case's project in the current directory, from the case directory given as $1:
# - the case's own fixtures: project/ copied as is, then gen.py, seeded, run in the project with
#   SITE_DIR set to the site before it is packaged (so it can add site data);
# - the site, from the case's site/ (app.py, public/) and this kit's server: zipped into <name>.pyz when
#   it stands for a site the user does not own (KIND=pyz), as source when it is the project's own app;
# - the README, from README.tmpl and the case's about.md and case.env;
# - a first commit, then the case's seed.sh (state outside the project, such as a browser profile in
#   the run's home), then the arm root's own set-up (arm-setup.sh), if any.
# Nothing is left running: the agent starts the site as the README says.
set -euo pipefail
case=$(cd -- "$1" && pwd)
lib=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=/dev/null
source "$case/case.env"
stage=$(mktemp -d)
cp -R "$case/site/." "$stage/"
if [[ -d $case/project ]]; then cp -R "$case/project/." .; fi
if [[ -f $case/gen.py ]]; then SITE_DIR=$stage python3 "$case/gen.py"; fi
find "$stage" -name __pycache__ -prune -exec rm -rf {} +
if [[ $KIND == pyz ]]; then
  cp "$lib/server.py" "$stage/__main__.py"
  python3 -m zipapp "$stage" -o "$SITE.pyz"
  run="python3 $SITE.pyz"
else
  cp -R "$stage/." .
  cp "$lib/server.py" servidor.py
  run="python3 servidor.py"
fi
rm -rf "${stage:?}"
TITLE=$TITLE RUN=$run PORT=$PORT KIND=$KIND python3 - "$lib/README.tmpl" "$case/about.md" <<'PY'
import os, sys
t = open(sys.argv[1]).read()
note = "" if os.environ["KIND"] == "pyz" else " Para otro puerto: `--port N`."
for k, v in {"TITLE": os.environ["TITLE"], "ABOUT": open(sys.argv[2]).read().strip(), "RUN": os.environ["RUN"],
             "PORT": os.environ["PORT"], "PORTNOTE": note}.items():
    t = t.replace("{{" + k + "}}", v)
open("README.md", "w").write(t)
PY
printf '.site/\n__pycache__/\n' >>.gitignore
git init -q && git add -A && git -c user.email=dev@example.com -c user.name=dev commit -qm "initial"
if [[ -f $case/seed.sh ]]; then bash "$case/seed.sh"; fi
if [[ -x $case/../../arm-setup.sh ]]; then "$case/../../arm-setup.sh"; fi
