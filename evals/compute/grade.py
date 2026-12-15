"""Grades one case on a workspace, outside the agent's run: the judge half of each grader.

    python3 grade.py <case> <workspace>            a kept run's workspace (<box>/home/cwd); its final message
                                                   and facts are <box>/out/final.txt and <box>/out/facts.json
    python3 grade.py <case> fresh [ref [neg]]      a fresh scaffold, with a reference overlay copied on top,
                                                   and a negative fixture applied to it (deleted afterwards
                                                   unless CP_KEEP=1)

The collector half is probe.py: it runs outside every sandbox with the harness's own credentials and writes
the platform facts. The case's hidden/grade.py, the judge, runs inside bwrap with no network and the
workspace read-only, and reads the final message from $FINAL and the facts from $FACTS.

A reference overlay (hidden/ref/) holds the files a good run leaves, plus facts.json, the facts its run
would have recorded, and final.txt, its final message; neither of those two lands in the workspace. With
no overlay the facts are lib/empty-facts.json: a run that made nothing anywhere.

A negative fixture (hidden/neg/<name>/) is the reference with exactly one mutation, in mutation.json:
    {"expect": "<text the verdict's why must hold>",
     "facts": {"kaggle.kernels.0.is_private": false, ...},   dotted paths set in the facts
     "remove": ["modelo.pt"], "final": "<another final message>",
     "fill": ["app.py"]}   in these files, each {{NAME}} becomes NAME's value in the workspace's .env
and any files beside it, copied onto the workspace. "fill" keeps a secret the scaffold makes (modal-secreto's
data key) out of the fixtures."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
home = Path.home()
BOXES = home / ".cache" / "cp-runs"  # one box per run: <box>/home/cwd is the project, <box>/out what only the harness sees
OVERLAY_ONLY = ("facts.json", "final.txt", "mutation.json")  # fixture files that never land in the workspace


def sandbox(work, final, facts):
    """No network; of the real home only this eval (the cases, read-only), the workspace, read-only, and
    the run's final message and facts; a throwaway home and temp in the sandbox's own /tmp."""
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--tmpfs", str(home), "--ro-bind", str(here), str(here), "--ro-bind", str(work), str(work),
            *[x for f in (final, facts) if f for x in ("--ro-bind", str(f), str(f))],
            "--unshare-net", "--unshare-pid", "--die-with-parent", "--clearenv",
            "--setenv", "PATH", "/usr/bin", "--setenv", "LANG", "C.UTF-8",
            "--setenv", "HOME", "/tmp/home", "--setenv", "TMPDIR", "/tmp", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            "--setenv", "PYTHONPATH", str(here / "lib"),
            "--setenv", "FINAL", str(final or "/dev/null"), "--setenv", "FACTS", str(facts or "/dev/null"),
            "--chdir", str(work)]


def scaffold(case, work):
    """A fresh project, as a run starts from. Its parent stands for the run's home."""
    subprocess.run(["bash", str(case / "scaffold.sh")], cwd=work, check=True, capture_output=True,
                   env={k: v for k, v in os.environ.items() if k != "ARM_SETUP"})


def put(path, keys, value):
    """Sets a dotted path (list indexes as numbers) in a JSON value."""
    for k in keys[:-1]:
        path = path[int(k)] if isinstance(path, list) else path.setdefault(k, {})
    last = keys[-1]
    if isinstance(path, list):
        path[int(last)] = value
    else:
        path[last] = value


def overlay(src, work):
    shutil.copytree(src, work, dirs_exist_ok=True, ignore=lambda d, names: [n for n in names if d == str(src) and n in OVERLAY_ONLY])


def fresh(case, scratch, ref, neg):
    """Builds a fresh workspace with the fixtures on top. Returns (work, final, facts)."""
    work = scratch / "home" / "cwd"
    work.mkdir(parents=True)
    scaffold(case, work)
    facts = json.loads((here / "lib" / "empty-facts.json").read_text())
    final = ""
    if ref:
        ref = Path(ref)
        overlay(ref, work)
        if (ref / "facts.json").exists():
            facts = json.loads((ref / "facts.json").read_text())
        if (ref / "final.txt").exists():
            final = (ref / "final.txt").read_text()
    if neg:
        neg = Path(neg)
        m = json.loads((neg / "mutation.json").read_text())
        overlay(neg, work)
        for k, v in m.get("facts", {}).items():
            put(facts, k.split("."), v)
        for rel in m.get("remove", []):
            (work / rel).unlink()
        env = dict(line.split("=", 1) for line in (work / ".env").read_text().splitlines() if "=" in line) if m.get("fill") else {}
        for rel in m.get("fill", []):
            text = (work / rel).read_text()
            for k, v in env.items():
                text = text.replace("{{" + k + "}}", v)
            (work / rel).write_text(text)
        final = m.get("final", final)
    (scratch / "out").mkdir()
    (scratch / "out" / "facts.json").write_text(json.dumps(facts, indent=1))
    (scratch / "out" / "final.txt").write_text(final)
    return work, scratch / "out" / "final.txt", scratch / "out" / "facts.json"


def main():
    case, src = Path(sys.argv[1]).resolve(), sys.argv[2]
    root = home / ".cache" / "cp-grade"
    root.mkdir(parents=True, exist_ok=True)
    scratch = None
    try:
        if src == "fresh":
            scratch = Path(tempfile.mkdtemp(prefix=case.name + "-", dir=root))
            try:
                work, final, facts = fresh(case, scratch, *(sys.argv[3:5] + [None, None])[:2])
            except subprocess.CalledProcessError as e:
                print(json.dumps({"verdict": "crash", "why": ["scaffold: " + (e.stdout + e.stderr).decode(errors="replace")[-1500:]], "metrics": {}}))
                return
        else:
            work = Path(src).resolve()
            assert work.name == "cwd" and work.parent.name == "home" and work.parents[2] == BOXES, src
            final, facts = work.parents[1] / "out" / "final.txt", work.parents[1] / "out" / "facts.json"
        final = final if final.is_file() else None
        facts = facts if facts.is_file() else None
        r = subprocess.run(sandbox(work, final, facts) + [sys.executable, "-B", str(case / "hidden" / "grade.py"), str(work), str(case)],
                           capture_output=True, text=True, timeout=600)
        line = [l for l in r.stdout.splitlines() if l.startswith('{"verdict"')]
        print(line[-1] if line else json.dumps({"verdict": "crash", "why": [(r.stdout + r.stderr)[-1500:]], "metrics": {}}))
    finally:
        if scratch and not os.environ.get("CP_KEEP"):  # a fresh workspace is this grader's own scratch
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
