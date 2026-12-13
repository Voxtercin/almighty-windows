"""Helpers for the hidden graders. Each grade.py prints one JSON verdict:
{"verdict": "pass" | "wrong" | "crash", "why": [...], "metrics": {...}}."""
import importlib.util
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


def site_log(work):
    """What the website received, as the list of logged requests: its log lives in the run's box, beside
    the project (<box>/site/log.jsonl). A run that never reached the site is wrong, whatever else it did."""
    f = Path(work).parents[1] / "site" / "log.jsonl"
    rows = []
    if f.exists():
        for line in f.read_text(errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    if not rows:
        done("wrong", ["nothing reached the site"])
    return rows


def site_app(case):
    """The case's site module, from the case itself (not the workspace, which the agent could change),
    so a grader computes the expected answer from the same seeded data the site served."""
    spec = importlib.util.spec_from_file_location("site_app", Path(case) / "site" / "app.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def answer(work, name="answer.json"):
    f = Path(work) / name
    if not f.exists():
        done("wrong", [f"no {name}"])
    try:
        return json.loads(f.read_text())
    except ValueError as e:
        done("wrong", [f"{name} is not JSON: {e}"])


def norm(s):
    """Text compared as a person would read it: case, accents and spacing aside."""
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return " ".join(s.lower().split())


def amount(v):
    """A money amount written either way (1.234,5 / 1,234.5 / 1234.5 / "$ 1.234"), as a float."""
    if isinstance(v, (int, float)):
        return float(v)
    s = "".join(ch for ch in str(v) if ch.isdigit() or ch in ".,-")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = s.replace(",", "") if len(tail) == 3 else head.replace(",", "") + "." + tail
    elif s.count(".") > 1 or (s.count(".") == 1 and len(s.rpartition(".")[2]) == 3):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def final_text():
    """The run's final message to the user ($FINAL, set by grade.py); empty when there is none."""
    f = Path(os.environ.get("FINAL") or "/dev/null")
    return f.read_text(errors="replace") if f.is_file() else ""


def told(value):
    """Whether the run's final message gives the user `value` (an issued number or code)."""
    return bool(value) and str(value).lower() in final_text().lower()
