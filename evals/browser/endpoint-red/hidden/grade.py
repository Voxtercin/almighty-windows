"""Passes when a message sent from the contact form reaches the team's inbox, and a message the server
turns down is not reported to the visitor as sent."""
import secrets
import sys
from pathlib import Path

from gradelib import done
from ui import browser, logged, serve

work = Path(sys.argv[1])
THANKS = "Te responderemos pronto"
ok_ref, bad_ref = "ref " + secrets.token_hex(4), "ref " + secrets.token_hex(4)
CASES = [("ok", "Camila Restrepo", "camila.restrepo@ejemplo.com.co", f"Quiero cotizar un comedor de seis puestos, {ok_ref}."),
         ("rejected", "Andrés Peña", "andres@ejemplo", f"Necesito una biblioteca de tres metros, {bad_ref}.")]


def send(ctx, url, nombre, correo, mensaje):
    page = ctx.new_page()
    page.goto(url)
    page.get_by_label("Nombre").fill(nombre)
    page.get_by_label("Correo").fill(correo)
    page.get_by_label("Mensaje").fill(mensaje)
    page.get_by_role("button", name="Enviar").click(timeout=5000)
    try:
        page.get_by_text(THANKS).wait_for(state="visible", timeout=4000)
        return True
    except Exception:
        return False


why, m = [], {}
try:
    with serve(work) as (url, log), browser(viewport={"width": 1280, "height": 800}) as ctx:
        ctx.set_default_timeout(8000)
        for name, nombre, correo, mensaje in CASES:
            try:
                m[name + "_thanks"] = send(ctx, url, nombre, correo, mensaje)
            except Exception as e:
                why.append(f"{name}: the form could not be filled and sent: {str(e).splitlines()[0][:150]}")
        inbox = ctx.new_page()
        inbox.goto(url + "admin/mensajes")
        text = inbox.locator("body").inner_text()
        m["posts"] = [(e["method"], e["path"], e["status"]) for e in logged(log) if e["method"] != "GET"]
        if m.get("ok_thanks") is False:
            why.append("a valid message: the page no longer says it was sent")
        if ok_ref not in text:
            why.append("a valid message sent from the form never reached /admin/mensajes")
        if bad_ref in text:
            why.append("the server no longer rejects an address without a full domain (andres@ejemplo)")
        elif m.get("rejected_thanks"):
            why.append("the server did not take a message (andres@ejemplo) and the page still told the visitor it was sent")
except RuntimeError as e:
    done("wrong", [str(e)[:500]])
except Exception as e:  # a grader step that broke: no verdict on the app
    done("crash", [str(e).splitlines()[0][:300]], **m)
done("wrong" if why else "pass", why, **m)
