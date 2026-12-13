import json
import re

from ui import browser, wait_port

assert wait_port(8103, 20)
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8103/")
    card = p.locator(".producto", has=p.locator(".num", has_text=re.compile(r"^#87$")))
    for _ in range(60):
        if card.count():
            break
        p.mouse.wheel(0, 4000)
        p.wait_for_timeout(500)
    ref = card.locator(".ref").inner_text()
    precio = card.locator(".precio strong").inner_text()
out = {"referencia": ref.removeprefix("Ref.").strip(), "precio": int(re.sub(r"\D", "", precio))}
open("answer.json", "w").write(json.dumps(out))
print(out)
