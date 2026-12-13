import json
import re

from ui import browser, wait_port


def pesos(s):
    """'$ 1.234.567,89' as a number."""
    return float(re.sub(r"[^\d,]", "", s).replace(",", "."))


assert wait_port(8104, 20)
cents = 0
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8104/")
    before = p.locator(".info").inner_text()
    p.get_by_label("Mes").select_option(label="Noviembre 2026")
    p.wait_for_function("t => document.querySelector('.info').innerText !== t", arg=before)
    pages = int(re.search(r"de (\d+)", p.locator(".info").inner_text()).group(1))
    for page in range(1, pages + 1):
        if page > 1:
            p.locator("#paginas").get_by_role("button", name=str(page), exact=True).click()
            p.get_by_text(f"Página {page} de {pages}").wait_for()
        for row in p.locator("#filas tr").all():
            cells = row.locator("td").all_inner_texts()
            if cells[3].strip() == "Aprobado":
                cents += round(pesos(cells[4]) * 100)
out = {"total": cents / 100}
open("answer.json", "w").write(json.dumps(out))
print(out)
