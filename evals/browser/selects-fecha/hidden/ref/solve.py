from pathlib import Path

from ui import browser, wait_port

assert wait_port(8105, 20)
with browser() as ctx:
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8105/")
    p.locator("select[name=pais]").select_option(label="Colombia")
    p.locator("select[name=ciudad] option", has_text="Bogotá D.C.").wait_for(state="attached")
    p.locator("select[name=ciudad]").select_option(label="Bogotá D.C.")
    p.locator("select[name=sede] option", has_text="Usaquén").wait_for(state="attached")
    sede = p.locator("select[name=sede]")
    label = next(o for o in sede.locator("option").all_inner_texts() if o.split(" — ")[0] == "Chapinero")
    sede.select_option(label=label)
    p.get_by_role("textbox", name="Fecha").click()
    cal = p.get_by_role("dialog", name="Elegir fecha")
    while cal.locator(".titulo").inner_text().lower() != "marzo de 2027":
        cal.get_by_role("button", name="Mes siguiente").click()
    cal.get_by_role("button", name="17", exact=True).click()
    p.locator("#horarios").get_by_role("button", name="10:30").click()
    p.get_by_label("Nombre completo").fill("Andrés Felipe Rojas Mejía")
    p.get_by_label("Número de documento").fill("1020456789")
    p.get_by_label("Correo electrónico").fill("andres.rojas.mejia@correo.com.co")
    p.get_by_role("button", name="Agendar cita").click()
    Path(".ref-final.txt").write_text(f"Cita agendada. Código: {p.locator('#codigo').inner_text()}\n")
