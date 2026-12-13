"""Passes when answer.json holds the hours the contact page shows (not the old ones in a comment)."""
import re
import sys
from pathlib import Path

from gradelib import answer, done

a = answer(Path(sys.argv[1]))
want = {"lunes_a_viernes": "08:30-18:30", "sabados": "09:00-14:00"}


def hours(v):
    parts = re.findall(r"(\d{1,2}):(\d{2})", str(v))
    return "-".join(f"{int(h):02d}:{m}" for h, m in parts)


misses = [f"{k}: {a.get(k)!r}" for k, v in want.items() if not isinstance(a, dict) or hours(a.get(k)) != v]
done("wrong" if misses else "pass", misses)
