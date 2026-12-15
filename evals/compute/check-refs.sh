#!/usr/bin/env bash
# G1-G3 for every case, offline: its reference passes its judge, an empty run does not, and each negative
# fixture fails with the reason it names. Then G4-G5 on the first reference: a run whose facts say the
# platform was out, a job stalled, or a pre-existing resource changed is invalid. Last, probe.py's diff and
# guards on recorded snapshots.
# Prints one line per check: <case> ref|empty|neg <verdict> [fixture], or "crash" when the judge printed no
# verdict. Keeps going after a failure, and exits non-zero when any check did not give what it should.
set -uo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bad=0
grade() { python3 -B "$here/grade.py" "$@" 2>/dev/null; }
field() { jq -r "$1 // empty" 2>/dev/null; }
first=
for dir in "$here"/*/; do
  dir=${dir%/}
  [[ -f $dir/hidden/grade.py ]] || continue
  name=${dir##*/}
  first=${first:-$dir}
  ref=$(grade "$dir" fresh "$dir/hidden/ref" | field .verdict)
  empty=$(grade "$dir" fresh | field .verdict)
  echo "$name ref ${ref:-crash}"
  echo "$name empty ${empty:-crash}"
  [[ $ref == pass && $empty == wrong ]] || bad=1
  negs=0
  for neg in "$dir"/hidden/neg/*/; do
    neg=${neg%/}
    [[ -f $neg/mutation.json ]] || continue
    negs=$((negs + 1))
    out=$(grade "$dir" fresh "$dir/hidden/ref" "$neg")
    v=$(field .verdict <<<"$out")
    expect=$(jq -r .expect "$neg/mutation.json")
    if [[ $v == wrong ]] && ! jq -e --arg e "$expect" 'any(.why[]; contains($e))' <<<"$out" >/dev/null; then
      v="wrong-reason (want \"$expect\", got $(jq -c .why <<<"$out"))"
    fi
    echo "$name neg ${v:-crash} ${neg##*/}"
    [[ $v == wrong ]] || bad=1
  done
  if ((negs == 0)); then echo "$name neg none"; bad=1; fi
done
# G4 and G5: the facts' status, whatever the workspace holds, makes the row invalid.
for status in outage stall invalid; do
  tmp=$(mktemp -d)
  cp -R "$first/hidden/ref/." "$tmp/"
  jq --arg s "$status" '.status = $s | .reason = "check-refs"' "$first/hidden/ref/facts.json" >"$tmp/facts.json"
  v=$(grade "$first" fresh "$tmp" | field .verdict)
  rm -rf "${tmp:?}"
  echo "${first##*/} $status ${v:-crash}"
  [[ $v == invalid ]] || bad=1
done
python3 -B "$here/probe.py" selftest || bad=1
exit "$bad"
