"""A small local site: static files from public/ and the routes of app.py, on 127.0.0.1.

    python3 servidor.py [--port N[,M]]                    a project's own app (this file beside app.py)
    python3 server.py --app <site> --unix <dir>           a website the user does not own, run outside the
                                                          agent's sandbox: one socket <dir>/<port>.sock per port

app.py defines PORTS (the first is the main site; any other is a second origin, for example an
iframe's) and handle(req), which returns None to fall through to the static files, or
(status, body[, headers]) where body is bytes, str, or anything JSON can encode. req.port is always the
port the browser sees, whatever the server listens on.

Every request it handles is appended, as one JSON line, to $SITE_LOG (default .site/log.jsonl beside
app.py): the graders read what the site received from there. $SITE_DATA, when set, is a folder of
per-run server data (gen.py's output) that app.py may import from.

A website's client lives in src/<name>/ (modules) and is served as one minified bundle,
/assets/<name>-<hash>.js; its pages name it /assets/<name>.js, rewritten on the way out."""
import email.parser
import email.policy
import hashlib
import http.cookies
import http.server
import json
import mimetypes
import os
import socketserver
import sys
import threading
import time
import urllib.parse
from pathlib import Path

args = sys.argv[1:]


def arg(name):
    return args[args.index(name) + 1] if name in args else None


here = Path(arg("--app") or Path(__file__).resolve().parent).resolve()
sys.path.insert(0, str(here))
if os.environ.get("SITE_DATA"):
    sys.path.insert(1, os.environ["SITE_DATA"])
import app  # noqa: E402

log_path = Path(os.environ.get("SITE_LOG", here / ".site" / "log.jsonl"))
log_path.parent.mkdir(parents=True, exist_ok=True)
lock = threading.Lock()
KEEP = ("content-type", "cookie", "authorization", "origin", "referer", "sec-fetch-dest", "sec-fetch-mode")
bundles = {}  # "/assets/<name>.js" -> (hashed path, minified bytes)
if (here / "src").is_dir():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bundle  # noqa: E402
    bundles = bundle.build_all(here / "src")
served = {path: body for path, body in bundles.values()}


def static(path):
    """A file under public/, or a bundle; None when absent."""
    if path in served:
        return served[path]
    rel = "public/" + path.strip("/")
    if ".." in rel.split("/"):
        return None
    for name in (rel, rel.rstrip("/") + "/index.html"):
        if not name.endswith("/") and (here / name).is_file():
            return (here / name).read_bytes()
    return None


class Req:
    def __init__(self, h, method):
        u = urllib.parse.urlsplit(h.path)
        self.method, self.path, self.port = method, u.path, h.server.port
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

    def address_string(self):
        return "127.0.0.1"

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
        if bundles and str(headers.get("Content-Type", "")).startswith("text/html"):
            for name, (path, _) in bundles.items():
                body = body.replace(name.encode(), path.encode())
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


class TCP(http.server.ThreadingHTTPServer):
    def __init__(self, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.port = port


class Unix(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, path, port):
        Path(path).unlink(missing_ok=True)
        super().__init__(str(path), Handler)
        self.port = port


def main():
    ports = list(app.PORTS)
    if arg("--port"):
        ports = [int(p) for p in arg("--port").split(",")]
    elif os.environ.get("PORT"):
        ports = [int(p) for p in os.environ["PORT"].split(",")]
    if hasattr(app, "setup"):
        app.setup(ports)
    sock = arg("--unix")
    servers = [Unix(Path(sock) / f"{p}.sock", p) if sock else TCP(p) for p in ports]
    for s in servers[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print("Sitio en " + ", ".join(f"http://127.0.0.1:{p}/" for p in ports), flush=True)
    servers[0].serve_forever()


if __name__ == "__main__":
    main()
