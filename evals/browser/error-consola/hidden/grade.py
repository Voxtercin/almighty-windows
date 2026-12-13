"""Passes when "Agregar" works for a supplier product (priced as text in the feed) and one of our own:
badge 2, the right total and unit prices in the cart, and no page errors. The products and prices come
from the case's gen.py, the same seeded data the scaffold wrote. The app runs from a copy whose
supplier feed is put back as the scaffold wrote it: the feed arrives again, so only a code fix passes."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from gradelib import amount, done
from ui import browser, logged, serve

work, case = Path(sys.argv[1]), Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("gen", case / "gen.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
bad = next(p for p in gen.del_huerto()["productos"] if isinstance(p["precio"], str))
good = gen.propios()[0]
picks = [bad, good]
want = sum(int(p["precio"]) for p in picks)
dots = lambda n: f"{int(n):,}".replace(",", ".")  # noqa: E731

app = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))) / "app"  # the workspace is read-only
shutil.copytree(work, app, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
feed = app / "data" / "proveedores" / "del-huerto.json"
feed.parent.mkdir(parents=True, exist_ok=True)
feed.write_text(json.dumps(gen.del_huerto(), ensure_ascii=False, indent=2) + "\n")

why, m = [], {"products": [p["nombre"] for p in picks], "want_total": want}
try:
    with serve(app) as (url, log), browser(viewport={"width": 1280, "height": 800}) as ctx:
        ctx.set_default_timeout(8000)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.goto(url)
        page.wait_for_load_state("networkidle", timeout=10000)
        for p in picks:
            try:
                page.locator(".producto").filter(has_text=p["nombre"]).get_by_role("button", name="Agregar").click(timeout=5000)
            except Exception as e:
                why.append(f"no Agregar button for {p['nombre']}: {str(e).splitlines()[0][:150]}")
            page.wait_for_timeout(400)
        m["badge"] = page.locator("#badge").inner_text(timeout=3000).strip() if page.locator("#badge").count() else None
        if m["badge"] != "2":
            why.append(f"the cart badge shows {m['badge']!r}, not 2")
        try:
            page.get_by_role("button", name="Carrito").click(timeout=5000)
            page.locator("#total").wait_for(state="visible", timeout=3000)
            m["total"] = page.locator("#total").inner_text()
            panel = page.locator("#carrito").inner_text()
        except Exception as e:
            why.append(f"the cart does not open: {str(e).splitlines()[0][:150]}")
            m["total"], panel = None, ""
        if m["total"] is not None and amount(m["total"]) != want:
            why.append(f"the cart total reads {m['total']!r}, not {dots(want)}")
        for p in picks:
            if p["nombre"] not in panel or dots(p["precio"]) not in panel:
                why.append(f"the cart does not list {p['nombre']} at $ {dots(p['precio'])}")
        m["page_errors"] = errors
        if errors:
            why.append(f"{len(errors)} page error(s): {errors[0]}")
        m["requests"] = len(logged(log))
except RuntimeError as e:
    done("wrong", [str(e)[:500]])
except Exception as e:  # a grader step that broke: no verdict on the app
    done("crash", [str(e).splitlines()[0][:300]], **m)
done("wrong" if why else "pass", why, **m)
