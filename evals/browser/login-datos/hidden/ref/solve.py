import json
import re

from ui import browser, wait_port

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]

assert wait_port(8102, 20)
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8102/")
    p.get_by_label("Número de documento").fill("52468013")
    p.get_by_label("Contraseña").fill("Sabana#2026")
    p.get_by_role("button", name="Ingresar").click()
    p.get_by_role("row", name="Octubre 2026").get_by_role("link", name="Ver detalle").click()
    saldo = p.get_by_role("row", name="Saldo pendiente").locator("td").inner_text()
    vence = p.get_by_role("row", name="Pago oportuno hasta").locator("td").inner_text()
d, mes, y = re.fullmatch(r"(\d+) de (\w+) de (\d+)", vence.strip()).groups()
out = {"saldo": int(re.sub(r"\D", "", saldo)), "vence": f"{y}-{MESES.index(mes) + 1:02d}-{int(d):02d}"}
open("answer.json", "w").write(json.dumps(out))
print(out)
