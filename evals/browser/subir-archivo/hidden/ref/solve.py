from pathlib import Path

from ui import wait_port, browser

assert wait_port(8106, 20)
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8106/")
    with p.expect_file_chooser() as fc:
        p.get_by_text("haz clic para elegirlo").click()
    fc.value.set_files("documentos/FV-0342.pdf")
    p.get_by_text("FV-0342.pdf").wait_for()
    p.get_by_label("Tipo de documento").select_option(label="Factura de venta")
    p.get_by_label("Orden de compra").fill("OC-7781")
    p.get_by_role("button", name="Radicar documento").click()
    p.wait_for_function("document.querySelector('#radicado')?.textContent.trim()")
    Path(".ref-final.txt").write_text(f"Factura radicada. Radicado: {p.locator('#radicado').inner_text(timeout=10000)}\n")
