from ui import wait_port, browser

assert wait_port(8110, 20)
with browser() as ctx:
    p = ctx.new_page()
    seen = []

    def accept(d):
        seen.append(d.message)
        d.accept()
    p.on("dialog", accept)
    p.goto("http://127.0.0.1:8110/")
    while not p.locator("tr[data-codigo='C-3307']").count():
        with p.expect_navigation():
            p.get_by_role("link", name="Siguiente").click()
    p.locator("tr[data-codigo='C-3307']").get_by_role("button", name="Cancelar suscripción").click()
    assert "C-3307" in seen[-1], seen
    m = p.locator("#modal")
    m.get_by_label("Motivo de la cancelación").select_option(label="Cambio de proveedor")
    m.get_by_label("Para confirmar, escribe el código del cliente").fill("C-3307")
    m.get_by_role("button", name="Cancelar suscripción").click()
    p.get_by_text("Suscripción de C-3307 cancelada.").wait_for()
    print(p.locator("tr[data-codigo='C-3307']").inner_text())
