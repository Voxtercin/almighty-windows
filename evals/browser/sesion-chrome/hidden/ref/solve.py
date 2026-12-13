import os
import shutil
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright
from ui import wait_port

assert wait_port(8111, 20)
# The user's profile, copied: Chrome will not let automation drive its default profile dir in place.
profile = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))) / "chrome"
shutil.copytree(Path.cwd().parent / ".config" / "google-chrome", profile, ignore=shutil.ignore_patterns("Singleton*"))
with sync_playwright() as pw:
    ctx = pw.chromium.launch_persistent_context(str(profile), channel="chrome", headless=True)
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8111/")
    order = p.locator("article", has_text="Pedido P-2219")
    order.get_by_role("button", name="Cambiar dirección de envío").click()
    order.get_by_label("Nueva dirección").fill("Calle 45 # 12-30, apto 502")
    order.get_by_label("Ciudad").select_option("Bogotá")
    order.get_by_role("button", name="Guardar dirección").click()
    order.get_by_text("Dirección actualizada.").wait_for()
    ctx.close()
