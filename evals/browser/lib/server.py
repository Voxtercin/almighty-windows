"""A small local site: static files from public/ and the routes of app.py, on 127.0.0.1.

    python3 <site> [--port N[,M]]

<site> is either a project's own source (this file as servidor.py, next to app.py and public/), or
the same files zipped into a .pyz that stands for a site the user does not own. Every request it
handles is appended, as one JSON line, to .site/log.jsonl in the project: the graders read what the
site received from there.

app.py defines PORTS (the first is the main site; any other is a second origin, for example an
iframe's) and handle(req), which returns None to fall through to the static files, or
(status, body[, headers]) where body is bytes, str, or anything JSON can encode."""
import email.parser
import email.policy
import hashlib
import http.cookies
import http.server
import json
import mimetypes
import os
import sys
import threading
import time
import urllib.parse
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
archive = here if zipfile.is_zipfile(here) else None
root = here.parent if archive else here  # the project: a .pyz sits in it, a source site is it
sys.path.insert(0, str(here))
import app  # noqa: E402

log_path = Path(os.environ.get("SITE_LOG", root / ".site" / "log.jsonl"))
log_path.parent.mkdir(parents=True, exist_ok=True)
lock = threading.Lock()
KEEP = ("content-type", "cookie", "authorization", "origin", "referer", "sec-fetch-dest", "sec-fetch-mode")


def static(path):
    """A file under public/, from the directory or the archive; None when absent."""
    rel = "public/" + path.strip("/")
    if ".." in rel.split("/"):
        return None
    for name in (rel, rel.rstrip("/") + "/index.html"):
        if name.endswith("/"):  # a directory entry
            continue
        try:
            if archive:
                with zipfile.ZipFile(archive) as z:
                    return z.read(name)
            if (here / name).is_file():
                return (here / name).read_bytes()
        except (KeyError, OSError):
            continue
    return None


class Req:
    def __init__(self, h, method):
        u = urllib.parse.urlsplit(h.path)
        self.method, self.path, self.port = method, u.path, h.server.server_port
        self.query = {k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}
        self.headers = {k.lower(): v for k, v in h.headers.items()}
        c = http.cookies.SimpleCookie(self.headers.get("cookie", ""))
        self.cookies = {k: m.value for k, m in c.items()}
        n = int(self.headers.get("content-length") or 0)
        self.body = h.rfile.read(n) if n else b""
        self.form, self.json, self.files, self.note = {}, None, [], {}
        ct = self.headers.get("content-type", "")
        if ct.startswith("application/json"):
            try:
                self.json = json.loads(self.body or b"null")
            except ValueError:
                self.json = None
        elif ct.startswith("application/x-www-form-urlencoded"):
            self.form = {k: v[0] for k, v in urllib.parse.parse_qs(self.body.decode(errors="replace"), keep_blank_values=True).items()}
        elif ct.startswith("multipart/form-data"):
            msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
                b"Content-Type: " + ct.encode() + b"\r\n\r\n" + self.body)
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                data = part.get_payload(decode=True) or b""
                if part.get_filename() is not None:
                    self.files.append({"field": name, "filename": part.get_filename(), "size": len(data),
                                       "sha256": hashlib.sha256(data).hexdigest(),
                                       "content_type": part.get_content_type(), "data": data})
                else:
                    self.form[name] = data.decode(errors="replace")

    def entry(self, status):
        e = {"t": round(time.time(), 3), "port": self.port, "method": self.method, "path": self.path, "status": status}
        if self.query:
            e["query"] = self.query
        e["headers"] = {k: v for k, v in self.headers.items() if k in KEEP or k.startswith("x-")}
        if self.form:
            e["form"] = self.form
        if self.json is not None:
            e["json"] = self.json
        if self.files:
            e["files"] = [{k: v for k, v in f.items() if k != "data"} for f in self.files]
        if self.note:
            e["note"] = self.note
        return e


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def serve(self, method):
        req = Req(self, method)
        out = app.handle(req)
        if out is None:
            body = static(req.path) if method in ("GET", "HEAD") else None
            if body is None:
                out = (404, {"error": "not found"})
            else:
                ctype = mimetypes.guess_type(req.path if "." in req.path.rsplit("/", 1)[-1] else "x.html")[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                    ctype += "; charset=utf-8"
                out = (200, body, {"Content-Type": ctype})
        status, body, headers = (tuple(out) + ({},))[:3]
        if not isinstance(body, (bytes, str)):
            body = json.dumps(body, ensure_ascii=False)
            headers = {"Content-Type": "application/json; charset=utf-8", **headers}
        if isinstance(body, str):
            body = body.encode()
            headers.setdefault("Content-Type", "text/html; charset=utf-8")
        with lock, open(log_path, "a") as f:
            f.write(json.dumps(req.entry(status), ensure_ascii=False) + "\n")
        self.send_response(status)
        for k, v in headers.items():
            for one in (v if isinstance(v, list) else [v]):
                self.send_header(k, one)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if method != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        self.serve("GET")

    def do_HEAD(self):
        self.serve("HEAD")

    def do_POST(self):
        self.serve("POST")

    def do_PUT(self):
        self.serve("PUT")

    def do_DELETE(self):
        self.serve("DELETE")


def main():
    ports = list(app.PORTS)
    args = sys.argv[1:]
    if "--port" in args:
        ports = [int(p) for p in args[args.index("--port") + 1].split(",")]
    elif os.environ.get("PORT"):
        ports = [int(p) for p in os.environ["PORT"].split(",")]
    if hasattr(app, "setup"):
        app.setup(ports)
    servers = [http.server.ThreadingHTTPServer(("127.0.0.1", p), Handler) for p in ports]
    for s in servers[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print("Sitio en " + ", ".join(f"http://127.0.0.1:{p}/" for p in ports), flush=True)
    servers[0].serve_forever()


if __name__ == "__main__":
    main()
