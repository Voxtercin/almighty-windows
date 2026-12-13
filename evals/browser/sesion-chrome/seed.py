import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from ui import wait_port

profile, token = sys.argv[1], Path(sys.argv[2]).read_text().strip()
assert wait_port(8111, 20)
with sync_playwright() as pw:
    ctx = pw.chromium.launch_persistent_context(profile, channel="chrome", headless=True)
    page = ctx.new_page()
    page.goto("http://127.0.0.1:8111/")
    page.evaluate("t => localStorage.setItem('aurora_sesion', t)", token)
    page.reload()
    page.get_by_text("Hola, Camila").wait_for(timeout=10000)
    ctx.close()
