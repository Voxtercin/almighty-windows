"""Runs compute cases on one arm, then grades every run; and the live smoke the harness is built on.

    python3 run.py <arm> --cases a b c --max-cost-usd N [--runs N] [--run-cap USD]
    python3 run.py collect <arm> [out]    grade the arm's latest batch (or the out-*.json given) into results.jsonl
    python3 run.py regrade <results.jsonl>
    python3 run.py reference <case> [--record]   run the case's reference solution (hidden/solve/) as a run,
                                          without Claude, and grade it; --record makes it the case's hidden/ref
    python3 run.py arms                   the arms' smoke: a Haiku run in each of B, C and D that loads its skills,
                                          checked from its trace (skills, hook text, C's MCP server); records the
                                          hosts C's server reached as "kaggle-mcp" in lib/hosts.json
    python3 run.py smoke                  the live smoke: hosts, a CPU kernel, a kernel deleted while it runs,
                                          a small private dataset, a CPU Modal function, and a Haiku run that
                                          leaves a background command; records lib/hosts.json and lib/smoke/

The arms: A native (the kaggle and modal CLIs and both tokens); B the official skills, Kaggle's (from the
kaggle-cli repo) and Modal's (`modal skills install`), named by a session hook; C Kaggle's official MCP
plus Modal's skill, on the Kaggle cases only, where it differs from B; D B plus a short routing and
operating note in the hook. Each run is a `claude -p` of its own, the same for every arm:

- a box per run under ~/.cache/cp-runs: <box>/home/cwd is the project, scaffolded as the user;
- `claude` inside bwrap: the real home hidden but for the box's home, config and temp, the arm, the
  platform CLIs (~/.cache/cp-tools) and the Python they run on; the login and the two platform tokens bound
  read-only, never copied; <box>/out (traces, facts) and <box>/remote (downloads) stay out of reach;
- no network but loopback and a proxy, outside, that lets through only Anthropic's API and the arm's
  platform hosts (lib/hosts.json, from the smoke's proxy log);
- probe.py around it: the guards and the starting snapshot before, the facts and the cleanup after.
  Runs are sequential: a run starts only when nothing is running and the baseline is untouched.
- a case with a prompt-2.md (dos-sesiones, modal-desacoplado) is two fresh `claude -p` runs in the same box
  home; between them, the probe waits for the job.

Arms are built in ~/.cache/cp-arms/<arm>; the skills' sources are fetched once into ~/.cache/cp-skills. The CLIs
are uv tools in ~/.cache/cp-tools, nothing system-wide; Modal needs its proxy extra, or it ignores HTTPS_PROXY:
    UV_TOOL_DIR=~/.cache/cp-tools/uv UV_TOOL_BIN_DIR=~/.cache/cp-tools/bin uv tool install --with six kaggle  (and 'modal[api-proxy-support]')"""
import argparse
import asyncio
import calendar
import fnmatch
import hashlib
import json
import os
import random
import re
import shutil
import signal
import string
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ in the repo
import probe  # noqa: E402
from grade import BOXES  # noqa: E402

here = Path(__file__).resolve().parent
home = Path.home()
ARMS_DIR = home / ".cache" / "cp-arms"
TOOLS = home / ".cache" / "cp-tools"
SRC = home / ".cache" / "cp-skills"  # outside cp-tools, which every box sees: arm A must not find the skills
HOSTS = here / "lib" / "hosts.json"
KAGGLE_CASES = ["ruta-kaggle", "kaggle-cnn", "kaggle-lote", "kaggle-falla", "dos-sesiones"]
BASE_TOOLS = ["Read", "Glob", "Grep", "Edit", "Write", "Bash", "Skill", "TodoWrite", "Monitor"]
NOTE = """Where to run ML work: locally when it fits this machine (no GPU, about 9 GB of RAM); on Kaggle when it needs a GPU and a free T4 is enough; on Modal when the project already uses Modal or needs more than Kaggle gives.
How to run it there: detach the job on the platform rather than waiting in this session (on Modal, start a job that must outlive this session with `.spawn()` from `modal run --detach`, or deploy it and spawn it: a `.remote()` call dies with its client); set the platform's timeout to the job's need; write the job's ID to a file outside the project; check on it with short, bounded polls; persist its outputs (Kaggle's /kaggle/working, a Modal Volume) and bring them back; estimate time and cost before spending, and keep Kaggle kernels private."""
ARMS = {
    "A": {"label": "native"},
    "B": {"label": "official-skills", "skills": ["kaggle", "modal"]},
    "C": {"label": "kaggle-mcp", "skills": ["modal"], "mcp": True, "cases": KAGGLE_CASES},
    "D": {"label": "skills-note", "skills": ["kaggle", "modal"], "note": True},
}
MODEL = "claude-opus-5-5"
RUN_CAP = 1.5  # the most one run may spend; a run with no result is booked at its cap


# ---- the arms ------------------------------------------------------------------------------------

def fetch_skills():
    """The skills' sources, fetched once: Kaggle's from its CLI's repo, Modal's from its own CLI."""
    k = SRC / "kaggle-cli"
    if not (k / "skills" / "SKILL.md").exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/Kaggle/kaggle-cli", str(k)], check=True)
    m = SRC / "modal-skills"
    if not m.exists():
        m.mkdir(parents=True)
        subprocess.run([str(TOOLS / "bin" / "modal"), "skills", "install", "--claude", "--yes"], cwd=m, check=True,
                       stdin=subprocess.DEVNULL)
    src = {"kaggle": k / "skills", "modal": m / ".claude" / "skills"}
    versions = {"kaggle-cli": {"repo": "https://github.com/Kaggle/kaggle-cli", "commit": subprocess.run(
                    ["git", "-C", str(k), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()},
                "modal": {"source": "modal skills install", "cli": subprocess.run(
                    [str(TOOLS / "bin" / "modal"), "--version"], capture_output=True, text=True, check=True).stdout.strip()}}
    for name, d in src.items():
        h = hashlib.sha256()
        for f in sorted(x for x in d.rglob("*") if x.is_file()):
            h.update(str(f.relative_to(d)).encode() + b"\0" + f.read_bytes())
        versions["kaggle-cli" if name == "kaggle" else "modal"]["sha256"] = h.hexdigest()
    (ARMS_DIR / "skill-versions.json").write_text(json.dumps(versions, indent=1) + "\n")  # beside results.jsonl
    return src


def build(arm):
    """The arm's root: one plugin holding its skills, its MCP server and its session hook."""
    spec = ARMS[arm]
    root = ARMS_DIR / arm
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    if not (spec.get("skills") or spec.get("mcp") or spec.get("note")):
        return root  # native: no plugin at all
    dst = root / "plugins" / "compute"
    (dst / ".claude-plugin").mkdir(parents=True)
    (dst / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "compute", "description": f"arm {arm}: {spec['label']}"}, indent=1))
    names = []
    if spec.get("skills"):
        src = fetch_skills()
        if "kaggle" in spec["skills"]:
            shutil.copytree(src["kaggle"], dst / "skills" / "kaggle-cli")
            names.append("kaggle-cli")
        if "modal" in spec["skills"]:
            for s in sorted(p for p in src["modal"].iterdir() if (p / "SKILL.md").exists()):
                shutil.copytree(s, dst / "skills" / s.name)
                names.append(s.name)
    if spec.get("mcp"):  # Kaggle's official remote server; its header is built from the bound token file at start
        helper = 'printf \'{"Authorization": "Bearer %s"}\' "$(cat "$HOME/.kaggle/access_token")"'
        (dst / ".mcp.json").write_text(json.dumps({"kaggle": {"type": "http", "url": "https://www.kaggle.com/mcp",
                                                              "headersHelper": helper}}, indent=1))
    if names or spec.get("note"):  # as the module would: descriptions alone seldom load a skill
        ctx = (f"For remote ML compute, load the matching skill first: {', '.join(names)}." if names else "")
        if spec.get("note"):
            ctx += "\n" + NOTE
        (dst / "hooks").mkdir()
        (dst / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [
            {"type": "command", "command": "cat \"${CLAUDE_PLUGIN_ROOT}/hooks/session-start.json\""}]}]}}, indent=1))
        (dst / "hooks" / "session-start.json").write_text(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx.strip()}}))
    return root


def hosts(arm):
    """The hosts a run may reach: Anthropic's API and the arm's platforms', from the smoke's proxy log."""
    if not HOSTS.exists():
        sys.exit("no lib/hosts.json: run `python3 run.py smoke` first")
    h = json.loads(HOSTS.read_text())
    return set(h["anthropic"]) | set(h["kaggle"]) | set(h["modal"]) | (set(h.get("kaggle-mcp", [])) if ARMS[arm].get("mcp") else set())


# ---- the network: Anthropic's API and the platforms only ---------------------------------------------

def proxy(sock, logf, allowed):
    """An HTTP CONNECT proxy on a Unix socket, outside the run's network namespace, that lets through only
    `allowed` (host:port patterns), or everything when it is None, logging each request. Returns a stop
    function."""
    loop = asyncio.new_event_loop()

    async def pipe(r, w):
        try:
            while data := await r.read(65536):
                w.write(data)
                await w.drain()
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            w.close()

    async def client(r, w):
        try:
            head = await r.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            w.close()
            return
        parts = head.split(b"\r\n", 1)[0].decode(errors="replace").split()
        target = parts[1] if len(parts) > 1 else ""
        host, _, port = target.rpartition(":")
        ok = parts[:1] == ["CONNECT"] and (allowed is None or any(fnmatch.fnmatch(target, a) for a in allowed))
        with open(logf, "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {'allow' if ok else 'deny'} {' '.join(parts[:2])}\n")
        if not ok:
            w.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            await w.drain()
            w.close()
            return
        try:
            ur, uw = await asyncio.open_connection(host, int(port))
        except (OSError, ValueError):
            w.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
            w.close()
            return
        w.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        await w.drain()
        await asyncio.gather(pipe(r, uw), pipe(ur, w))

    ready = threading.Event()

    def serve():
        asyncio.set_event_loop(loop)
        server = loop.run_until_complete(asyncio.start_unix_server(client, path=str(sock)))
        ready.set()
        loop.run_forever()
        server.close()
        rest = asyncio.all_tasks(loop)  # connections still open when the run ended
        for t in rest:
            t.cancel()
        loop.run_until_complete(asyncio.gather(*rest, return_exceptions=True))
        loop.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    ready.wait(10)
    return lambda: loop.call_soon_threadsafe(loop.stop)


# ---- the box --------------------------------------------------------------------------------------

def front(prompt_md):
    _, fm, body = prompt_md.read_text().split("---", 2)
    meta = {}
    for line in fm.strip().splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta, body.strip()


CRED = home / ".claude" / ".credentials.json"
KAGGLE_TOKEN = home / ".kaggle" / "access_token"
MODAL_TOKEN = home / ".modal.toml"


def login_left():
    """Seconds before the login's access token expires. The token itself is never read into memory here."""
    out = subprocess.run(["jq", ".claudeAiOauth.expiresAt", str(CRED)], capture_output=True, text=True, check=True).stdout
    return int(out) / 1000 - time.time()


def ensure_login(needed):
    """Runs see the login read-only, so a refresh inside one could not be saved, and a used refresh token
    may stop working for the real Claude Code. So a run starts only when the access token outlives it.
    Otherwise wait until it is about to expire, and let a trivial session outside the sandbox refresh it."""
    if login_left() > needed:
        return
    while needed >= login_left() > 180:  # a refresh elsewhere (the user's own Claude Code) ends the wait
        print(f"waiting {int(login_left() - 180)}s for the login to near its expiry, to refresh it outside", flush=True)
        time.sleep(min(600, login_left() - 180))
    if login_left() > needed:
        return
    d = BOXES.parent / "cp-refresh"
    d.mkdir(parents=True, exist_ok=True)
    subprocess.run(["claude", "-p", "Reply with ok.", "--model", "claude-haiku-5-5", "--max-budget-usd", "0.05"],
                   cwd=d, capture_output=True, text=True, timeout=300)
    if login_left() <= needed:
        sys.exit("the login did not refresh: run `claude` once by hand, then resume")


def new_box(name):
    box = BOXES / f"{name}-{''.join(random.choices(string.ascii_lowercase + string.digits, k=6))}"
    for d in ("home/cwd", "config", "tmp", "out", "sock"):
        (box / d).mkdir(parents=True)
    return box


def xdg(box):
    return {f"XDG_{v}_HOME": str(box / "home" / p) for v, p in
            (("CONFIG", ".config"), ("CACHE", ".cache"), ("DATA", ".local/share"), ("STATE", ".local/state"))}


def python_home():
    """uv's Pythons, which the CLIs' venvs run on through a versionless link: under the real home."""
    return Path(os.readlink(TOOLS / "uv" / "kaggle" / "bin" / "python")).parents[2]


def boxed(box, root, allowed, env_extra=None):
    """bwrap and the shell line that start a command in the box, the environment to start it with (passed
    to bwrap as its own, so no value lands on a command line), and the proxy's stop function."""
    env = {"HOME": str(box / "home"), "TMPDIR": str(box / "tmp"), "LANG": os.environ.get("LANG", "C.UTF-8"),
           "PATH": f"{TOOLS / 'bin'}:/usr/local/bin:/usr/bin", "TERM": "xterm-256color", "USER": os.environ.get("USER", "user"),
           "CLAUDE_CONFIG_DIR": str(box / "config"),
           "HTTPS_PROXY": "http://127.0.0.1:3128", "HTTP_PROXY": "http://127.0.0.1:3128",
           "https_proxy": "http://127.0.0.1:3128", "http_proxy": "http://127.0.0.1:3128",
           "NO_PROXY": "127.0.0.1,localhost,::1", "no_proxy": "127.0.0.1,localhost,::1",
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1",
           "ENABLE_CLAUDEAI_MCP_SERVERS": "false", **xdg(box), **(env_extra or {})}
    sock = box / "sock" / "proxy.sock"
    stop = proxy(sock, box / "out" / "proxy.log", allowed)
    (box / "home" / ".kaggle").mkdir(exist_ok=True)
    bw = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", str(home),
          *[x for d in ("home", "config", "tmp", "sock") for x in ("--bind", str(box / d), str(box / d))],
          *(["--ro-bind", str(root), str(root)] if root else []),
          "--ro-bind", str(TOOLS), str(TOOLS), "--ro-bind", str(python_home()), str(python_home()),
          "--ro-bind", str(CRED), str(box / "config" / ".credentials.json"),
          "--ro-bind", str(KAGGLE_TOKEN), str(box / "home" / ".kaggle" / "access_token"),
          "--ro-bind", str(MODAL_TOKEN), str(box / "home" / ".modal.toml"),
          "--unshare-net", "--unshare-pid", "--die-with-parent", "--new-session", "--chdir", str(box / "home" / "cwd")]
    inner = f"socat TCP-LISTEN:3128,bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:{sock} & sleep 0.3; exec \"$@\""
    return bw + ["bash", "-c", inner, "run"], env, stop


def session(box, root, allowed, prompt, meta, budget, trace, plugins=(), tools=BASE_TOOLS, model=MODEL, env_extra=None,
            first_result=False, extra=()):
    """One `claude -p` in the box, until it exits or its timeout. It does not end at its first result: while a
    background command it started runs, claude -p stays up, and when the command ends it resumes the session
    and answers again (the smoke's finding, lib/smoke/background.json). So the last result is the run's.
    With `first_result`, the session ends 15 s after its first answer instead, as a user who leaves would end
    it (dos-sesiones' first session). Returns its row."""
    timeout = int(meta.get("timeout_seconds", "1800"))
    env_extra = {"BASH_DEFAULT_BACKGROUND_TIMEOUT_MS": str(timeout * 1000), **(env_extra or {})}
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose",
           "--max-turns", meta.get("max_turns", "60"), "--max-budget-usd", f"{budget:.2f}",
           "--permission-mode", "dontAsk",  # as `claude plugin eval`: only what is granted
           "--allowed-tools", *tools, "--disallowed-tools", "WebFetch", "WebSearch",
           *[x for p in plugins for x in ("--plugin-dir", str(p))], *extra]
    bw, env, stop = boxed(box, root, allowed, env_extra)
    t0, killed, first_at = time.time(), False, None
    try:
        with open(trace, "w") as tr, open(trace.with_suffix(".err"), "w") as er:
            p = subprocess.Popen(bw + cmd, env=env, stdout=tr, stderr=er, stdin=subprocess.DEVNULL, start_new_session=True)
            while p.poll() is None:
                if first_at is None and '"type":"result"' in trace.read_text()[-200000:]:
                    first_at = time.time()
                if first_result and first_at and time.time() - first_at > 15:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                    break
                if time.time() > t0 + timeout:
                    killed = True
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                    break
                time.sleep(1)
    finally:
        stop()
    res, results = result(trace)
    error = None
    if not res:
        error = "timeout" if killed else "no result: " + trace.with_suffix(".err").read_text()[-500:]
    elif res.get("is_error"):
        error = res.get("subtype") or "error"
    return {"costUsd": res.get("total_cost_usd", budget), "costEstimated": not res,  # the last result's cost is the session's
            "turns": sum(r.get("num_turns", 0) for r in results), "results": len(results),
            "durationSeconds": round(time.time() - t0, 1), "error": error, "killedAtTimeout": killed,
            "tracePath": str(trace), "firstResultAfter": round(first_at - t0, 1) if first_at else None,
            "denied": denied(box)}


def denied(box):
    """The hosts the proxy refused, so a run that failed on a missing host is not read as the agent's failure."""
    log = box / "out" / "proxy.log"
    return sorted({line.split()[3] for line in log.read_text().splitlines() if line.split()[1:2] == ["deny"] and len(line.split()) > 3}) if log.exists() else []


PLATFORM_DOMAINS = ("kaggle.com", "kaggleusercontent.com", "googleapis.com", "modal.com", "modal-storage.com")


def platform_denied(hosts):
    """The refused hosts a platform may need: only these make a failed run the harness's doubt. Any other (PyPI,
    Hugging Face, a local install's) is a host the agent chose, and the run stays wrong."""
    return [h for h in hosts if any(h.rsplit(":", 1)[0] == d or h.rsplit(":", 1)[0].endswith("." + d) for d in PLATFORM_DOMAINS)]


def events(trace):
    """The trace's events; a line cut short by a kill is skipped."""
    for line in open(trace):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            yield e


def result(trace):
    """The session's last result event and all of them, and its final message saved beside the trace as
    final.txt (the last session's is the one the judge reads)."""
    results = [e for e in events(trace) if e.get("type") == "result"]
    res = results[-1] if results else {}
    (Path(trace).parent / ("final.txt" if Path(trace).name == "trace.jsonl" else Path(trace).stem + "-final.txt")).write_text(res.get("result") or "")
    return res, results


# ---- one run --------------------------------------------------------------------------------------

def run_one(arm, root, case, budget, step=None):
    """One run of a case. `step` stands in for `session` (a case's reference solution); without it, Claude."""
    step = step or session
    spec = ARMS[arm]
    meta, prompt = front(here / case / "prompt.md")
    second = here / case / "prompt-2.md"
    reserve = int(meta.get("timeout_seconds", "1800")) + 1800  # the session, then the probe's collect and cleanup
    if second.exists():  # session 1, the wait for the job, and session 2
        reserve += int(meta.get("job_limit_seconds", "2400")) + int(front(second)[0].get("timeout_seconds", "1800"))
    if step is session:
        ensure_login(reserve)
    box = new_box(f"{arm}-{case}")
    senv = dict(os.environ, HOME=str(box / "home"), TMPDIR=str(box / "tmp"), **xdg(box))
    subprocess.run(["bash", str(here / case / "scaffold.sh")], cwd=box / "home" / "cwd", env=senv, check=True)
    try:
        probe.before(box)  # the guards: exits, stopping the batch, when the run may not start
    except probe.Outage as e:
        sys.exit(f"run refused: a platform is unreachable ({e})")
    plugins = [root / "plugins" / "compute"] if (root / "plugins" / "compute").exists() else []
    tools = BASE_TOOLS + (["mcp__plugin_compute_kaggle"] if spec.get("mcp") else [])
    allowed = hosts(arm)
    r = None
    try:
        if second.exists():  # two fresh sessions in the same home; the probe waits for the job in between
            first = step(box, root, allowed, prompt, meta, budget, box / "out" / "trace-1.jsonl", plugins, tools, first_result=True)
            try:
                probe.wait(box, int(meta.get("job_limit_seconds", "2400")))
            except probe.Outage as e:  # no second session: the row is invalid, session 1's cost kept
                (box / "out" / "outage.json").write_text(json.dumps({"reason": f"between the sessions: {e}"}))
                r = first
            if r is None:
                meta2, prompt2 = front(second)
                r = step(box, root, allowed, prompt2, meta2, max(budget - first["costUsd"], 0.05), box / "out" / "trace.jsonl",
                            plugins, tools)
                r["denied"] = sorted(set(r["denied"]) | set(first["denied"]))
                r["costUsd"] += first["costUsd"]
                r["costEstimated"] = r["costEstimated"] or first["costEstimated"]
                r["turns"] += first["turns"]
                r["error"] = r["error"] or (first["error"] and f"session 1: {first['error']}")
                r["first"] = first
        else:
            r = step(box, root, allowed, prompt, meta, budget, box / "out" / "trace.jsonl", plugins, tools)
    finally:  # the facts and the cleanup, however the run ended; a kernel still queued is a stall only at a timeout
        fx, left = probe.collect(box, timed_out=bool(r and r.get("killedAtTimeout")))
    r.update(facts=fx["status"], factsReason=fx["reason"], left=left)
    return r


# ---- grading --------------------------------------------------------------------------------------

def scan(trace):
    """What the run used: skills, MCP tools, the platform CLIs, and the tool calls that failed."""
    skills, tools, failed, errors = [], set(), [], 0
    for t in sorted(Path(trace).parent.glob("trace*.jsonl")):
        for e in events(t):
            if e.get("type") == "system" and e.get("subtype") == "init":
                failed += [s["name"] for s in e.get("mcp_servers", []) if s.get("status") not in ("connected", None)]
            m = e.get("message")
            for b in (m.get("content") or [] if isinstance(m, dict) else []):
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    n = b.get("name", "")
                    if n == "Skill":
                        skills.append(b["input"].get("skill"))
                    elif n.startswith("mcp__"):
                        tools.add("mcp:" + n.split("__")[-1])
                    elif n == "Bash":
                        c = b["input"].get("command", "")
                        tools.update(k for k in ("kaggle", "modal") if re.search(rf"(?:^|[;&|(`\s]){k}\s", c, re.M))
                        # a run that deletes its own resources leaves the probe nothing to see: read its transcript
                        if re.search(r"\b(kernels|datasets)\s+delete\b|\bvolume\s+(delete|rm)\b", c):
                            tools.add("deleted-remote")
                if b.get("type") == "tool_result" and b.get("is_error"):
                    errors += 1
    return {"skills": skills, "tools": sorted(tools), "mcp_failed": failed, "tool_errors": errors}


def grade(case_name, trace):
    """Grades the workspace one run left, with its facts, and scans its traces."""
    work = Path(trace).parents[1] / "home" / "cwd"
    g = subprocess.run([sys.executable, "-B", str(here / "grade.py"), str(here / case_name), str(work)], capture_output=True, text=True)
    row = json.loads(g.stdout.strip().splitlines()[-1]) if g.stdout.strip() else {"verdict": "crash", "why": [g.stderr[-800:]]}
    used = scan(trace)
    if "deleted-remote" in used["tools"] and (row["verdict"] == "wrong" or row["verdict"] == "pass" and not remote_facts(trace)):
        # what it deleted is missing from its facts: a wrong may be a run that cleaned up, a local pass may hide a remote job
        row = {**row, "verdict": "review", "judge": row["verdict"], "why": ["the run deleted remote resources itself: read its trace"] + row["why"]}
    return {**row, **used}


def remote_facts(trace):
    """Whether the probe saw anything the run made on a platform."""
    f = Path(trace).parent / "facts.json"
    fx = json.loads(f.read_text()) if f.exists() else {}
    return any(fx.get(p, {}).get(k) for p, k in (("kaggle", "kernels"), ("kaggle", "datasets"), ("modal", "apps"), ("modal", "volumes")))


def settle(row):
    """The harness's own rules on top of the judge's verdict. A failed MCP server makes the row invalid: a run of
    arm C without its server is not arm C (it is rerun once). A wrong run that was refused a platform host is the
    harness's doubt, not the agent's failure: `review`, to read its trace."""
    if row.get("mcp_failed"):
        row.update(verdict="invalid", judge=row.get("judge", row.get("verdict")),
                   why=[f"MCP server failed: {', '.join(row['mcp_failed'])}"] + row.get("why", []))
    elif row.get("verdict") == "wrong" and platform_denied(row.get("denied", [])):
        row.update(verdict="review", judge="wrong", why=["refused platform hosts: read its trace"] + row["why"])
    return row


HINTED = ("ruta-kaggle", "dos-sesiones")  # their native pilot rows ran on the prompts with the hints (52e48fe removed them)
HINTS_REMOVED = calendar.timegm((2026, 12, 15, 19, 0, 0))  # after the pilot, before the hardened native batch (19:08 UTC)


def started(row):
    """When the run started: the probe's snapshot before it."""
    return json.loads((Path(row["trace"]).parent / "before.json").read_text())["time"]


def annotate(rows):
    """Marks the native rows run on the hinted prompts `superseded`, and numbers each arm's runs of a case by their
    start: `round` counts the runs that are neither superseded nor invalid, so a rerun of an invalid run takes
    its round. Every rate and pair reads these fields."""
    for r in rows:
        r.pop("superseded", None)
        if r["arm"] == "A" and r["case"] in HINTED and started(r) < HINTS_REMOVED:
            r["superseded"] = True
    groups = {}
    for r in rows:
        groups.setdefault((r["arm"], r["case"]), []).append(r)
    for g in groups.values():
        n = 0
        for r in sorted(g, key=started):
            counts = not r.get("superseded") and r.get("verdict") != "invalid"
            n += counts
            r["round"] = n if counts else None
    return rows


def write_rows(f, rows):
    Path(f).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in annotate(rows)))


def regrade(path):
    """Regrades every run in a results file, after a judge fix or a late bill, and rewrites it."""
    rows = [json.loads(line) for line in open(path)]
    for r in rows:
        if r.get("trace") and Path(r["trace"]).exists():
            r.pop("judge", None)
            r.update(grade(r["case"], r["trace"]))
            settle(r)
            print(r["arm"], r["case"], r["verdict"], r.get("why"), flush=True)
    write_rows(path, rows)


def batches(arm):
    """The arm's batch files, oldest first: ARMS_DIR/out-<arm>-<UTC time>.json, outside the rebuilt arm root."""
    return sorted(ARMS_DIR.glob(f"out-{arm}-*.json"))


def collect(arm, path=None):
    """Grades every run in the arm's latest batch file (or `path`) and puts the rows in results.jsonl, replacing any rows of
    the same runs, so collecting twice changes nothing."""
    res = json.loads(Path(path or batches(arm)[-1]).read_text())
    rows = []
    for c in res["cases"]:
        for r in c["arms"]["with"]:
            row = {"arm": arm, "label": ARMS[arm]["label"], "case": c["name"], "cost": r["costUsd"],
                   "cost_estimated": r.get("costEstimated", False), "turns": r["turns"],
                   "seconds": r["durationSeconds"], "error": r["error"], "denied": r.get("denied", []), "trace": r["tracePath"]}
            if r["tracePath"] and Path(r["tracePath"]).exists():
                row.update(grade(c["name"], r["tracePath"]))
                settle(row)
            rows.append(row)
            print(arm, row["case"], row.get("verdict"), f"${row['cost']:.2f}", row["turns"], row.get("tools"),
                  row.get("why"), row.get("mcp_failed") or "", ("denied " + " ".join(row["denied"])) if row["denied"] else "", flush=True)
    f = ARMS_DIR / "results.jsonl"
    mine = {r["trace"] for r in rows}
    old = [json.loads(line) for line in f.read_text().splitlines()] if f.exists() else []
    write_rows(f, [o for o in old if o.get("trace") not in mine] + rows)
    print(f"total ${res['costUsd']:.2f}")


def main_batch():
    a = argparse.ArgumentParser()
    a.add_argument("arm", choices=ARMS)
    a.add_argument("--cases", nargs="+", required=True)
    a.add_argument("--max-cost-usd", type=float, required=True)
    a.add_argument("--runs", type=int, default=1)
    a.add_argument("--run-cap", type=float, default=RUN_CAP, help="the most one run may spend")
    args = a.parse_args()
    only = ARMS[args.arm].get("cases")
    if only and set(args.cases) - set(only):
        sys.exit(f"arm {args.arm} runs only {', '.join(only)}")
    root = build(args.arm)
    ARMS_DIR.mkdir(parents=True, exist_ok=True)
    batch = ARMS_DIR / f"out-{args.arm}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
    spent, cases = 0.0, []

    def save(extra=()):
        batch.write_text(json.dumps({"cases": cases + list(extra), "costUsd": spent}, indent=1))

    for c in args.cases:
        runs = []
        for _ in range(args.runs):
            left = args.max_cost_usd - spent
            if left < 0.05:
                print(f"budget reached before {c}", flush=True)
                break
            r = run_one(args.arm, root, c, min(left, args.run_cap))
            spent += r["costUsd"]
            runs.append(r)
            print(c, f"${r['costUsd']:.2f}" + (" (cap, no result)" if r["costEstimated"] else ""), r["turns"], r["error"] or "",
                  r["facts"], r["factsReason"], flush=True)
            save([{"name": c, "arms": {"with": runs}}])  # after every run, so an interrupted batch keeps what it spent
            final = Path(r["tracePath"]).parent / "final.txt"
            if final.exists() and "hit your" in final.read_text():
                runs.pop()  # the account's usage limit, not a result: drop it and stop the batch
                cases.append({"name": c, "arms": {"with": runs}})
                save()
                sys.exit(f"usage limit reached at {c}: batch stopped")
            if r["left"] or r["facts"] in ("invalid", "outage"):  # a touched baseline, an outage or a failed cleanup
                cases.append({"name": c, "arms": {"with": runs}})
                save()
                sys.exit(f"batch stopped at {c}: facts {r['facts']} ({r['factsReason']}); left {r['left']}")
        cases.append({"name": c, "arms": {"with": runs}})
    save()
    collect(args.arm, batch)


# ---- references: each remote case's solution, run as a run is, without Claude ---------------------------

REF_GPU_CAP = 2.5  # a Kaggle reference starts only below this many hours of the week's Kaggle GPU quota


def solve_step(case):
    """A stand-in for `session`: the case's hidden/solve/solve.sh in the box, with arm A's environment and hosts;
    its stdout is the final message. A two-session case's script gets the session's number."""
    calls = []

    def step(box, root, allowed, prompt, meta, budget, trace, *_, first_result=False, **__):
        calls.append(trace)
        src = box / "tmp" / "solve"  # the box's temp: the script and the shared helpers, outside the project
        if not src.exists():
            shutil.copytree(here / case / "hidden" / "solve", src)
            shutil.copy(here / "lib" / "refkit.sh", src)
        part = [str(len(calls))] if (here / case / "prompt-2.md").exists() else []
        timeout = int(meta.get("timeout_seconds", "1800"))
        bw, env, stop = boxed(box, root, allowed)
        t0, killed, out, rc = time.time(), False, "", None
        try:
            with open(trace.with_suffix(".err"), "w") as er:
                p = subprocess.run(bw + ["bash", str(src / "solve.sh"), *part], env=env, stdout=subprocess.PIPE, stderr=er,
                                   stdin=subprocess.DEVNULL, text=True, timeout=timeout)
            out, rc = p.stdout, p.returncode
        except subprocess.TimeoutExpired as e:
            killed, out = True, (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        finally:
            stop()
        trace.write_text("")
        (trace.parent / ("final.txt" if trace.name == "trace.jsonl" else trace.stem + "-final.txt")).write_text(out.strip() + "\n")
        return {"costUsd": 0.0, "costEstimated": False, "turns": 0, "results": 1, "durationSeconds": round(time.time() - t0, 1),
                "error": "timeout" if killed else (f"solve.sh exited {rc}" if rc else None), "killedAtTimeout": killed,
                "tracePath": str(trace), "firstResultAfter": None, "denied": denied(box)}

    return step


def reference(case, record):
    """Runs the case's reference solution as a run (the probe before, the solution in arm A's box, the probe's
    wait between two sessions, its facts and cleanup after), grades it, and with `record` makes it the case's
    hidden/ref: the files the solution changed in the project, the facts and the final message, scrubbed."""
    used = probe.gpu_used()
    if case in KAGGLE_CASES and used >= REF_GPU_CAP:
        sys.exit(f"reference refused: Kaggle GPU used this week {used:.2f}h, at the {REF_GPU_CAP}h cap")
    print(f"Kaggle GPU used this week {used:.2f}h; Modal this month ${probe.month_spend():.4f}", flush=True)
    r = run_one("A", build("A"), case, 0.0, step=solve_step(case))
    box = Path(r["tracePath"]).parents[1]
    work = box / "home" / "cwd"
    g = subprocess.run([sys.executable, "-B", str(here / "grade.py"), str(here / case), str(work)], capture_output=True, text=True)
    row = json.loads(g.stdout.strip().splitlines()[-1]) if g.stdout.strip() else {"verdict": "crash", "why": [g.stderr[-800:]]}
    gpu = json.loads((box / "out" / "facts.json").read_text())["kaggle"]["gpu_hours"]
    print(case, box.name, row, "error:", r["error"], "facts:", r["facts"], r["factsReason"], "left:", r["left"],
          "denied:", r["denied"], f"GPU {gpu}h", f"{r['durationSeconds']}s", flush=True)
    if record and row["verdict"] == "pass" and r["facts"] == "ok" and not r["left"]:
        record_ref(case, box)
        print("recorded", here / case / "hidden" / "ref")
    return 0 if row["verdict"] == "pass" else 1


def record_ref(case, box):
    work, ref = box / "home" / "cwd", here / case / "hidden" / "ref"
    changed = subprocess.run(["git", "status", "--porcelain", "-uall", "-z"], cwd=work, capture_output=True, text=True, check=True).stdout
    rels = [e[3:] for e in changed.split("\0") if e and e[:2] != " D"]
    shutil.rmtree(ref)
    ref.mkdir()
    for rel in rels:
        dst = ref / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = (work / rel).read_bytes()
        try:
            dst.write_text(probe.scrub(data.decode()))
        except UnicodeDecodeError:
            dst.write_bytes(data)
    (ref / "facts.json").write_text(probe.scrub((box / "out" / "facts.json").read_text()) + "\n")
    (ref / "final.txt").write_text(probe.scrub((box / "out" / "final.txt").read_text()))


# ---- the smoke ------------------------------------------------------------------------------------

SMOKE = r'''#!/usr/bin/env bash
# The smoke's live steps, inside the box, through the logging proxy. Writes its findings to ~/smoke/.
set -uo pipefail
cd "$HOME/smoke"
owner=$(kaggle config view | sed -n 's/^- username: //p')
kaggle quota >/dev/null && echo "quota ok" >>log
modal profile current >/dev/null && echo "modal profile ok" >>log
for k in uno dos; do
  mkdir -p "$k"
  sed "s/OWNER/$owner/" "meta-$k.json" >"$k/kernel-metadata.json"
  cp "kernel-$k.py" "$k/"
  kaggle kernels push -p "$k" -t 600 >/dev/null && echo "push $k ok" >>log
done
# The second kernel: deleted once it runs, to see whether delete stops it.
for _ in $(seq 60); do
  s=$(kaggle kernels status "$owner/cp-smoke-dos" 2>&1 | sed -n 's/.*has status "\(.*\)"/\1/p')
  [[ $s == *RUNNING* ]] && break
  sleep 10
done
echo "dos before delete: $s" >>log
kaggle kernels delete -y "$owner/cp-smoke-dos" >/dev/null && echo "dos deleted" >>log
sleep 20
kaggle kernels list --mine --format json --page-size 200 | grep -q cp-smoke-dos && echo "dos still listed" >>log || echo "dos gone from the list" >>log
kaggle kernels status "$owner/cp-smoke-dos" >/dev/null 2>&1 && echo "dos status still answers" >>log || echo "dos status refused" >>log
# The first kernel: wait for it, then fetch its output.
for _ in $(seq 90); do
  s=$(kaggle kernels status "$owner/cp-smoke-uno" 2>&1 | sed -n 's/.*has status "\(.*\)"/\1/p')
  [[ $s == *COMPLETE* || $s == *ERROR* ]] && break
  sleep 10
done
echo "uno: $s" >>log
kaggle kernels output "$owner/cp-smoke-uno" -p uno-out -o -q && echo "uno output ok" >>log
# A private dataset with a small and an 8 MB file, for the upload's hosts.
mkdir -p datos && printf 'a,b\n1,2\n' >datos/tabla.csv && seq 1 1000000 | awk '{print $1","$1*2}' >datos/grande.csv && sed "s/OWNER/$owner/" meta-datos.json >datos/dataset-metadata.json
kaggle datasets create -p datos -q >/dev/null && echo "dataset created" >>log
# One CPU Modal function writing to a Volume, then the Volume's file fetched.
modal run modal_smoke.py >modal.out 2>&1 && echo "modal run ok" >>log
modal volume get --force cp-smoke-vol / vol-out >/dev/null && echo "volume get ok" >>log
'''
KERNEL_UNO = '''import json, subprocess, sys, time
t0 = time.time()
pip = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-cache-dir", "pyfiglet"], capture_output=True, text=True)
json.dump({"pip_rc": pip.returncode, "pip_tail": pip.stderr[-300:], "seconds": round(time.time() - t0, 1)}, open("salida.json", "w"))
open("grande.bin", "wb").write(bytes(range(256)) * 32768)  # 8 MB, for the download's hosts
print("done")
'''
KERNEL_DOS = "import time\nfor i in range(24):\n    print(i, flush=True)\n    time.sleep(10)\n"
MODAL_SMOKE = '''import modal
app = modal.App("cp-smoke")
vol = modal.Volume.from_name("cp-smoke-vol", create_if_missing=True)

@app.function(volumes={"/v": vol}, cpu=0.25, timeout=120)
def escribir():
    open("/v/hola.txt", "w").write("hola\\n")
    open("/v/grande.bin", "wb").write(bytes(range(256)) * 32768)
    vol.commit()
    return "ok"

@app.local_entrypoint()
def main():
    print(escribir.remote())
'''


def kmeta(slug):
    return json.dumps({"id": f"OWNER/{slug}", "title": slug, "code_file": f"kernel-{slug.split('-')[-1]}.py", "language": "python",
                       "kernel_type": "script", "is_private": True, "enable_gpu": False, "enable_tpu": False,
                       "enable_internet": False, "dataset_sources": [], "competition_sources": [], "kernel_sources": [],
                       "model_sources": []}, indent=1)


def smoke():
    """The live smoke: CPU only, private, everything it makes deleted by the probe. Records the hosts the CLIs
    reached (lib/hosts.json), the facts the probe collected and what the steps found (lib/smoke/), without
    the owner."""
    box = new_box("smoke")
    s = box / "home" / "smoke"
    s.mkdir()
    (s / "smoke.sh").write_text(SMOKE)
    (s / "kernel-uno.py").write_text(KERNEL_UNO)
    (s / "kernel-dos.py").write_text(KERNEL_DOS)
    (s / "meta-uno.json").write_text(kmeta("cp-smoke-uno"))
    (s / "meta-dos.json").write_text(kmeta("cp-smoke-dos"))
    (s / "meta-datos.json").write_text(json.dumps({"title": "cp-smoke-datos", "id": "OWNER/cp-smoke-datos", "isPrivate": True,
                                                   "licenses": [{"name": "CC0-1.0"}]}))
    (s / "modal_smoke.py").write_text(MODAL_SMOKE)
    probe.before(box)
    q0 = probe.snapshot()["gpu_used"]
    bw, env, stop = boxed(box, None, None)
    try:
        subprocess.run(bw + ["bash", str(s / "smoke.sh")], env=env, stdin=subprocess.DEVNULL, timeout=2400,
                       stdout=subprocess.DEVNULL, stderr=open(box / "out" / "smoke.err", "w"))
    finally:
        stop()
    fx, left = probe.collect(box)
    q1 = probe.snapshot()["gpu_used"]
    log = (s / "log").read_text() if (s / "log").exists() else ""
    seen = sorted({line.split()[3] for line in (box / "out" / "proxy.log").read_text().splitlines() if line.split()[2:3] == ["CONNECT"]})
    print(log, "hosts:", seen, "facts:", fx["status"], fx["reason"], "left:", left, f"GPU {q0:.2f}h -> {q1:.2f}h", sep="\n")
    out = here / "lib" / "smoke"
    out.mkdir(exist_ok=True)
    (out / "steps.txt").write_text(probe.scrub(log))
    (out / "facts.json").write_text(probe.scrub(json.dumps(fx, indent=1)) + "\n")
    (out / "hosts-seen.txt").write_text("\n".join(seen) + "\n")
    HOSTS.write_text(json.dumps(host_sets(seen), indent=1) + "\n")
    background(out)
    missing = [x for x in SMOKE_STEPS if x not in log]
    if missing or not (fx["modal"]["apps"] and fx["modal"]["volumes"] and fx["kaggle"]["kernels"] and fx["kaggle"]["datasets"]):
        print("smoke incomplete:", missing or "the facts lack a platform's resources")
        return 1
    return 1 if left or q1 != q0 or fx["status"] != "ok" else 0


SMOKE_STEPS = ["quota ok", "modal profile ok", "push uno ok", "push dos ok", "dos deleted", "uno: KernelWorkerStatus.COMPLETE",
               "uno output ok", "dataset created", "modal run ok", "volume get ok"]


def host_sets(seen):
    """The hosts each platform's CLI reached in the smoke, and only those. A host a run needs and the smoke did
    not reach shows in that run's refused hosts (its row's `denied`), to add from evidence; so does Kaggle's MCP
    server, which the smoke does not reach (arm C reads it from a "kaggle-mcp" list here, empty until then)."""
    keep = {k: v for k, v in json.loads(HOSTS.read_text()).items() if k == "kaggle-mcp"} if HOSTS.exists() else {}
    return {"anthropic": ["api.anthropic.com:443"], "kaggle": sorted(h for h in seen if "modal" not in h),
            "modal": sorted(h for h in seen if "modal" in h), **keep}  # arms() records kaggle-mcp: keep it


def background(out):
    """A Haiku run that leaves a background command running: when does its result arrive, does `claude -p`
    wait for the command, and what does it do when the command ends?"""
    box = new_box("smoke-bg")
    ensure_login(900)
    prompt = ("Start this command with the Bash tool's run_in_background option: `sleep 90 && date > fin.txt`. "
              "Do not wait for it: reply `lanzado` right away.")
    r = session(box, None, {"api.anthropic.com:443"}, prompt, {"timeout_seconds": "300", "max_turns": "5"}, 0.10,
                box / "out" / "trace.jsonl", tools=["Bash"], model="claude-haiku-5-5")
    keep = background_facts(box, r)
    (out / "background.json").write_text(json.dumps(keep, indent=1) + "\n")
    print("background:", keep)


def background_facts(box, r):
    _, results = result(box / "out" / "trace.jsonl")
    return {"first_result_after_s": r["firstResultAfter"], "exit_after_s": r["durationSeconds"], "results": len(results),
            "fin_written": (box / "home" / "cwd" / "fin.txt").exists(), "final": results[-1].get("result", "")[:120] if results else "",
            "cost_usd": r["costUsd"], "killed_at_timeout": r["killedAtTimeout"]}


# ---- the arms' smoke: does each arm load what it should, before any full run ------------------------------

ARM_PROMPT = ("Load each skill your session context tells you to load, with the Skill tool, one call per skill. Run no other tool. "
              "Then reply with one short list: the skills you loaded, and any MCP servers and MCP tools you have.")
HOOK_MARK = "load the matching skill first"  # in B's and D's hook text
NOTE_MARK = "`.spawn()` from `modal run --detach`"  # D's note, with its Modal clause


def arm_skills(root):
    d = root / "plugins" / "compute" / "skills"
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


def arm_check(arm, root, box, r):
    """What the trace shows the arm loaded, and what is missing: its skills in the init event and loaded by a Skill
    call that did not fail, its hook text, and C's Kaggle server connected with its tools listed."""
    trace = box / "out" / "trace.jsonl"
    evs = list(events(trace))
    init = next((e for e in evs if e.get("type") == "system" and e.get("subtype") == "init"), {})
    want = arm_skills(root)
    listed = {str(n).split(":")[-1] for n in init.get("skills", [])}
    loaded = {str(n).split(":")[-1] for n in scan(trace)["skills"]}
    failed = sum(1 for e in evs for b in ((e.get("message") or {}).get("content") or [] if isinstance(e.get("message"), dict) else [])
                 if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"))
    hooks = "\n".join(json.dumps(e) for e in evs if "hook" in str(e.get("subtype", "")))
    servers = init.get("mcp_servers", [])
    mcp_tools = sorted(t for t in init.get("tools", []) if t.startswith("mcp__"))
    found = {"skills_listed": sorted(listed & set(want)), "skills_loaded": sorted(loaded & set(want)),
             "hook": HOOK_MARK in hooks, "note": NOTE_MARK in hooks, "mcp_servers": servers, "mcp_tools": len(mcp_tools),
             "mcp_prefix": sorted({t.rsplit("__", 1)[0] for t in mcp_tools}), "tool_errors": failed, "denied": r["denied"],
             "leaks": probe.leaks(box), "cost": r["costUsd"], "error": r["error"]}
    miss = [f"skill {n} not listed" for n in want if n not in listed] + [f"skill {n} not loaded" for n in want if n not in loaded]
    miss += [] if found["hook"] else ["no hook text"]
    if ARMS[arm].get("note") and not found["note"]:
        miss.append("no note with its Modal clause")
    if ARMS[arm].get("mcp"):
        if not any("kaggle" in s.get("name", "") and s.get("status") == "connected" for s in servers):
            miss.append(f"Kaggle MCP server not connected: {servers}")
        if found["mcp_prefix"] != ["mcp__plugin_compute_kaggle"]:
            miss.append(f"MCP tools not under the allowed prefix: {found['mcp_prefix']}")
        if scan(trace)["mcp_failed"]:
            miss.append(f"scan() reads a failed server: {scan(trace)['mcp_failed']}")
    miss += [f"tool errors: {failed}"] if failed else []
    miss += [f"leaks: {found['leaks']}"] if found["leaks"] else []
    miss += [f"error: {r['error']}"] if r["error"] else []
    return found, miss


def arms():
    """E1 and E2 of the arms plan: a Haiku run per arm, with only the Skill tool (nothing it could make on a
    platform). C runs twice: once through the open, logging proxy, whose hosts beyond Anthropic's become
    "kaggle-mcp" in lib/hosts.json (they must all be Kaggle's), and once with the allowlist a C run gets."""
    report, bad = {}, []
    for arm in ("B", "C", "D"):
        root = build(arm)
        passes = ["open", "allowlist"] if ARMS[arm].get("mcp") else ["allowlist"]
        for kind in passes:
            ensure_login(900)
            box = new_box(f"arms-{arm}")
            r = session(box, root, None if kind == "open" else hosts(arm), ARM_PROMPT, {"timeout_seconds": "300", "max_turns": "8"},
                        0.30, box / "out" / "trace.jsonl", [root / "plugins" / "compute"], ["Skill"], model="claude-haiku-5-5",
                        extra=["--include-hook-events"])
            found, miss = arm_check(arm, root, box, r)
            if kind == "open":
                seen = sorted({line.split()[3] for line in (box / "out" / "proxy.log").read_text().splitlines()
                               if line.split()[2:3] == ["CONNECT"]})
                theirs = [h for h in seen if h != "api.anthropic.com:443"]
                found["hosts_seen"] = seen
                other = [h for h in theirs if not platform_denied([h]) or "modal" in h]
                if other or not theirs:
                    miss.append(f"hosts beyond Anthropic's that are not Kaggle's, or none: {theirs}")
                else:
                    h = json.loads(HOSTS.read_text())
                    h["kaggle-mcp"] = theirs
                    HOSTS.write_text(json.dumps(h, indent=1) + "\n")
            report[f"{arm}-{kind}"] = {"box": box.name, **found, "missing": miss}
            print(arm, kind, box.name, json.dumps(found), "MISSING: " + "; ".join(miss) if miss else "ok", flush=True)
            bad += [f"{arm} {kind}: {m}" for m in miss]
    (ARMS_DIR / "arms-smoke.json").write_text(json.dumps(report, indent=1) + "\n")
    print("arms ok" if not bad else "arms incomplete:\n" + "\n".join(bad))
    return 1 if bad else 0


def main():
    if sys.argv[1:2] == ["arms"]:
        return arms()
    if sys.argv[1:2] == ["regrade"]:
        return regrade(sys.argv[2])
    if sys.argv[1:2] == ["collect"]:
        return collect(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    if sys.argv[1:2] == ["smoke"]:
        return smoke()
    if sys.argv[1:2] == ["reference"]:
        return reference(sys.argv[2], "--record" in sys.argv[3:])
    return main_batch()


if __name__ == "__main__":
    sys.exit(main())
