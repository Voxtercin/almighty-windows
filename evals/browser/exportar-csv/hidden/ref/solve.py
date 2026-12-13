from pathlib import Path

from ui import wait_port, browser

assert wait_port(8107, 20)
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8107/")
    p.get_by_text("150 ventas").wait_for()
    p.get_by_label("Región").select_option(label="Andina")
    p.get_by_text("70 ventas").wait_for()
    with p.expect_download() as d:
        p.get_by_role("button", name="Exportar CSV").click()
    Path("reportes").mkdir(exist_ok=True)
    d.value.save_as("reportes/ventas-andina.csv")
    print(d.value.suggested_filename)
