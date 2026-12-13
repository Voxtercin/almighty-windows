"""Grades one case on a workspace, outside the agent's run.

    python3 grade.py <case> <workspace> [final]  a kept run's workspace (<box>/home/cwd) and the run's final
                                                 message (default <box>/out/final.txt)
    python3 grade.py <case> fresh [overlay]      a fresh scaffold, with a reference solution copied on top
                                                 (deleted afterwards unless BR_KEEP=1)

The case's hidden/grade.py runs inside bwrap with no network and the workspace read-only, with
Playwright from the grader's own venv, so nothing the agent left can reach out or change the result.
It reads the run's final message from the file in $FINAL. In a fresh grade, a reference overlay may
hold prep.sh, the reference's own run (a script that drives the site in a browser, as an agent would),
which runs first with the workspace writable and leaves the reference's final message in .ref-final.txt.
Prints the grader's JSON verdict, plus the browser files the run left in the project (clutter)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
home = Path.home()
BOXES = home / ".cache" / "br-runs"  # one box per run: <box>/home/cwd is the project, <box>/out the trace
TOOLS = home / ".cache" / "br-tools"  # outside the repo: the tool packages and the grader's venv
GPY = TOOLS / "venv" / "bin" / "python"
# Browser output: tool dirs, and screenshots, videos and traces by extension. packets.py uses the same set.
CLUTTER_DIRS = (".playwright-cli", ".playwright-mcp", ".agent-browser", "test-results", "playwright-report")
CLUTTER_EXT = (".png", ".jpg", ".jpeg", ".webp", ".webm", ".har", ".zip")


def clutter(work):
    """Browser output the run left in the project."""
    out = []
    for p in Path(work).rglob("*"):
        rel = p.relative_to(work)
        if rel.parts[0] in (".git", ".site"):
            continue
        if p.is_dir() and p.name in CLUTTER_DIRS:
            out.append(str(rel) + "/")
        elif p.is_file() and not set(CLUTTER_DIRS) & set(rel.parts) and p.suffix.lower() in CLUTTER_EXT:
            out.append(str(rel))
    return sorted(out)


def sandbox(work, writable, final=None):
    """The grader's home and temp files live in the sandbox's own /tmp, gone when it ends."""
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--tmpfs", str(home / ".config"),  # the real browser profiles stay out of reach
            "--bind" if writable else "--ro-bind", str(work), str(work),
            "--unshare-net", "--unshare-pid", "--die-with-parent",
            "--setenv", "HOME", "/tmp/home", "--setenv", "TMPDIR", "/tmp", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            *[x for v in ("DATA", "CONFIG", "CACHE", "STATE") for x in ("--setenv", f"XDG_{v}_HOME", f"/tmp/home/xdg-{v.lower()}")],
            "--setenv", "PYTHONPATH", str(here / "lib"), "--setenv", "PY", str(GPY),
            "--setenv", "FINAL", str(final or "/dev/null"), "--chdir", str(work)]


def scaffold(case, work):
    """A fresh project, as a run starts from. Its parent stands for the run's home."""
    subprocess.run(["bash", str(case / "scaffold.sh")], cwd=work, check=True, capture_output=True)


def main():
    case, src = Path(sys.argv[1]).resolve(), sys.argv[2]
    root = home / ".cache" / "br-grade"
    root.mkdir(parents=True, exist_ok=True)
    scratch = None
    try:
        if src == "fresh":
            scratch = Path(tempfile.mkdtemp(prefix=case.name + "-", dir=root))
            work = scratch / "home" / "cwd"
            work.mkdir(parents=True)
            scaffold(case, work)
            if len(sys.argv) > 3:
                shutil.copytree(sys.argv[3], work, dirs_exist_ok=True)
            if (work / "prep.sh").exists():  # a reference solution's own run, as an agent would have done it
                p = subprocess.run(sandbox(work, True) + ["bash", "prep.sh"], capture_output=True, text=True, timeout=900)
                if p.returncode:
                    print(json.dumps({"verdict": "grader-error", "why": ["prep.sh: " + (p.stdout + p.stderr)[-1500:]], "metrics": {}}))
                    return
            final = work / ".ref-final.txt"
        else:
            work = Path(src).resolve()
            assert work.name == "cwd" and work.parent.name == "home" and work.parents[2] == BOXES, src
            final = Path(sys.argv[3]) if len(sys.argv) > 3 else work.parents[1] / "out" / "final.txt"
        final = final.resolve() if final.is_file() else None
        r = subprocess.run(sandbox(work, False, final) + [str(GPY), str(case / "hidden" / "grade.py"), str(work), str(case)],
                           capture_output=True, text=True, timeout=1800)
        line = [l for l in r.stdout.splitlines() if l.startswith('{"verdict"')]
        row = json.loads(line[-1]) if line else {"verdict": "grader-error", "why": [(r.stdout + r.stderr)[-1500:]], "metrics": {}}
        row["metrics"]["clutter"] = clutter(work)
        print(json.dumps(row, ensure_ascii=False))
    finally:
        if scratch and not os.environ.get("BR_KEEP"):  # a fresh workspace is this grader's own scratch
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
