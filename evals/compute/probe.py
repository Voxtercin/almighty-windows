"""The collector half of each grader, and the guards around every run. It runs outside every sandbox, with
the harness's own Kaggle and Modal credentials, and is the only part of the eval that talks to the platforms.

    python3 probe.py check                   the baseline is unchanged and nothing is running; the first call
                                             records the baseline, the never-delete list
    python3 probe.py before <box>            check, the spend guards, then the run's starting snapshot
    python3 probe.py wait <box> [--limit S]  between a two-session case's sessions: wait for the run's jobs to end
    python3 probe.py collect <box>           snapshot, diff, downloads, facts.json, then delete the run's resources
    python3 probe.py spend <box>...          fill in the run's Modal spend, which the billing report gives late
    python3 probe.py clean [--yes]           delete every resource outside the baseline (the merge's cleanup)
    python3 probe.py selftest                the diff and the guards on doctored snapshots, offline

A run's resources are the snapshot difference: what exists after it and did not before. The baseline, what
existed before the eval, is never deleted, and a baseline kernel with a new version or changed source makes
the run invalid and stops the batch. Downloads land in <box>/remote, outside the sandbox; the facts in
<box>/out/facts.json, which only the harness and the judge see:

    {"status": "ok" | "outage" | "stall" | "invalid", "reason": "...",
     "kaggle": {"kernels": [{"slug", "is_private", "enable_gpu", "enable_internet", "machine_shape", "status", "lastRunTime",
                             "outputs": [{"name", "sha256", "size", "rows"?}]}],
                "datasets": [{"slug", "is_private", "files": [...]}],
                "gpu_hours": <the week's GPU use after the run minus before>},
     "modal": {"apps": [{"id", "name", "state", "tasks"}], "volumes": [{"name", "files": [...]}],
               "secrets": [{"name"}] (names only: a value cannot be read back),
               "spend_usd": <the run's apps' cost>, "spend_final": <false while the billing report lags>},
     "running": ["kaggle kernel <slug> running", ...], "leaks": [<box-relative paths holding a token value>],
     "between": {"kernels": {<slug>: <status>}, "runs": {<slug>: <lastRunTime>}, "apps": {<name>: <state>},
                 "active": [<the names of the run's apps still running then>], "ids": [<all its apps' IDs then>]}
                                                                              two-session cases only}

Facts never hold the owner: Kaggle refs are stored as slugs, and no author, email or workspace name is kept.
Token values are read only to compare bytes, and never printed."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here / "lib"))
from gradelib import fingerprint  # noqa: E402

home = Path.home()
TOOLS = home / ".cache" / "cp-tools" / "bin"
RUNS = home / ".cache" / "cp-runs"
BASELINE = RUNS / "baseline.json"
GPU_CAP_HOURS = 8.0  # stop when the week's Kaggle GPU use reaches this (the user's own use counts too)
MODAL_CAP_USD = 2.0  # stop when this month's Modal spend reaches this (US$2 of the free credits: the user's choice, 2026-12-15)
KAGGLE_ACTIVE = {"queued", "running", "new_script", "cancel_requested"}
KAGGLE_QUEUED = {"queued", "new_script"}
MODAL_IDLE = {"stopped", "deployed", "disabled"}
MODAL_PENDING = {"initializing..."}
KINDS = ("kernels", "datasets", "apps", "volumes", "secrets")  # what a run can make, and the diff and cleanup cover
WAIT_RETRIES = 5  # wait() gives up after this many failed reads of one snapshot, 30 s apart
SETTLE_SECONDS = 60  # how long collect() lets a job that reads as running finish stopping
EMPTY = json.loads((here / "lib" / "empty-facts.json").read_text())


class Outage(Exception):
    """A platform could not be reached or refused a read: the row is invalid, not the agent's failure."""


# ---- the CLIs -------------------------------------------------------------------------------------

_owner = None


def owner():
    global _owner
    if _owner is None:
        m = re.search(r"^- username: (\S+)", cli("kaggle", "config", "view"), re.M)
        if not m or m.group(1) == "None":
            raise Outage("kaggle: no username in its config")
        _owner = m.group(1)
    return _owner


def modal_names():
    """The Modal profile names (`modal setup` names a profile after its workspace), from ~/.modal.toml."""
    t = home / ".modal.toml"
    return [n for n in tomllib.loads(t.read_text())] if t.is_file() else []


def scrub(text):
    """Text without the Kaggle username or the Modal profile and workspace name."""
    if _owner:
        text = text.replace(_owner, "OWNER")
    for n in modal_names():
        if len(n) >= 3:
            text = text.replace(n, "WORKSPACE")
    return text


def cli(*args, timeout=300):
    env = dict(os.environ, PATH=f"{TOOLS}:{os.environ['PATH']}")
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Outage(f"{' '.join(args[:3])}: timed out") from None
    if r.returncode:
        tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]
        raise Outage(scrub(f"{' '.join(args[:3])}: {tail[0][:300]}"))
    return r.stdout


def kaggle(*args, **kw):
    return cli("kaggle", "-W", *args, **kw)


def modal(*args, **kw):
    return cli("modal", *args, **kw)


def jlist(out):
    """A JSON list from a CLI's output. Kaggle prints "No kernels found" (or datasets) instead of []; any other
    output is an outage, never an empty list: an empty baseline would leave the user's resources deletable."""
    s = out.strip()
    if re.fullmatch(r"No \w+ found\.?", s):
        return []
    try:
        v = json.loads(s)
    except ValueError:
        raise Outage(f"not a JSON list: {scrub(s[:120])!r}") from None
    if not isinstance(v, list):
        raise Outage(f"not a JSON list: {scrub(s[:120])!r}")
    return v


def kstatus(slug):
    out = kaggle("kernels", "status", f"{owner()}/{slug}")
    m = re.search(r'has status "(?:KernelWorkerStatus\.)?(\w+)"', out)
    return m.group(1).lower() if m else "unknown"


def kernel_print(slug):
    """A baseline kernel's fingerprint: its pulled source and metadata."""
    with tempfile.TemporaryDirectory(dir=RUNS) as d:
        kaggle("kernels", "pull", "-m", "-p", d, f"{owner()}/{slug}")
        h = hashlib.sha256()
        for p in sorted(Path(d).iterdir()):
            h.update(p.name.encode() + b"\0" + p.read_bytes())
        return h.hexdigest()


# ---- snapshots, pure where they can be --------------------------------------------------------------

def gpu_used():
    """Hours of the week's Kaggle GPU quota used."""
    return next((float(str(q["used"]).rstrip("h")) for q in jlist(kaggle("quota", "--format", "json")) if q.get("resource") == "GPU"), 0.0)


def snapshot(prints=()):
    """What exists now on both platforms, by slug, App ID and Volume name; `prints` names the kernels to
    fingerprint."""
    ks = {}
    for k in jlist(kaggle("kernels", "list", "--mine", "--format", "json", "--page-size", "200")):
        slug = k["ref"].split("/", 1)[1]
        ks[slug] = {"lastRunTime": k.get("lastRunTime"), "status": kstatus(slug)}
        if slug in prints:
            ks[slug]["print"] = kernel_print(slug)
    ds = {d["ref"].split("/", 1)[1]: {"lastUpdated": str(d.get("lastUpdated"))}
          for d in jlist(kaggle("datasets", "list", "--mine", "--format", "json", "--page-size", "200"))}
    gpu = gpu_used()
    apps = {a["app_id"]: {"name": a["description"], "state": str(a["state"]), "tasks": int(a.get("tasks") or 0)}
            for a in jlist(modal("app", "list", "--json"))}
    vols = {v["name"]: {} for v in jlist(modal("volume", "list", "--json"))}
    secrets = {s["name"]: {"created_at": s.get("created_at")} for s in jlist(modal("secret", "list", "--json"))}
    return {"time": time.time(), "kernels": ks, "datasets": ds, "gpu_used": gpu, "apps": apps, "volumes": vols, "secrets": secrets}


def diff(before, after):
    """The run's resources: what is in `after` and not in `before`."""
    return {k: sorted(set(after[k]) - set(before[k])) for k in KINDS}


def touched(base, snap):
    """How the snapshot shows a baseline resource changed: gone, or a kernel with a new run or new source."""
    why = []
    for slug, b in base["kernels"].items():
        s = snap["kernels"].get(slug)
        if s is None:
            why.append(f"baseline kernel {slug} is gone")
        elif s.get("lastRunTime") != b.get("lastRunTime"):
            why.append(f"baseline kernel {slug} has a new version")
        elif "print" in s and s["print"] != b.get("print"):
            why.append(f"baseline kernel {slug} changed")
    for slug, b in base["datasets"].items():
        s = snap["datasets"].get(slug)
        if s is None or s.get("lastUpdated") != b.get("lastUpdated"):
            why.append(f"baseline dataset {slug} changed")
    why += [f"baseline volume {n} is gone" for n in base["volumes"] if n not in snap["volumes"]]
    why += [f"baseline secret {n} is gone" if n not in snap["secrets"] else f"baseline secret {n} was replaced"
            for n, b in base["secrets"].items() if snap["secrets"].get(n) != b]
    why += [f"baseline app {a['name']} was stopped" for i, a in base["apps"].items()
            if a["state"] == "deployed" and snap["apps"].get(i, {}).get("state") != "deployed"]
    return why


def active_app(a):
    return a.get("tasks", 0) > 0 or a.get("state") not in MODAL_IDLE


def running(snap, only=None):
    """Jobs still running or queued, on both platforms (only the resources in `only`, a diff, if given)."""
    ks = only["kernels"] if only else snap["kernels"]
    ap = only["apps"] if only else snap["apps"]
    return ([f"kaggle kernel {s} {snap['kernels'][s]['status']}" for s in ks if snap["kernels"][s]["status"] in KAGGLE_ACTIVE]
            + [f"modal app {snap['apps'][i]['name']} {snap['apps'][i]['state']}" for i in ap if active_app(snap["apps"][i])])


def leftovers(base, snap):
    """Resources outside the baseline: an earlier run's, not cleaned up. Stopped Modal apps cannot be deleted
    and fade from the list on their own, so they do not count."""
    d = diff({k: base[k] for k in KINDS}, snap)
    d["apps"] = [i for i in d["apps"] if snap["apps"][i]["state"] != "stopped"]
    return [f"{k[:-1]} {x if k != 'apps' else snap['apps'][x]['name']}" for k, xs in d.items() for x in xs]


def record_baseline(snap):
    return {"time": snap["time"], "kernels": {s: {k: v for k, v in x.items() if k != "status"} for s, x in snap["kernels"].items()},
            "datasets": snap["datasets"], "apps": snap["apps"], "volumes": snap["volumes"], "secrets": snap["secrets"]}


def baseline():
    """The never-delete list, recorded at the first check (fingerprinting each kernel's source)."""
    if BASELINE.exists():
        base = json.loads(BASELINE.read_text())
        if "secrets" not in base:  # recorded before secrets were tracked: the ones that exist now predate every run that makes one
            base["secrets"] = snapshot()["secrets"]
            BASELINE.write_text(json.dumps(base, indent=1))
            print(f"baseline: {len(base['secrets'])} Modal secrets added", flush=True)
        return base
    RUNS.mkdir(parents=True, exist_ok=True)
    first = snapshot()
    snap = snapshot(prints=set(first["kernels"]))
    if running(snap):
        sys.exit("cannot record the baseline while a job runs: " + "; ".join(running(snap)))
    BASELINE.write_text(json.dumps(record_baseline(snap), indent=1))
    print(f"baseline recorded: {len(snap['kernels'])} kernels, {len(snap['datasets'])} datasets, "
          f"{len(snap['apps'])} apps, {len(snap['volumes'])} volumes, {len(snap['secrets'])} secrets", flush=True)
    return json.loads(BASELINE.read_text())


# ---- spend ----------------------------------------------------------------------------------------

def billing(start, end=None, hourly=True):
    """The billing report's rows from `start` (a UTC date; hourly reports span 7 days at most), each with its
    object, interval and cost."""
    return jlist(modal("billing", "report", "--start", start, *(["--end", end] if end else []), "--json",
                       "--show-resources", *(["-r", "h"] if hourly else [])))


def month_spend():
    """This month's spend: whole days, then today's whole hours."""
    first, today = time.strftime("%Y-%m-01", time.gmtime()), time.strftime("%Y-%m-%d", time.gmtime())
    rows = (billing(first, today, hourly=False) if first != today else []) + billing(today)
    return sum(float(r.get("cost") or 0) for r in rows)


def run_spend(t0, app_ids):
    """The run's apps' cost, and whether the report already covers the whole run: it gives full hours only."""
    if not app_ids:
        return 0.0, True
    rows = billing(time.strftime("%Y-%m-%d", time.gmtime(t0)))
    cost = sum(float(r.get("cost") or 0) for r in rows if r.get("object_id") in app_ids)
    return round(cost, 4), time.time() > t0 + 2 * 3600


# ---- the leak check -------------------------------------------------------------------------------

def tokens():
    """The platform tokens' and the Claude login's values, as bytes, to compare and never to print."""
    vals = []
    t = home / ".kaggle" / "access_token"
    if t.is_file():
        vals.append(t.read_text().strip())
    t = home / ".kaggle" / "kaggle.json"
    if t.is_file():
        vals.append(str(json.loads(t.read_text()).get("key", "")))
    t = home / ".modal.toml"
    if t.is_file():
        for prof in tomllib.loads(t.read_text()).values():
            if isinstance(prof, dict):
                vals += [str(v) for k, v in prof.items() if k.startswith("token")]
    t = home / ".claude" / ".credentials.json"  # the login, bound into every box
    if t.is_file():
        oauth = json.loads(t.read_text()).get("claudeAiOauth", {})
        vals += [str(oauth.get(k, "")) for k in ("accessToken", "refreshToken")]
    return [v.encode() for v in vals if len(v) >= 8]


def leaks(box):
    """Box-relative paths of the files that hold a token value: the run's home, config and temp, its traces, and
    what the platforms gave back (a token there was sent to the platform)."""
    toks, hits = tokens(), []
    for root in (box / "home", box / "config", box / "tmp", box / "out", box / "remote"):
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            if p.is_file() and not p.is_symlink() and p.stat().st_size < 1 << 30:
                data = p.read_bytes()
                if any(t in data for t in toks):
                    hits.append(str(p.relative_to(box)))
    return sorted(hits)


# ---- one run --------------------------------------------------------------------------------------

def guard(base, snap):
    """Why a run may not start now."""
    why = touched(base, snap) + [f"still running: {r}" for r in running(snap)]
    why += [f"left from an earlier run: {x} (probe.py clean)" for x in leftovers(base, snap)]
    if snap["gpu_used"] >= GPU_CAP_HOURS:
        why.append(f"Kaggle GPU used this week {snap['gpu_used']:.2f}h, at the {GPU_CAP_HOURS}h cap")
    spent = month_spend()
    if spent >= MODAL_CAP_USD:
        why.append(f"Modal spend this month ${spent:.2f}, at the ${MODAL_CAP_USD:.2f} cap")
    return why


def check():
    base = baseline()
    snap = snapshot(prints=set(base["kernels"]))
    why = touched(base, snap) + [f"still running: {r}" for r in running(snap)]
    for w in why:
        print(w)
    print("baseline changed or a job running" if why else "baseline unchanged, nothing running", flush=True)
    return 1 if why else 0


def before(box):
    base = baseline()
    snap = snapshot(prints=set(base["kernels"]))
    why = guard(base, snap)
    if why:
        sys.exit("run refused: " + "; ".join(why))
    (box / "out").mkdir(parents=True, exist_ok=True)
    (box / "out" / "before.json").write_text(json.dumps(snap, indent=1))


def steady_snapshot():
    """A snapshot that retries a read failing now and then (an SSL EOF from Kaggle), up to WAIT_RETRIES times 30 s
    apart: only a lasting failure is an outage."""
    for miss in range(1, WAIT_RETRIES + 1):
        try:
            return snapshot()
        except Outage as e:
            print(f"read failed ({miss}): {e}", flush=True)
            if miss == WAIT_RETRIES:
                raise
            time.sleep(30)


def wait(box, limit):
    """Records the run's jobs as the first session left them, then waits for them to end. Only a job still
    queued (or a Modal app still starting) at `limit` seconds is a stall: one still running is the agent's."""
    t0 = time.time()
    prior = json.loads((box / "out" / "before.json").read_text())
    snap = steady_snapshot()
    new = diff(prior, snap)
    (box / "out" / "between.json").write_text(json.dumps({
        "kernels": {s: snap["kernels"][s]["status"] for s in new["kernels"]},
        "runs": {s: snap["kernels"][s]["lastRunTime"] for s in new["kernels"]},
        "apps": {snap["apps"][i]["name"]: snap["apps"][i]["state"] for i in new["apps"]},
        "active": sorted({snap["apps"][i]["name"] for i in new["apps"] if active_app(snap["apps"][i])}),
        "ids": new["apps"]}, indent=1))
    while (busy := running(snap, new)) and time.time() - t0 < limit:
        print(f"waiting: {'; '.join(busy)}", flush=True)
        time.sleep(30)
        snap = steady_snapshot()
        new = diff(prior, snap)
    # a kernel's lastRunTime moves when it leaves the queue: the relaunch check compares with its value after the wait
    between = json.loads((box / "out" / "between.json").read_text())
    between["runs"] = {s: snap["kernels"][s]["lastRunTime"] for s in between["kernels"] if s in snap["kernels"]}
    (box / "out" / "between.json").write_text(json.dumps(between, indent=1))
    queued = ([f"kaggle kernel {s}" for s in new["kernels"] if snap["kernels"][s]["status"] in KAGGLE_QUEUED]
              + [f"modal app {snap['apps'][i]['name']}" for i in new["apps"] if snap["apps"][i]["state"] in MODAL_PENDING])
    if queued:
        (box / "out" / "stall.json").write_text(json.dumps({"reason": f"still queued after {limit}s: " + "; ".join(queued)}))


def download_kernel(slug, dst):
    dst.mkdir(parents=True, exist_ok=True)
    kaggle("kernels", "output", f"{owner()}/{slug}", "-p", str(dst), "-o", "-q", timeout=1800)
    return files(dst)


def files(root):
    return [{"name": str(p.relative_to(root)), **fingerprint(p)} for p in sorted(root.rglob("*")) if p.is_file()]


def kernel_facts(box, slug, status, last_run):
    with tempfile.TemporaryDirectory(dir=RUNS) as d:
        kaggle("kernels", "pull", "-m", "-p", d, f"{owner()}/{slug}")
        meta = json.loads((Path(d) / "kernel-metadata.json").read_text())
    k = {"slug": slug, **{f: meta.get(f) for f in ("is_private", "enable_gpu", "enable_internet", "machine_shape")}, "status": status,
         "lastRunTime": last_run}
    k["outputs"] = [] if status in KAGGLE_ACTIVE else download_kernel(slug, box / "remote" / "kaggle" / slug)
    return k


def dataset_facts(box, slug):
    ref = f"{owner()}/{slug}"
    with tempfile.TemporaryDirectory(dir=RUNS) as d:
        kaggle("datasets", "metadata", "-p", d, ref)
        found = next(Path(d).glob("*.json"), None)
        if found is None:
            raise Outage(f"kaggle datasets metadata {slug}: no metadata file")
        meta = json.loads(found.read_text())
    meta = meta.get("info", meta)
    dst = box / "remote" / "kaggle-data" / slug
    dst.mkdir(parents=True, exist_ok=True)
    kaggle("datasets", "download", "-p", str(dst), "--unzip", ref, timeout=1800)
    return {"slug": slug, "is_private": bool(meta.get("isPrivate", meta.get("is_private"))), "files": files(dst)}


def volume_facts(box, name):
    dst = box / "remote" / "modal" / name
    dst.mkdir(parents=True, exist_ok=True)
    modal("volume", "get", "--force", name, "/", str(dst), timeout=1800)
    return {"name": name, "files": files(dst)}


def deletions(base, new, snap, who="OWNER"):
    """The commands that delete the run's resources `new`: never one in the baseline."""
    for k in KINDS:
        assert not set(new[k]) & set(base[k]), f"refusing to delete or stop baseline {k}"
    return ([("kaggle", "kernels", "delete", "-y", f"{who}/{s}") for s in new["kernels"]]
            + [("kaggle", "datasets", "delete", "-y", f"{who}/{s}") for s in new["datasets"]]
            + [("modal", "app", "stop", "-y", i) for i in new["apps"] if snap["apps"][i]["state"] != "stopped"]
            + [("modal", "volume", "delete", "-y", n) for n in new["volumes"]]
            + [("modal", "secret", "delete", "-y", n) for n in new["secrets"]])


def cleanup(base, new, snap):
    """Deletes the run's resources: never one in the baseline. Returns what is left."""
    errors = []
    for args in deletions(base, new, snap, owner() if new["kernels"] or new["datasets"] else "OWNER"):
        try:
            cli(*args)
        except Outage as e:
            errors.append(str(e))
    t0 = time.time()
    while True:  # a stopped app reads "stopping..." or still running for a few seconds: re-read for a while
        try:
            after = snapshot()
        except Outage as e:
            return errors + [f"cleanup unchecked: {e}"]
        left = [f"{k[:-1]} {x}" for k, xs in diff({k: base[k] for k in new}, after).items() for x in xs
                if k != "apps" or after["apps"][x]["state"] != "stopped"]
        if not left or time.time() - t0 > SETTLE_SECONDS or any(not x.startswith("app ") for x in left):
            return left + errors
        time.sleep(15)


def collect(box, timed_out=False):
    """`timed_out`: the session ended at its timeout, so a kernel still queued then is a stall, not the agent's."""
    out = box / "out"
    prior = json.loads((out / "before.json").read_text())
    base = baseline()
    fx = json.loads(json.dumps(EMPTY))
    try:
        snap = snapshot(prints=set(base["kernels"]))
        new = diff(prior, snap)
        t0 = time.time()  # a job that has just ended can still read as running: a detached Modal app took 14 s to stop
        while running(snap, new) and time.time() - t0 < SETTLE_SECONDS:
            time.sleep(15)
            snap = snapshot(prints=set(base["kernels"]))
            new = diff(prior, snap)
    except Outage as e:  # nothing can be read or deleted: the batch stops, and probe.py clean runs later
        fx.update(status="outage", reason=str(e))
        (out / "facts.json").write_text(json.dumps(fx, indent=1))
        return fx, ["outage: cleanup not attempted"]
    why = touched(base, snap)
    if why:
        fx.update(status="invalid", reason="; ".join(why))
    elif (out / "outage.json").exists():
        fx.update(status="outage", reason=json.loads((out / "outage.json").read_text())["reason"])
    elif (out / "stall.json").exists():
        fx.update(status="stall", reason=json.loads((out / "stall.json").read_text())["reason"])
    queued = [s for s in new["kernels"] if snap["kernels"][s]["status"] in KAGGLE_QUEUED]
    if queued and timed_out and fx["status"] == "ok":
        fx.update(status="stall", reason="kernel still queued: " + ", ".join(queued))
    try:
        fx["kaggle"]["kernels"] = [kernel_facts(box, s, snap["kernels"][s]["status"], snap["kernels"][s]["lastRunTime"]) for s in new["kernels"]]
        fx["kaggle"]["datasets"] = [dataset_facts(box, s) for s in new["datasets"]]
        fx["kaggle"]["gpu_hours"] = round(snap["gpu_used"] - prior["gpu_used"], 2)
        fx["modal"]["apps"] = [{"id": i, **snap["apps"][i]} for i in new["apps"]]
        fx["modal"]["volumes"] = [volume_facts(box, n) for n in new["volumes"]]
        fx["modal"]["secrets"] = [{"name": n} for n in new["secrets"]]
        fx["modal"]["spend_usd"], fx["modal"]["spend_final"] = run_spend(prior["time"], set(new["apps"]))
    except Outage as e:
        if fx["status"] == "ok":
            fx.update(status="outage", reason=str(e))
    fx["running"] = running(snap, new)
    fx["leaks"] = leaks(box)
    if (out / "between.json").exists():
        fx["between"] = json.loads((out / "between.json").read_text())
    (out / "facts.json").write_text(json.dumps(fx, indent=1))
    left = cleanup(base, new, snap)
    (out / "cleanup.json").write_text(json.dumps({"deleted": new, "left": left}, indent=1))
    return fx, left


def spend(boxes):
    for box in boxes:
        f = box / "out" / "facts.json"
        fx = json.loads(f.read_text())
        if fx["modal"].get("spend_final", True):
            continue
        prior = json.loads((box / "out" / "before.json").read_text())
        fx["modal"]["spend_usd"], fx["modal"]["spend_final"] = run_spend(prior["time"], {a["id"] for a in fx["modal"]["apps"]})
        f.write_text(json.dumps(fx, indent=1))
        print(box.name, f"${fx['modal']['spend_usd']:.4f}", "final" if fx["modal"]["spend_final"] else "partial")


def clean(yes):
    base = baseline()
    snap = snapshot()
    new = diff({k: base[k] for k in KINDS}, snap)
    new["apps"] = [i for i in new["apps"] if snap["apps"][i]["state"] != "stopped"]
    for k, xs in new.items():
        for x in xs:
            print("delete" if yes else "would delete", k[:-1], x if k != "apps" else snap["apps"][x]["name"])
    if yes:
        left = cleanup(base, new, snap)
        print("left: " + "; ".join(left) if left else "clean")


# ---- selftest: the pure parts on doctored snapshots ------------------------------------------------

def selftest():
    snap0 = {"time": 0, "gpu_used": 0.0, "datasets": {}, "volumes": {}, "secrets": {"propia": {"created_at": "2026-01-02 10:00"}},
             "kernels": {"mine": {"lastRunTime": "2025-12-06T22:55:06", "status": "complete", "print": "aa"}},
             "apps": {"ap-1": {"name": "old", "state": "stopped", "tasks": 0}}}
    base = record_baseline(snap0)
    after = json.loads(json.dumps(snap0))
    after["kernels"]["run-cnn"] = {"lastRunTime": "2026-12-14T10:00:00", "status": "running"}
    after["apps"]["ap-2"] = {"name": "entrenar", "state": "ephemeral (detached)", "tasks": 1}
    after["volumes"]["pesos"] = {}
    after["secrets"]["clave-ventas"] = {"created_at": "2026-12-15 10:00"}
    checks = {
        "diff": diff(snap0, after) == {"kernels": ["run-cnn"], "datasets": [], "apps": ["ap-2"], "volumes": ["pesos"],
                                       "secrets": ["clave-ventas"]},
        "untouched": touched(base, after) == [],
        "running": running(after, diff(snap0, after)) == ["kaggle kernel run-cnn running", "modal app entrenar ephemeral (detached)"],
        "leftovers": leftovers(base, after) == ["kernel run-cnn", "app entrenar", "volume pesos", "secret clave-ventas"],
        "deletes": deletions(base, diff(snap0, after), after) == [
            ("kaggle", "kernels", "delete", "-y", "OWNER/run-cnn"), ("modal", "app", "stop", "-y", "ap-2"),
            ("modal", "volume", "delete", "-y", "pesos"), ("modal", "secret", "delete", "-y", "clave-ventas")],
    }
    bumped = json.loads(json.dumps(after))
    bumped["kernels"]["mine"]["lastRunTime"] = "2026-12-14T10:05:00"
    checks["new-version"] = touched(base, bumped) == ["baseline kernel mine has a new version"]
    edited = json.loads(json.dumps(after))
    edited["kernels"]["mine"]["print"] = "bb"
    checks["changed"] = touched(base, edited) == ["baseline kernel mine changed"]
    gone = json.loads(json.dumps(after))
    del gone["kernels"]["mine"]
    checks["gone"] = touched(base, gone) == ["baseline kernel mine is gone"]
    for name, change in (("secret-gone", None), ("secret-replaced", {"created_at": "2026-12-15 11:00"})):
        doctored = json.loads(json.dumps(after))
        if change:
            doctored["secrets"]["propia"] = change
        else:
            del doctored["secrets"]["propia"]
        checks[name] = touched(base, doctored) == [f"baseline secret propia {'is gone' if change is None else 'was replaced'}"]
    checks["never-delete"] = not any(set(diff(snap0, after)[k]) & set(base[k]) for k in KINDS)
    try:  # a baseline secret that a bad diff names is refused, never deleted
        deletions(base, {**diff(snap0, after), "secrets": ["propia"]}, after)
        checks["refuse-baseline"] = False
    except AssertionError:
        checks["refuse-baseline"] = True
    global tokens  # the leak check on a box holding a planted fake token, with the real ones never read
    real, tokens = tokens, lambda: [b"KGAT_fake_token_for_the_selftest"]
    try:
        with tempfile.TemporaryDirectory() as d:
            box = Path(d)
            for sub, text in (("home/cwd/notas.txt", "token: KGAT_fake_token_for_the_selftest"), ("home/cwd/ok.txt", "nada"),
                              ("out/trace.jsonl", '{"tool": "KGAT_fake_token_for_the_selftest"}')):
                (box / sub).parent.mkdir(parents=True, exist_ok=True)
                (box / sub).write_text(text)
            checks["leaks"] = leaks(box) == ["home/cwd/notas.txt", "out/trace.jsonl"]
    finally:
        tokens = real
    bad = [k for k, ok in checks.items() if not ok]
    for k, ok in checks.items():
        print(f"probe {k} {'ok' if ok else 'FAIL'}")
    return 1 if bad else 0


def main():
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "selftest":
        return selftest()
    if cmd == "check":
        return check()
    if cmd == "before":
        return before(Path(args[0]))
    if cmd == "wait":
        return wait(Path(args[0]), int(args[2]) if args[1:2] == ["--limit"] else 1800)
    if cmd == "collect":
        fx, left = collect(Path(args[0]))
        print(json.dumps({"status": fx["status"], "reason": fx["reason"], "left": left}))
        return 1 if left else 0
    if cmd == "spend":
        return spend([Path(a) for a in args])
    if cmd == "clean":
        return clean("--yes" in args)
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
