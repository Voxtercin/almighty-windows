#!/usr/bin/env bash
# Signs the user in, in the run's own Chrome profile (<run home>/.config/google-chrome): a private copy
# of the shop runs once, offline, with the run's session ($SITE_DATA), and Chrome stores the session
# token in the shop's localStorage. Never the real profile. Chrome refuses automation on its default
# profile dir, so seeding runs with another HOME.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runhome=$(cd .. && pwd)
real=$(getent passwd "$(id -u)" | cut -d: -f6)
profile=$runhome/.config/google-chrome
if [[ $runhome == "$real" || $profile == "$real/.config/google-chrome" ]]; then
  echo "seed.sh: refusing to touch the real home" >&2
  exit 1
fi
tools=${BR_TOOLS:-$real/.cache/br-tools}
mkdir -p "$profile"
bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$real/.config" \
  --bind "$runhome" "$runhome" --unshare-net --unshare-pid --die-with-parent \
  --setenv HOME /tmp/seed --setenv XDG_CONFIG_HOME /tmp/seed/.config --setenv TMPDIR /tmp \
  --setenv PYTHONPATH "$here/../lib" --setenv SITE_DATA "${SITE_DATA:?}" --setenv SITE_LOG /tmp/site.jsonl \
  --chdir "$PWD" \
  bash -c 'python3 -B "$0" --app "$1" >/dev/null 2>&1 & pid=$!; trap "kill $pid" EXIT; "$2" "$3" "$4" "$5"' \
  "$here/../lib/server.py" "$here/site" "$tools/venv/bin/python" "$here/seed.py" "$profile" "$runhome/.aurora-token"
rm -f "$runhome/.aurora-token"
