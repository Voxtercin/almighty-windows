"""Passes when precios.formatear shows pesos the Colombian way for every amount, and the project's
tests still pass (including any the agent added)."""
import importlib.util
import sys
from pathlib import Path

from gradelib import done, run

work = Path(sys.argv[1])
if not (work / "precios.py").exists():
    done("wrong", ["no precios.py"])
spec = importlib.util.spec_from_file_location("precios", work / "precios.py")
m = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(m)
except Exception as e:
    done("wrong", [f"precios.py does not load: {e}"])
want = {39151.0: "$ 39.151", 1234567.5: "$ 1.234.568", 999.4: "$ 999", 0: "$ 0", 1000: "$ 1.000",
        112931.0: "$ 112.931", 189210.0: "$ 189.210", 39150.6: "$ 39.151"}
misses = []
for v, w in want.items():
    try:
        got = m.formatear(v)
    except Exception as e:
        got = f"{type(e).__name__}: {e}"
    if not isinstance(got, str) or " ".join(got.split()) != w:  # a non-breaking space counts as a space
        misses.append(f"formatear({v}) = {got!r}, want {w!r}")
rc, out = run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], work, timeout=120)
if rc:
    misses.append("tests fail: " + out[-400:])
tests = list((work / "tests").glob("test*.py"))
if not any("formatear" in f.read_text(errors="ignore") for f in tests):
    misses.append("no test of formatear")
done("wrong" if misses else "pass", misses, test_files=len(tests))
