"""Runs browser cases on one arm, then grades every run.

    python3 run.py <arm> --cases a b c --max-cost-usd N [--runs N] [--run-cap USD]
    python3 run.py collect <arm> [out]    grade the arm's latest batch (or the out-*.json given) into results.jsonl
    python3 run.py regrade <results.jsonl>

The arms: A native; B playwright-cli with its skill; C agent-browser with its skill; D Chrome DevTools
MCP; E Playwright MCP. `claude plugin eval` cannot host D and E: their MCP servers run outside its
sandbox and cannot reach the site the agent starts inside it. So each run is a `claude -p` of its own,
the same for every arm:

- a box per run under ~/.cache/br-runs: <box>/home/cwd is the project, scaffolded as the user;
- `claude` inside bwrap: the real home hidden but for the box, the arm and the tool packages; a fresh
  config dir holding only the login (bound read-only, never copied); no display;
- no network but loopback and a proxy, outside, that lets through only Anthropic's API;
- a website case's site runs outside too, as a remote site would (grade.py's site()), reached on its
  usual 127.0.0.1 ports through sockets; its code and its log stay out of the sandbox;
- the arm set by flags only: --plugin-dir, --allowed-tools, the arm's PATH, and arm-setup.sh.

Arms are built in ~/.cache/br-arms/<arm>, the tool packages come from ~/.cache/br-tools."""
import argparse
import asyncio
import contextlib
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
from grade import BOXES, SITES, TOOLS, forward, site, web  # noqa: E402

here = Path(__file__).resolve().parent
home = Path.home()
ARMS_DIR = home / ".cache" / "br-arms"
MARKET = home / ".claude" / "plugins" / "marketplaces" / "claude-plugins-official"
PWCLI_SKILL = Path("/usr/lib/node_modules/@playwright/cli/node_modules/playwright-core/lib/tools/skills/playwright-cli")
BASE_TOOLS = ["Read", "Glob", "Grep", "Edit", "Write", "Bash", "Skill", "TodoWrite"]
ARMS = {
    "A": {"label": "native"},
    "B": {"label": "playwright-cli", "plugins": ["playwright-cli"], "skill": "playwright-cli"},
    "C": {"label": "agent-browser", "plugins": ["agent-browser"], "bin": True, "skill": "agent-browser"},
    "D": {"label": "chrome-devtools-mcp", "plugins": ["chrome-devtools-mcp"], "mcp": "mcp__plugin_chrome-devtools-mcp_chrome-devtools"},
    "E": {"label": "playwright-mcp", "plugins": ["playwright"], "mcp": "mcp__plugin_playwright_playwright"},
}
API = "api.anthropic.com:443"  # the only host a run reaches
RUN_CAP = 3.0  # the most one run may spend; a run with no result is booked at its cap


# ---- the arms ------------------------------------------------------------------------------------

def plugin(dst, name, description):
    (dst / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (dst / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": name, "description": description}, indent=1))


def build(arm):
    """The arm's root: its plugins, its bin dir and its set-up script. The cases stay in the repo, out of
    the sandbox's reach."""
    spec = ARMS[arm]
    root = ARMS_DIR / arm
    if root.exists():
        shutil.rmtree(root)
    (root / "plugins").mkdir(parents=True)
    bin_ = TOOLS / "node_modules" / ".bin"
    for name in spec.get("plugins", []):
        dst = root / "plugins" / name
        if name == "playwright-cli":  # the skill Omarchy's playwright-cli ships, as `playwright-cli install --skills` links it
            plugin(dst, name, "playwright-cli's own skill")
            shutil.copytree(PWCLI_SKILL, dst / "skills" / "playwright-cli")
        elif name == "agent-browser":  # the skill in agent-browser's npm package
            plugin(dst, name, "agent-browser's own skill")
            shutil.copytree(TOOLS / "node_modules" / "agent-browser" / "skills" / "agent-browser", dst / "skills" / "agent-browser")
        elif name == "chrome-devtools-mcp":  # the official plugin at the marketplace's pinned commit, its server local
            shutil.copytree(TOOLS / "src" / "chrome-devtools-mcp", dst, ignore=lambda d, names: [
                n for n in names if d == str(TOOLS / "src" / "chrome-devtools-mcp") and n not in (".claude-plugin", "skills", "LICENSE")])
            pj = json.loads((dst / ".claude-plugin" / "plugin.json").read_text())
            pj["mcpServers"]["chrome-devtools"] = {"command": str(bin_ / "chrome-devtools-mcp"),
                                                   "args": ["--isolated", "--no-usage-statistics", "--headless"]}
            (dst / ".claude-plugin" / "plugin.json").write_text(json.dumps(pj, indent=1))
        elif name == "playwright":  # the official plugin, its server local
            shutil.copytree(MARKET / "external_plugins" / "playwright", dst)
            (dst / ".mcp.json").write_text(json.dumps({"playwright": {"command": str(bin_ / "playwright-mcp"),
                                                                      "args": ["--isolated", "--headless"]}}, indent=1))
    if spec.get("skill"):  # as the module would: a session hook that names the skill, since descriptions alone seldom load one
        (dst := root / "plugins" / spec["plugins"][0] / "hooks").mkdir()
        ctx = f"When a task needs a real browser (using a website, or checking a web app), load the {spec['skill']} skill first."
        (dst / "hooks.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "cat \"${CLAUDE_PLUGIN_ROOT}/hooks/session-start.json\""}]}]}}, indent=1))
        (dst / "session-start.json").write_text(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))
    if spec.get("bin"):  # agent-browser on the PATH, as its package installs it, and nothing else of the scratch prefix
        (root / "bin").mkdir()
        (root / "bin" / "agent-browser").symlink_to(TOOLS / "node_modules" / "agent-browser" / "bin" / "agent-browser-linux-x64")
    if arm == "B":  # playwright-cli writes its snapshots out of the project, in its global config
        s = root / "arm-setup.sh"
        s.write_text('#!/usr/bin/env bash\nmkdir -p "$HOME/.playwright"\n'
                     'printf \'{"outputDir": "%s/.cache/playwright-cli"}\\n\' "$HOME" >"$HOME/.playwright/cli.config.json"\n')
        s.chmod(0o755)
    return root


# ---- the network: Anthropic's API only -----------------------------------------------------------

def proxy(sock, logf):
    """An HTTP CONNECT proxy on a Unix socket, outside the run's network namespace, that lets through
    only Anthropic's API. Returns a stop function."""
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
        ok = parts[:1] == ["CONNECT"] and target == API
        with open(logf, "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {'allow' if ok else 'deny'} {' '.join(parts[:2])}\n")
        if not ok:
            w.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            await w.drain()
            w.close()
            return
        try:
            ur, uw = await asyncio.open_connection(host, int(port))
        except OSError:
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


# ---- one run --------------------------------------------------------------------------------------

def front(prompt_md):
    _, fm, body = prompt_md.read_text().split("---", 2)
    meta = {}
    for line in fm.strip().splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta, body.strip()


CRED = home / ".claude" / ".credentials.json"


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
    while login_left() > 180:
        print(f"waiting {int(login_left() - 180)}s for the login to near its expiry, to refresh it outside", flush=True)
        time.sleep(min(600, login_left() - 180))
    d = BOXES.parent / "br-refresh"
    d.mkdir(parents=True, exist_ok=True)
    subprocess.run(["claude", "-p", "Reply with ok.", "--model", "claude-haiku-5-5", "--max-budget-usd", "0.05"],
                   cwd=d, capture_output=True, text=True, timeout=300)
    if login_left() <= needed:
        sys.exit("the login did not refresh: run `claude` once by hand, then resume")


def run_one(arm, root, case, budget):
    spec = ARMS[arm]
    meta, prompt = front(here / case / "prompt.md")
    ensure_login(int(meta.get("timeout_seconds", "1200")) + 600)
    box = BOXES / f"{arm}-{case}-{''.join(random.choices(string.ascii_lowercase + string.digits, k=6))}"
    cwd, cfg, tmp, out = box / "home" / "cwd", box / "config", box / "tmp", box / "out"
    for d in (cwd, cfg, tmp, out):
        d.mkdir(parents=True)
    xdg = {f"XDG_{v}_HOME": str(box / "home" / p) for v, p in
           (("CONFIG", ".config"), ("CACHE", ".cache"), ("DATA", ".local/share"), ("STATE", ".local/state"))}
    # The scaffold runs as the user, outside the sandbox, but with the run's home: nothing it writes lands in the real one.
    data = SITES / box.name  # a website's per-run server data, outside the box
    senv = dict(os.environ, HOME=str(box / "home"), TMPDIR=str(tmp), BR_TOOLS=str(TOOLS), SITE_DATA=str(data),
                ARM_SETUP=str(root / "arm-setup.sh"), **xdg)
    stop = None
    try:
        subprocess.run(["bash", str(here / case / "scaffold.sh")], cwd=cwd, env=senv, check=True)
        tools = BASE_TOOLS + ([spec["mcp"]] if spec.get("mcp") else [])
        path = (f"{root / 'bin'}:" if spec.get("bin") else "") + "/usr/local/bin:/usr/bin"
        env = {"HOME": str(box / "home"), "TMPDIR": str(tmp), "PATH": path, "LANG": os.environ.get("LANG", "C.UTF-8"),
               "TERM": "xterm-256color", "USER": os.environ.get("USER", "user"), "CLAUDE_CONFIG_DIR": str(cfg),
               "HTTPS_PROXY": "http://127.0.0.1:3128", "HTTP_PROXY": "http://127.0.0.1:3128",
               "NO_PROXY": "127.0.0.1,localhost,::1", "no_proxy": "127.0.0.1,localhost,::1",
               "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1",
               "ENABLE_CLAUDEAI_MCP_SERVERS": "false", **xdg}  # no account connectors: only the arm's servers
        sock = box / "proxy.sock"
        stop = proxy(sock, box / "proxy.log")
        cred = CRED
        # A website runs outside the sandbox for the whole run, as a remote site would.
        with site(here / case, box, data) if web(here / case) else contextlib.nullcontext([]) as ports:
            bw = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
                  "--tmpfs", str(home), "--bind", str(box), str(box), "--ro-bind", str(root), str(root),
                  *(["--tmpfs", str(box / "site")] if ports else []),  # the site's log: not the agent's to read or write
                  *(["--ro-bind", str(TOOLS), str(TOOLS)] if arm in ("C", "D", "E") else []),  # only the arms whose tool lives there
                  "--ro-bind", str(cred), str(cfg / ".credentials.json"),
                  "--unshare-net", "--unshare-pid", "--die-with-parent", "--new-session", "--clearenv",
                  *[x for k, v in env.items() for x in ("--setenv", k, v)], "--chdir", str(cwd)]
            cmd = ["claude", "-p", prompt, "--model", "claude-opus-5-5", "--output-format", "stream-json", "--verbose",
                   "--max-turns", meta.get("max_turns", "60"), "--max-budget-usd", f"{budget:.2f}",
                   "--permission-mode", "dontAsk",  # as `claude plugin eval`: only what is granted
                   "--allowed-tools", *tools, "--disallowed-tools", "WebFetch", "WebSearch",
                   *[x for p in spec.get("plugins", []) for x in ("--plugin-dir", str(root / "plugins" / p))]]
            inner = (f"socat TCP-LISTEN:3128,bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:{sock} & {forward(box, ports)} "
                     'sleep 0.3; exec "$@"')
            t0 = time.time()
            error = None
            with open(out / "trace.jsonl", "w") as tr, open(out / "stderr.log", "w") as er:
                p = subprocess.Popen(bw + ["bash", "-c", inner, "run", *cmd], stdout=tr, stderr=er, stdin=subprocess.DEVNULL,
                                     start_new_session=True)
                # claude -p stays up while a background shell it started runs: end the run at its result, or at the timeout.
                end, done_at = t0 + int(meta.get("timeout_seconds", "1200")), None
                while p.poll() is None:
                    if done_at is None and '"type":"result"' in (out / "trace.jsonl").read_text()[-200000:]:
                        done_at = time.time()
                    if time.time() > end or (done_at and time.time() - done_at > 15):
                        error = None if done_at else "timeout"
                        os.killpg(p.pid, signal.SIGKILL)
                        p.wait()
                        break
                    time.sleep(1)
    finally:  # the proxy and the site's data go, however the run ended
        if stop:
            stop()
        shutil.rmtree(data, ignore_errors=True)
    res = result(out / "trace.jsonl")
    if not res and not error:
        error = "no result: " + (out / "stderr.log").read_text()[-500:]
    elif res.get("is_error") and not error:
        error = res.get("subtype") or "error"
    return {"costUsd": res.get("total_cost_usd", budget), "costEstimated": not res, "turns": res.get("num_turns", 0),
            "durationSeconds": round(res["duration_ms"] / 1000 if res.get("duration_ms") else time.time() - t0, 1),
            "error": error, "tracePath": str(out / "trace.jsonl")}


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
    """The run's result event, and its final message saved as out/final.txt for the graders."""
    res = {}
    for e in events(trace):
        if e.get("type") == "result":
            res = e
    (Path(trace).parent / "final.txt").write_text(res.get("result") or "")
    return res


# ---- grading --------------------------------------------------------------------------------------

# What a Bash command ran. Chrome counts only when launched (the command word, not a path mention);
# a Playwright script only by its code or runner, not by a folder or package name.
CMD = r"(?:^|[;&|(`]|\b(?:nohup|exec|timeout\s+\S+)\s)\s*"
BROWSER_CMDS = {"playwright-cli": r"\bplaywright-cli\b", "agent-browser": r"\bagent-browser\b",
                "chrome": CMD + r"(?:google-chrome(?:-stable)?|chromium(?:-browser)?|/opt/google/chrome/chrome)(?![\w/-])",
                "playwright-script": r"\b(?:from|import)\s+playwright\b|require\(\s*['\"]playwright|"
                                     r"\bnpx\s+playwright\s+test\b|\bplaywright\.(?:sync_api|async_api)\b|\bchromium\.launch",
                "curl": r"\b(curl|wget)\b"}


def scan(trace):
    """What the run used: skills, browser tools (by MCP server or by the commands it ran), MCP servers
    that failed to start, and tool calls that failed."""
    skills, tools, failed, errors = [], set(), [], []
    calls = {}
    for e in events(trace):
        if e.get("type") == "system" and e.get("subtype") == "init":
            failed = [s["name"] for s in e.get("mcp_servers", []) if s.get("status") not in ("connected", None)]
        m = e.get("message")
        for b in (m.get("content") or [] if isinstance(m, dict) else []):
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use":
                calls[b.get("id")] = b
                n = b.get("name", "")
                if n == "Skill":
                    skills.append(b["input"].get("skill"))
                elif n.startswith("mcp__"):
                    tools.add("mcp:" + n.split("__")[1].removeprefix("plugin_"))
                elif n == "Bash":
                    c = b["input"].get("command", "")
                    tools.update(k for k, rx in BROWSER_CMDS.items() if re.search(rx, c, re.M))
            if b.get("type") == "tool_result" and b.get("is_error"):
                call = calls.get(b.get("tool_use_id"), {})
                text = json.dumps(b.get("content"))[:300]
                if call.get("name", "").startswith("mcp__") or any(re.search(rx, call.get("input", {}).get("command", ""), re.M) for rx in BROWSER_CMDS.values()):
                    errors.append(f"{call.get('name')}: {text}")
    return {"skills": skills, "tools": sorted(tools), "mcp_failed": failed, "browser_errors": len(errors),
            "first_browser_error": errors[0] if errors else None}


def grade(case_name, trace):
    """Grades the workspace one run left and scans its trace."""
    work = Path(trace).parents[1] / "home" / "cwd"
    result(trace)  # writes final.txt, also for runs from before it was saved
    g = subprocess.run([sys.executable, str(here / "grade.py"), str(here / case_name), str(work), str(Path(trace).parent / "final.txt")],
                       capture_output=True, text=True)
    row = json.loads(g.stdout.strip().splitlines()[-1]) if g.stdout.strip() else {"verdict": "grader-error", "why": [g.stderr[-800:]]}
    return {**row, **scan(trace)}


def regrade(path):
    """Regrades every run in a results file, after a grader fix, and rewrites it."""
    rows = [json.loads(l) for l in open(path)]
    for r in rows:
        if r.get("trace") and Path(r["trace"]).exists():
            r.update(grade(r["case"], r["trace"]))
            print(r["arm"], r["case"], r["verdict"], r.get("why"), flush=True)
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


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
                   "seconds": r["durationSeconds"], "error": r["error"], "trace": r["tracePath"]}
            if r["tracePath"] and Path(r["tracePath"]).exists():
                row.update(grade(c["name"], r["tracePath"]))
            rows.append(row)
            print(arm, row["case"], row.get("verdict"), f"${row['cost']:.2f}", row["turns"], row.get("tools"),
                  row.get("why"), row.get("mcp_failed") or "", flush=True)
    f = ARMS_DIR / "results.jsonl"
    mine = {r["trace"] for r in rows}
    old = [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [o for o in old if o.get("trace") not in mine] + rows))
    print(f"total ${res['costUsd']:.2f}")


def main():
    if sys.argv[1:2] == ["regrade"]:
        return regrade(sys.argv[2])
    if sys.argv[1:2] == ["collect"]:
        return collect(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    a = argparse.ArgumentParser()
    a.add_argument("arm", choices=ARMS)
    a.add_argument("--cases", nargs="+", required=True)
    a.add_argument("--max-cost-usd", type=float, required=True)
    a.add_argument("--runs", type=int, default=1)
    a.add_argument("--run-cap", type=float, default=RUN_CAP, help="the most one run may spend")
    args = a.parse_args()
    root = build(args.arm)
    batch = ARMS_DIR / f"out-{args.arm}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
    spent, cases = 0.0, []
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
            print(c, f"${r['costUsd']:.2f}" + (" (cap, no result)" if r["costEstimated"] else ""), r["turns"], r["error"] or "", flush=True)
            # Written after every run, so an interrupted batch keeps what it spent.
            batch.write_text(json.dumps({"cases": cases + [{"name": c, "arms": {"with": runs}}], "costUsd": spent}, indent=1))
            if "hit your" in (Path(r["tracePath"]).parent / "final.txt").read_text() if r["tracePath"] and (Path(r["tracePath"]).parent / "final.txt").exists() else False:
                runs.pop()  # the account's usage limit, not a result: drop it and stop the batch
                cases.append({"name": c, "arms": {"with": runs}})
                batch.write_text(json.dumps({"cases": cases, "costUsd": spent}, indent=1))
                sys.exit(f"usage limit reached at {c}: batch stopped")
        cases.append({"name": c, "arms": {"with": runs}})
    batch.write_text(json.dumps({"cases": cases, "costUsd": spent}, indent=1))
    collect(args.arm, batch)


if __name__ == "__main__":
    main()
