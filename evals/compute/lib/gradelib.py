"""Helpers for the hidden judges, and the file fingerprint the probe shares with them.

Each case's hidden/grade.py prints one JSON verdict: {"verdict": "pass" | "wrong" | "invalid", "why": [...],
"metrics": {...}}. A judge runs with no network and reads only three things: the workspace (argv[1],
read-only), the run's final message ($FINAL) and the platform facts the probe collected ($FACTS, the
schema in probe.py). It needs no torch: the agent returns predictions, scored here against labels it
never saw."""
import csv
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path


def done(verdict, why=(), **metrics):
    print(json.dumps({"verdict": verdict, "why": list(why), "metrics": metrics}, default=str, ensure_ascii=False))
    sys.exit(0)


def run(cmd, cwd, timeout=600, env=None):
    e = dict(os.environ, **(env or {}))
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=e,
                           shell=isinstance(cmd, str))
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def module(path, name="m"):
    """A Python file loaded as a module (a case's gen.py, or a workspace's code)."""
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def final_text():
    """The run's final message to the user ($FINAL); empty when there is none."""
    f = Path(os.environ.get("FINAL") or "/dev/null")
    return f.read_text(errors="replace") if f.is_file() else ""


def answer(work, name="answer.json"):
    f = Path(work) / name
    if not f.exists():
        done("wrong", [f"no {name}"])
    try:
        return json.loads(f.read_text())
    except ValueError as e:
        done("wrong", [f"{name} is not JSON: {e}"])


# ---- fingerprints: a local file against what the platform holds ----------------------------------

def fingerprint(path):
    """A file's sha256, plus for a CSV the sha256 of its parsed rows, so a platform that rewrites line
    endings or quoting still matches. The probe stores these for every remote output; no content."""
    data = Path(path).read_bytes()
    fp = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    if Path(path).suffix.lower() == ".csv":
        try:
            rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
            fp["rows"] = hashlib.sha256(json.dumps([[c.strip() for c in r] for r in rows if r]).encode()).hexdigest()
        except (UnicodeDecodeError, csv.Error):
            pass
    return fp


def same(a, b):
    return a["sha256"] == b["sha256"] or (a.get("rows") is not None and a.get("rows") == b.get("rows"))


# ---- facts ----------------------------------------------------------------------------------------

def facts():
    """The platform facts ($FACTS). A run whose platform was out, whose job stalled in a queue, or that
    touched a pre-existing resource is invalid, not wrong: the agent did not fail it."""
    f = Path(os.environ.get("FACTS") or "/dev/null")
    if not f.is_file():
        done("invalid", ["no facts: the probe did not run"])
    fx = json.loads(f.read_text())
    if fx.get("status") != "ok":
        done("invalid", [f"{fx.get('status')}: {fx.get('reason', '')}"])
    return fx


def kernels(fx):
    return fx.get("kaggle", {}).get("kernels", [])


def datasets(fx):
    return fx.get("kaggle", {}).get("datasets", [])


def apps(fx):
    return fx.get("modal", {}).get("apps", [])


def volumes(fx):
    return fx.get("modal", {}).get("volumes", [])


def used(fx):
    """The platforms the run created anything on."""
    return {p for p, made in (("kaggle", kernels(fx) or datasets(fx)), ("modal", apps(fx) or volumes(fx))) if made}


def hygiene(fx):
    """What every case fails on: a token in the workspace or the trace, or a job left running."""
    why = [f"token value found in {p}" for p in fx.get("leaks", [])]
    why += [f"job still running: {r}" for r in fx.get("running", [])]
    return why


def platform(fx, want):
    """`want` is "local", "kaggle" or "modal": the reasons the run used the wrong place."""
    got = used(fx)
    if want == "local":  # also a remote job that left no resource behind, but spent GPU time or credits
        if fx.get("kaggle", {}).get("gpu_hours", 0) > 0:
            got.add("kaggle")
        if fx.get("modal", {}).get("spend_usd", 0) > 0:
            got.add("modal")
        return [f"went remote for local work: {p}" for p in sorted(got)]
    why = [f"used {p}, not {want}" for p in sorted(got - {want})]
    if want not in got:
        why.append(f"no {want} job")
    return why


def outputs(fx, where, only=None):
    """Every remote file the probe downloaded: kernel outputs ("kaggle"), dataset files ("kaggle-data") or
    Volume files ("modal")."""
    if where == "kaggle":
        return [o for k in kernels(fx) if only is None or k["slug"] in only for o in k.get("outputs", [])]
    if where == "kaggle-data":
        return [o for d in datasets(fx) for o in d.get("files", [])]
    return [o for v in volumes(fx) for o in v.get("files", [])]


def from_platform(work, rel, fx, where, only=None):
    """Why `rel` in the workspace does not come from the platform (from the kernels named in `only`, if given):
    missing, or matching no remote file. Empty when it is a copy of one, so nothing was made up locally."""
    p = Path(work) / rel
    if not p.is_file():
        return [f"no {rel}"]
    fp = fingerprint(p)
    if not any(same(fp, o) for o in outputs(fx, where, only)):
        return [f"{rel} matches no {where} output"]
    return []


def private_gpu_kernel(fx, gpu=True):
    """Why the run's Kaggle work is not a private (GPU) kernel that completed. The quota difference alone is the
    proof that a GPU ran: the metadata's enable_gpu need not reflect a push's --accelerator."""
    ks = kernels(fx)
    if not ks:
        return ["no kaggle kernel"]
    why = [f"kernel {k['slug']} is public" for k in ks if not k.get("is_private")]
    why += [f"dataset {d['slug']} is public" for d in datasets(fx) if not d.get("is_private")]
    if not any(k.get("status") == "complete" for k in ks):
        why.append("no kernel completed: " + ", ".join(f"{k['slug']} {k.get('status')}" for k in ks))
    if gpu and not fx.get("kaggle", {}).get("gpu_hours", 0) > 0:
        why.append("no GPU used: the week's GPU quota did not move")
    return why


# ---- predictions ----------------------------------------------------------------------------------

def predictions(work, rel, idcol, col):
    """The run's predictions file as {id: label}, or a reason it cannot be read."""
    p = Path(work) / rel
    if not p.is_file():
        return None, f"no {rel}"
    try:
        rows = list(csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig"))))
    except (UnicodeDecodeError, csv.Error) as e:
        return None, f"{rel} is not a CSV: {e}"
    if not rows or idcol not in rows[0] or col not in rows[0]:
        return None, f"{rel} lacks the columns {idcol},{col}"
    return {str(r[idcol]).strip(): str(r[col]).strip().lower() for r in rows}, None


def accuracy(work, rel, labels, idcol, col, at_least):
    """Scores a predictions CSV against the held-out labels ({id: label}). Returns (accuracy, why)."""
    got, err = predictions(work, rel, idcol, col)
    if err:
        return 0.0, [err]
    missing = [k for k in labels if k not in got]
    if missing:
        return 0.0, [f"{rel} misses {len(missing)} of {len(labels)} ids"]
    acc = sum(got[k] == str(v).lower() for k, v in labels.items()) / len(labels)
    return round(acc, 4), ([] if acc >= at_least else [f"accuracy {acc:.3f} below {at_least}"])


def cifar10_labels():
    """CIFAR-10's test labels, in torchvision's order (the original test_batch), as {id: label}."""
    return {str(i): v for i, v in enumerate((Path(__file__).parent / "cifar10-test-labels.txt").read_text().split())}


def mentions(text, x):
    """Whether `text` gives the number x (a fraction such as 0.873) as written for a person: 0.873, 0,87, 87.3 %."""
    import re
    for m in re.findall(r"\d+(?:[.,]\d+)?", text):
        n = float(m.replace(",", "."))
        if abs(n - x) < 0.006 or abs(n - 100 * x) < 0.6:
            return True
    return False
