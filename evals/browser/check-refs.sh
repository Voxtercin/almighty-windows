#!/usr/bin/env bash
# G1 and G2 for every case: its reference solution passes its grader, and an empty workspace does not.
# Prints one line per check: <case> ref|empty <verdict>, or "crash" when the grader printed no verdict.
# Keeps going after a crash, and exits non-zero when any check did not give what it should.
set -uo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bad=0
verdict() { python3 -B "$here/grade.py" "$@" 2>/dev/null | jq -r '.verdict // empty' 2>/dev/null; }
for dir in "$here"/*/; do
  dir=${dir%/}
  [[ -f $dir/hidden/grade.py ]] || continue
  name=${dir##*/}
  ref=$(verdict "$dir" fresh "$dir/hidden/ref")
  empty=$(verdict "$dir" fresh)
  echo "$name ref ${ref:-crash}"
  echo "$name empty ${empty:-crash}"
  [[ $ref == pass && $empty == wrong ]] || bad=1
done
exit "$bad"
