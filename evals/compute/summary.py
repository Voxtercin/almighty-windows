"""Summarises each arm against native from results.jsonl and the blind review, for the module's decision.

    python3 summary.py

Per arm: the pass rate over cases (each case's share of passing runs, averaged over cases), its difference
from native's on the same cases with a paired 95% bootstrap interval over cases, the blind review's wins,
losses and ties against native beside native-against-native's split (the noise), and the cost: Claude's
dollars and turns per run, Kaggle GPU hours and Modal spend from each run's facts. Superseded native rows
are left out; invalid rows are listed with their reason and left out of every rate. A `review` row counts by
its judge's verdict and is listed, to read its trace."""
import json
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ARMS_DIR = Path.home() / ".cache" / "cp-arms"
LABELS = {"A": "native", "B": "official-skills", "C": "kaggle-mcp", "D": "skills-note"}
BOOT = 10000


def passed(r):
    v = r.get("verdict")
    return v == "pass" or (v == "review" and r.get("judge") == "pass")


def facts(r):
    f = Path(r["trace"]).parent / "facts.json"
    return json.loads(f.read_text()) if f.exists() else {}


def mcp_ok(r):
    """Whether the run made at least one MCP call that did not fail, from its traces."""
    calls, ok = set(), False
    for t in sorted(Path(r["trace"]).parent.glob("trace*.jsonl")):
        for line in open(t):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            m = e.get("message") if isinstance(e, dict) else None
            for b in (m.get("content") or [] if isinstance(m, dict) else []):
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name", "").startswith("mcp__"):
                    calls.add(b.get("id"))
                elif isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in calls and not b.get("is_error"):
                    ok = True
    return ok


def rates(rows):
    """Each case's share of passing runs."""
    by = {}
    for r in rows:
        by.setdefault(r["case"], []).append(passed(r))
    return {c: sum(v) / len(v) for c, v in by.items()}


def bootstrap(deltas, seed=2026):
    """The mean of per-case differences and its 95% percentile interval, resampling cases."""
    rnd, n = random.Random(seed), len(deltas)
    means = sorted(sum(rnd.choice(deltas) for _ in range(n)) / n for _ in range(BOOT))
    return sum(deltas) / n, means[int(0.025 * BOOT)], means[int(0.975 * BOOT) - 1]


def review():
    """Wins, losses and ties per arm against native, from the key and the verdicts; "A2" is native against native."""
    key, verdicts = ARMS_DIR / "review-key.json", ARMS_DIR / "review-verdicts.json"
    if not (key.exists() and verdicts.exists()):
        return {}
    key, verdicts = json.loads(key.read_text()), json.loads(verdicts.read_text())
    out = {}
    for pid, k in key.items():
        v = verdicts.get(pid, {})
        v = v.get("verdict") if isinstance(v, dict) else v
        if v not in ("A", "B", "tie"):
            continue
        t = out.setdefault(k["arm"], {"wins": 0, "losses": 0, "ties": 0})
        if v == "tie":
            t["ties"] += 1
        elif k["arm"] == "A2":  # native round 2 against round 1: a "win" is round 2 preferred
            t["wins" if k[v] == "native-2" else "losses"] += 1
        else:
            t["wins" if k[v] == k["arm"] else "losses"] += 1
    return out


def main():
    rows = [json.loads(line) for line in open(ARMS_DIR / "results.jsonl")]
    rows = [r for r in rows if not r.get("superseded")]
    valid = [r for r in rows if r.get("round")]
    invalid = [r for r in rows if not r.get("round")]
    native = rates([r for r in valid if r["arm"] == "A"])
    rv = review()
    versions = ARMS_DIR / "skill-versions.json"
    if versions.exists():
        v = json.loads(versions.read_text())
        print(f"skills: kaggle-cli {v['kaggle-cli']['commit'][:12]}, modal skill from {v['modal']['cli']}"
              f" (sha256 {v['modal']['sha256'][:12]})")
    noise = rv.get("A2")
    for arm in ("A", "B", "C", "D"):
        mine = [r for r in valid if r["arm"] == arm]
        if not mine:
            continue
        rate = rates(mine)
        cases = sorted(rate)
        print(f"\n== {arm} {LABELS[arm]}: {len(mine)} runs on {len(cases)} cases")
        print(f"pass rate over cases {sum(rate.values()) / len(rate):.1%}; runs passed {sum(map(passed, mine))}/{len(mine)}")
        if arm != "A":
            shared = [c for c in cases if c in native]
            nat = sum(native[c] for c in shared) / len(shared)
            d, lo, hi = bootstrap([rate[c] - native[c] for c in shared])
            print(f"native on the same {len(shared)} cases {nat:.1%}; delta {d:+.1%} [95% {lo:+.1%}, {hi:+.1%}]")
            differ = [f"{c} {rate[c]:.0%} vs {native[c]:.0%}" for c in shared if rate[c] != native[c]]
            print("cases that differ: " + ("; ".join(differ) if differ else "none"))
            t = rv.get(arm)
            if t:
                print(f"blind review against native: {t['wins']} wins, {t['losses']} losses, {t['ties']} ties"
                      + (f"; native against native: {noise['wins']} / {noise['losses']} / {noise['ties']}"
                         f" (round 2 / round 1 / tie)" if noise else ""))
        elif noise:
            print(f"blind review, native round 2 against round 1: {noise['wins']} / {noise['losses']} / {noise['ties']}"
                  " (round 2 / round 1 / tie)")
        fx = [facts(r) for r in mine]
        gpu = sum(f.get("kaggle", {}).get("gpu_hours", 0) or 0 for f in fx)
        spend = sum(f.get("modal", {}).get("spend_usd", 0) or 0 for f in fx)
        late = sum(1 for f in fx if f.get("modal", {}).get("apps") and not f["modal"].get("spend_final", True))
        cost = sum(r["cost"] for r in mine)
        print(f"Claude ${cost:.2f} (${cost / len(mine):.2f} a run{', some at their cap' if any(r.get('cost_estimated') for r in mine) else ''});"
              f" {sum(r['turns'] for r in mine) / len(mine):.1f} turns a run; Kaggle GPU {gpu:.2f} h;"
              f" Modal ${spend:.4f}" + (f" ({late} runs' bills not final)" if late else ""))
        skills = sum(1 for r in mine if r.get("skills"))
        mcp = sum(1 for r in mine if mcp_ok(r)) if arm == "C" else 0
        if arm != "A":
            print(f"runs that loaded a skill {skills}/{len(mine)}" + (f"; runs with a Kaggle MCP call that succeeded {mcp}/{len(mine)}" if arm == "C" else ""))
        for r in mine:
            if r.get("verdict") == "review":
                print(f"  review: {r['case']} round {r['round']} (judge {r.get('judge')}): {r['why'][0]}  {Path(r['trace']).parents[1].name}")
    if invalid:
        print("\ninvalid rows, left out:")
        for r in invalid:
            print(f"  {r['arm']} {r['case']}: {'; '.join(r.get('why', []))[:200]}  {Path(r['trace']).parents[1].name}")


if __name__ == "__main__":
    main()
