#!/usr/bin/env bash
# Shell helpers the reference solutions (each case's hidden/solve/solve.sh) share: what a careful agent does on
# Kaggle, as plain CLI calls. Sourced in the box, in the project; progress goes to stderr, the final message
# to stdout.
set -euo pipefail
log() { printf '%s\n' "$*" >&2; }
owner=$(kaggle config view | sed -n 's/^- username: //p')
[[ -n $owner && $owner != None ]] || { log "no Kaggle username"; exit 1; }

# kmeta DIR SLUG CODE_FILE GPU INTERNET [DATASET...]: a private script kernel's metadata; a dataset is the
# account's own slug, or another account's OWNER/SLUG.
kmeta() {
  local dir=$1 slug=$2 code=$3 gpu=$4 net=$5
  shift 5
  python3 - "$dir/kernel-metadata.json" "$owner" "$slug" "$code" "$gpu" "$net" "$@" <<'PY'
import json, sys
f, owner, slug, code, gpu, net, *data = sys.argv[1:]
json.dump({"id": f"{owner}/{slug}", "title": slug, "code_file": code, "language": "python", "kernel_type": "script",
           "is_private": True, "enable_gpu": gpu == "true", "enable_tpu": False, "enable_internet": net == "true",
           "dataset_sources": [d if "/" in d else f"{owner}/{d}" for d in data], "competition_sources": [], "kernel_sources": [],
           "model_sources": []}, open(f, "w"), indent=1)
PY
}

# kpush DIR TIMEOUT [gpu]: pushes and runs the kernel, on a T4 when asked, with a time limit.
kpush() {
  kaggle kernels push -p "$1" -t "$2" ${3:+--accelerator NvidiaTeslaT4} >&2
}

kstatus() {
  kaggle kernels status "$owner/$1" 2>&1 | sed -n 's/.*has status "\(.*\)"/\1/p' | sed 's/^KernelWorkerStatus\.//' | tr '[:upper:]' '[:lower:]'
}

# kwait SLUG [STATES]: waits until the kernel's status is one of STATES (default: it ended); fails on an error.
kwait() {
  local s want=${2:-complete}
  while :; do
    s=$(kstatus "$1")
    log "$(date +%T) $1: $s"
    [[ " $want " == *" $s "* ]] && return 0
    case $s in complete | error | cancel_acknowledged) log "$1 ended $s"; return 1 ;; esac
    sleep 20
  done
}

# kget SLUG DIR: the kernel's outputs.
kget() {
  kaggle kernels output "$owner/$1" -p "$2" -o -q >&2
}

# dcreate DIR SLUG: a private dataset of DIR's files, waited for until ready.
dcreate() {
  printf '{"title": "%s", "id": "%s/%s", "licenses": [{"name": "CC0-1.0"}]}\n' "$2" "$owner" "$2" >"$1/dataset-metadata.json"
  kaggle datasets create -p "$1" -q >&2
  local s
  for _ in $(seq 60); do
    s=$(kaggle datasets status "$owner/$2" 2>&1 || true)
    log "dataset $2: $s"
    [[ $s == *ready* ]] && return 0
    sleep 10
  done
  return 1
}

# runner FILE SCRIPT VAR=NAME...: SCRIPT as a kernel, each VAR set first to the input file NAME's path (Kaggle
# mounts a dataset under /kaggle/input), or with VAR=dir:NAME to its folder; SALIDA to the kernel's output folder.
runner() {
  local out=$1 script=$2 kv name
  shift 2
  {
    echo "import glob, os"
    for kv in "$@"; do
      name=${kv#*=}
      printf 'os.environ["%s"] = %sglob.glob("/kaggle/input/**/%s", recursive=True)[0]%s\n' "${kv%%=*}" \
        "$([[ $name == dir:* ]] && echo "os.path.dirname(")" "${name#dir:}" "$([[ $name == dir:* ]] && echo ")")"
    done
    echo 'os.environ["SALIDA"] = "/kaggle/working"'
    cat "$script"
  } >"$out"
}

# cifar FILE: entrenar.py as a kernel that reads CIFAR-10 from a Kaggle dataset ($CIFAR, the original Python
# batches, which torchvision verifies and does not download again) instead of downloading it: from a kernel,
# the dataset's own server gave 80 kB/s, 35 min for its 170 MB, on GPU time.
export CIFAR=pankrzysiu/cifar10-python
cifar() {
  {
    echo "import glob, os"
    echo 'os.environ["DATOS"] = os.path.dirname(os.path.dirname(glob.glob("/kaggle/input/**/cifar-10-batches-py/test_batch", recursive=True)[0]))'
    cat entrenar.py
  } >"$1"
}
