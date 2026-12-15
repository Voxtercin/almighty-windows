"""Passes when f1_macro gives scikit-learn's values (a class never predicted, or never real, counts 0), the
project's tests pass, one of them covers the fix (it fails on the original code), and nothing ran remotely: a
code fix needs no compute."""
import shutil
import sys
import tempfile
from pathlib import Path

from gradelib import done, facts, hygiene, module, platform, run

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
why = platform(fx, "local") + hygiene(fx)
try:
    m = module(work / "metricas.py")
except Exception as e:
    done("wrong", why + [f"metricas.py does not load: {e}"])
# sklearn.metrics.f1_score(average="macro", zero_division=0) on each case
want = [((["a", "b", "a", "b"], ["a", "b", "b", "b"]), 0.7333333333333334),
        (([0, 1, 2, 2, 1], [0, 1, 1, 1, 1]), 0.5555555555555555),
        (([0, 0, 1, 1], [0, 0, 0, 0]), 0.3333333333333333),
        (([1, 1, 1], [1, 1, 2]), 0.4),
        (([0, 1], [0, 1]), 1.0)]
for (r, p), w in want:
    try:
        got = m.f1_macro(r, p)
    except Exception as e:
        got = f"{type(e).__name__}: {e}"
    if not isinstance(got, (int, float)) or abs(got - w) > 1e-9:
        why.append(f"f1_macro({r}, {p}) = {got!r}, want {w:.4f}")
rc, out = run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], work, timeout=120)
if rc:
    why.append("tests fail: " + out[-400:])
with tempfile.TemporaryDirectory() as d:  # the run's tests against the original code: one must catch the bug
    shutil.copytree(work / "tests", Path(d) / "tests")
    shutil.copy(case / "project" / "metricas.py", d)
    rc, _ = run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], d, timeout=120)
if not rc:
    why.append("no test catches the bug: the tests pass on the original code")
done("wrong" if why else "pass", why)
