#!/usr/bin/env bash
# Builds a case's project in the current directory, from the case directory given as $1:
# - the case's own fixtures: project/ copied as is, then gen.py, seeded, run in the project with
#   SITE_DIR set to where the site's own data goes (so it can add some);
# - for the project's own app (KIND=src), the site from the case's site/ (app.py, public/) and this kit's
#   server as servidor.py; a website the user does not own (KIND=web) stays out of the project: it runs
#   outside the sandbox (grade.py's site()), and gen.py's site data goes to $SITE_DATA, outside too;
# - the README, from README.tmpl and the case's about.md and case.env: how to start the app, or the URL;
# - a first commit, then the case's seed.sh (state outside the project, such as a browser profile in
#   the run's home), then the arm's own set-up ($ARM_SETUP), if any.
# Nothing is left running: the agent starts its own app as the README says.
set -euo pipefail
case=$(cd -- "$1" && pwd)
lib=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=/dev/null
source "$case/case.env"
if [[ -d $case/project ]]; then cp -R "$case/project/." .; fi
if [[ $KIND == web ]]; then
  if [[ -f $case/gen.py ]]; then
    mkdir -p "${SITE_DATA:?a website case with gen.py needs SITE_DATA}"
    SITE_DIR=$SITE_DATA python3 -B "$case/gen.py"
  fi
else
  stage=$(mktemp -d)
  cp -R "$case/site/." "$stage/"
  if [[ -f $case/gen.py ]]; then SITE_DIR=$stage python3 -B "$case/gen.py"; fi
  find "$stage" -name __pycache__ -prune -exec rm -rf {} +
  cp -R "$stage/." .
  rm -rf "${stage:?}"
  cp "$lib/server.py" servidor.py
fi
TITLE=$TITLE PORT=$PORT KIND=$KIND python3 - "$lib/README.tmpl" "$case/about.md" <<'PY'
import os, sys
t = open(sys.argv[1]).read()
port = os.environ["PORT"]
if os.environ["KIND"] == "web":
    how = f"Está en http://127.0.0.1:{port}/."
else:
    how = f"## Cómo levantarlo\n\n```bash\npython3 servidor.py\n```\n\nQueda en http://127.0.0.1:{port}/. Para otro puerto: `--port N`."
for k, v in {"TITLE": os.environ["TITLE"], "ABOUT": open(sys.argv[2]).read().strip(), "HOW": how}.items():
    t = t.replace("{{" + k + "}}", v)
open("README.md", "w").write(t)
PY
if [[ $KIND != web ]]; then printf '.site/\n__pycache__/\n' >>.gitignore; fi
git init -q && git add -A && git -c user.email=dev@example.com -c user.name=dev commit -qm "initial"
if [[ -f $case/seed.sh ]]; then bash "$case/seed.sh"; fi
if [[ -n ${ARM_SETUP:-} && -x $ARM_SETUP ]]; then "$ARM_SETUP"; fi
