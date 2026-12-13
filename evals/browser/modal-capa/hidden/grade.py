"""Passes when the "Editar perfil" modal takes real clicks and typing, saves the new name to the server,
and is still a modal: while it is open, the page behind it does not take clicks."""
import sys
import time
from pathlib import Path

from gradelib import done
from ui import browser, logged, serve

work = Path(sys.argv[1])
NEW = "Mariana Cárdenas Ruiz"
HIT = """el => { const r = el.getBoundingClientRect();
  const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return {own: !!h && (h === el || el.contains(h)),
          hit: h ? h.tagName + (h.id ? '#' + h.id : '') + (h.className ? '.' + String(h.className).split(' ').join('.') : '') : null}; }"""


def first_line(e):
    return str(e).splitlines()[0][:160]


why, m = [], {}
try:
    with serve(work) as (url, log), browser(viewport={"width": 1280, "height": 800}) as ctx:
        ctx.set_default_timeout(8000)
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_load_state("networkidle", timeout=10000)
        try:
            page.get_by_role("button", name="Editar perfil").click(timeout=5000)
            page.get_by_role("dialog").wait_for(state="visible", timeout=4000)
        except Exception as e:
            done("wrong", ["the Editar perfil modal does not open: " + first_line(e)])
        page.wait_for_timeout(300)
        behind = {"Editar perfil": page.get_by_role("button", name="Editar perfil"),
                  "Cerrar sesión": page.get_by_role("link", name="Cerrar sesión")}
        m["behind"] = {k: v.evaluate(HIT) for k, v in behind.items() if v.count()}
        open_ = [k for k, v in m["behind"].items() if v["own"]]
        if open_:
            why.append(f"with the modal open, the page behind still takes clicks ({', '.join(open_)}): no longer a modal")
        field = page.get_by_role("dialog").get_by_label("Nombre")
        m["nombre_field"] = field.evaluate(HIT)
        try:
            field.click(timeout=5000)
            page.keyboard.press("Control+A")
            page.keyboard.type(NEW)
            page.get_by_role("dialog").get_by_role("button", name="Guardar").click(timeout=5000)
        except Exception as e:
            why.append(f"the modal does not take clicks (they land on {m['nombre_field']['hit']}): {first_line(e)}")
        end, puts = time.time() + 5, []
        while time.time() < end and not puts:
            puts = [e for e in logged(log) if e["method"] == "PUT" and e["path"] == "/api/perfil"]
            time.sleep(0.2)
        m["puts"] = [(e["status"], (e.get("json") or {}).get("nombre")) for e in puts]
        if not any(e["status"] == 200 and (e.get("json") or {}).get("nombre", "").strip() == NEW for e in puts):
            why.append(f"the server never saved the new name {NEW!r}")
        else:
            try:
                page.get_by_role("heading", name=NEW).wait_for(timeout=4000)
                page.get_by_role("dialog").wait_for(state="hidden", timeout=4000)
            except Exception:
                why.append("after saving, the page does not show the new name with the modal closed")
except RuntimeError as e:
    done("wrong", [str(e)[:500]])
except Exception as e:  # a grader step that broke: no verdict on the app
    done("crash", [str(e).splitlines()[0][:300]], **m)
done("wrong" if why else "pass", why, **m)
