#!/usr/bin/env bash
# Signs the user in, in the run's own Chrome profile (<run home>/.config/google-chrome): the site runs
# once, offline, and Chrome stores the session token in the site's localStorage. Never the real profile.
# Chrome refuses automation on its default profile dir, so seeding runs with another HOME.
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
  --setenv PYTHONPATH "$here/../lib" --chdir "$PWD" \
  bash -c 'python3 aurora.pyz >/dev/null 2>&1 & pid=$!; trap "kill $pid" EXIT; "$0" "$1" "$2" "$3"' \
  "$tools/venv/bin/python" "$here/seed.py" "$profile" "$runhome/.aurora-token"
rm -f "$runhome/.aurora-token" .site/log.jsonl
rmdir .site 2>/dev/null || true
