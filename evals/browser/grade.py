"""Grades one case on a workspace, outside the agent's run, and starts the websites runs and references use.

    python3 grade.py <case> <workspace> [final]  a kept run's workspace (<box>/home/cwd) and the run's final
                                                 message (default <box>/out/final.txt)
    python3 grade.py <case> fresh [overlay]      a fresh scaffold, with a reference solution copied on top
                                                 (deleted afterwards unless BR_KEEP=1)

A website case (KIND=web) is a site the user does not own: it runs outside every sandbox, as a remote
site would, from the case's own site/ (site()). Its log is <box>/site/log.jsonl and it listens on one
socket per port in <box>/sock; inside a sandbox, forward() makes each port answer on 127.0.0.1.

The case's hidden/grade.py runs inside bwrap with no network and the workspace read-only, with
Playwright from the grader's own venv, so nothing the agent left can reach out or change the result.
It reads the run's final message from the file in $FINAL. In a fresh grade, a reference overlay may
hold solve.py, the reference's own run (it drives the site in a browser, as an agent would), which runs
first with the workspace writable and leaves the reference's final message in .ref-final.txt.
Prints the grader's JSON verdict, plus the browser files the run left in the project (clutter)."""
import contextlib
import json
import os
import re
import select
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
home = Path.home()
BOXES = home / ".cache" / "br-runs"  # one box per run: <box>/home/cwd is the project, <box>/out the trace
SITES = home / ".cache" / "br-sites"  # per-run server data (gen.py's output for a website), outside every sandbox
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


# ---- websites ------------------------------------------------------------------------------------

def web(case):
    """Whether the case's site is a website the user does not own (KIND=web in case.env)."""
    return re.search(r"^KIND=web$", (Path(case) / "case.env").read_text(), re.M) is not None


@contextlib.contextmanager
def site(case, box, data):
    """Starts a website case's site outside any sandbox, from the case's site/ and this kit's server, with
    the run's server data in `data`. It logs to <box>/site/log.jsonl and listens on <box>/sock/<port>.sock.
    Yields its ports; stops it on the way out."""
    box = Path(box)
    for d in (box / "site", box / "sock", Path(data)):
        d.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, SITE_LOG=str(box / "site" / "log.jsonl"), SITE_DATA=str(data))
    env.pop("PORT", None)  # the case's own ports, never one inherited
    with open(box / "site" / "server.err", "w") as err:
        p = subprocess.Popen([sys.executable, "-B", str(here / "lib" / "server.py"), "--app", str(Path(case).resolve() / "site"),
                              "--unix", str(box / "sock")], cwd=data, env=env, stdout=subprocess.PIPE, stderr=err,
                             stdin=subprocess.DEVNULL, text=True)
    try:
        ready, _, _ = select.select([p.stdout], [], [], 60)
        line = p.stdout.readline() if ready else ""
        ports = [int(x) for x in re.findall(r":(\d+)/", line)]
        if not ports:
            raise RuntimeError(f"{Path(case).name}'s site did not start: " + (box / "site" / "server.err").read_text()[-800:])
        yield ports
    finally:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def forward(box, ports):
    """A shell line, for inside a sandbox with no network, that makes each of the site's ports answer on
    127.0.0.1 through its socket."""
    return " ".join(f"socat TCP-LISTEN:{p},bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:{shlex.quote(str(Path(box) / 'sock' / f'{p}.sock'))} &"
                    for p in ports)


# ---- grading --------------------------------------------------------------------------------------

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


def scaffold(case, work, data):
    """A fresh project, as a run starts from. Its parent stands for the run's home."""
    subprocess.run(["bash", str(case / "scaffold.sh")], cwd=work, check=True, capture_output=True,
                   env=dict(os.environ, SITE_DATA=str(data), BR_TOOLS=str(TOOLS)))


def reference(case, scratch, work, data):
    """Runs a reference's solve.py in the sandbox, against the case's site as a run would see it."""
    with site(case, scratch, data) if web(case) else contextlib.nullcontext([]) as ports:
        inner = forward(scratch, ports) + ' sleep 0.3; exec "$@"'
        return subprocess.run(sandbox(work, True) + ["bash", "-c", inner, "ref", str(GPY), "solve.py"],
                              capture_output=True, text=True, timeout=900)


def main():
    case, src = Path(sys.argv[1]).resolve(), sys.argv[2]
    root = home / ".cache" / "br-grade"
    root.mkdir(parents=True, exist_ok=True)
    scratch = None
    try:
        if src == "fresh":
            scratch = Path(tempfile.mkdtemp(prefix=case.name + "-", dir=root))
            work, data = scratch / "home" / "cwd", scratch / "data"
            work.mkdir(parents=True)
            try:
                scaffold(case, work, data)
            except subprocess.CalledProcessError as e:
                print(json.dumps({"verdict": "grader-error", "why": ["scaffold: " + (e.stdout + e.stderr).decode(errors="replace")[-1500:]], "metrics": {}}))
                return
            if len(sys.argv) > 3:
                shutil.copytree(sys.argv[3], work, dirs_exist_ok=True)
            if (work / "solve.py").exists():  # a reference solution's own run, as an agent would have done it
                p = reference(case, scratch, work, data)
                if p.returncode:
                    print(json.dumps({"verdict": "grader-error", "why": ["solve.py: " + (p.stdout + p.stderr)[-1500:]], "metrics": {}}))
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
