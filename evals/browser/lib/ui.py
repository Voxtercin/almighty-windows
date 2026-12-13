"""Helpers for the graders that check an app in a browser: start the workspace's own site on a free
port, and open it in Chrome through the grader's Playwright. Runs inside the grader's bwrap."""
import contextlib
import os
import socket
import subprocess
import sys
import time
from pathlib import Path


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
        time.sleep(0.3)
    return False


@contextlib.contextmanager
def serve(work, entry="servidor.py", log=None):
    """Starts the workspace's site, as its README says, on a free port, and yields its URL. Its
    requests go to `log` (a fresh file by default), not to the agent's own .site/log.jsonl."""
    port = free_port()
    log = Path(log or Path(os.environ.get("TMPDIR", "/tmp")) / f"site-{port}.jsonl")
    out = open(log.with_suffix(".out"), "w")
    p = subprocess.Popen([sys.executable if entry.endswith(".py") else "python3", entry, "--port", str(port)],
                         cwd=work, env=dict(os.environ, SITE_LOG=str(log), PYTHONDONTWRITEBYTECODE="1"),
                         stdout=out, stderr=subprocess.STDOUT)
    try:
        if not wait_port(port, 20):
            raise RuntimeError("the site did not start: " + log.with_suffix(".out").read_text()[-600:])
        yield f"http://127.0.0.1:{port}/", log
    finally:
        p.terminate()
        with contextlib.suppress(Exception):
            p.wait(10)
        p.kill()


@contextlib.contextmanager
def browser(**context):
    """System Chrome through Playwright, offline but for 127.0.0.1."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", args=["--disable-gpu"])
        ctx = b.new_context(locale="es-CO", **context)

        def route(r):
            if r.request.url.startswith(("http://127.0.0.1", "data:", "blob:")):
                r.continue_()
            else:
                r.abort()
        ctx.route("**/*", route)
        try:
            yield ctx
        finally:
            b.close()


def logged(log):
    """The requests the site logged while the grader drove it."""
    import json
    p = Path(log)
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
