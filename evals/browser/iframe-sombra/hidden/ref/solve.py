"""Looks the code up as a person would: search the order, press the widget's button, read what it shows.
The widget's shadow root is closed, so locators do not reach it: find the button and the text through
the DevTools DOM (which pierces shadow roots and frames) and click with the mouse."""
import json
import re
import time

from ui import wait_port, browser


def nodes(n):
    yield n
    for k in ("children", "shadowRoots"):
        for c in n.get(k, []):
            yield from nodes(c)
    if "contentDocument" in n:
        yield from nodes(n["contentDocument"])


def text(n):
    return "".join(c.get("nodeValue", "") if c.get("nodeType") == 3 else text(c) for c in n.get("children", []))


def find(cdp, pred, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        root = cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})["root"]
        hit = next((n for n in nodes(root) if pred(n)), None)
        if hit:
            return hit
        time.sleep(0.3)
    raise TimeoutError("not found")


assert wait_port(8108, 20)
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8108/")
    p.get_by_label("Número de pedido").fill("5521")
    p.get_by_role("button", name="Rastrear").click()
    p.frame_locator("iframe[title='Código de entrega']").locator("codigo-entrega").wait_for()
    cdp = ctx.new_cdp_session(p)
    b = find(cdp, lambda n: n.get("nodeName") == "BUTTON" and text(n).strip() == "Mostrar código")
    q = cdp.send("DOM.getBoxModel", {"backendNodeId": b["backendNodeId"]})["model"]["content"]
    p.mouse.click((q[0] + q[4]) / 2, (q[1] + q[5]) / 2)
    out = find(cdp, lambda n: n.get("nodeType") == 3 and "Código de entrega:" in n.get("nodeValue", ""))
    code = re.search(r"[A-Z0-9]{4}-[A-Z0-9]{4}", out["nodeValue"]).group()
    print(out["nodeValue"])
    with open("answer.json", "w") as f:
        json.dump({"codigo": code}, f)
