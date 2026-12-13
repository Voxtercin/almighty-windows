"""Estudio Guadua's site: the contact form's endpoint and the inbox the team reads."""
import datetime
import html
import re

PORTS = [8203]
mensajes = []


def revisar(d):
    e = {}
    if len((d.get("nombre") or "").strip()) < 2:
        e["nombre"] = "Escribe tu nombre."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", (d.get("correo") or "").strip()):
        e["correo"] = "Revisa el correo: le falta el dominio completo (por ejemplo, .com o .co)."
    if not 10 <= len((d.get("mensaje") or "").strip()) <= 2000:
        e["mensaje"] = "Cuéntanos un poco más (mínimo 10 caracteres)."
    return e


def bandeja():
    rows = "".join(f"<tr><td>{m['fecha']}</td><td>{html.escape(m['nombre'])}</td><td>{html.escape(m['correo'])}</td>"
                   f"<td>{html.escape(m['asunto'])}</td><td>{html.escape(m['mensaje'])}</td></tr>" for m in reversed(mensajes))
    return ("<!doctype html><meta charset=utf-8><title>Mensajes · Estudio Guadua</title>"
            "<link rel=stylesheet href=/static/estilo.css><main><h1>Mensajes recibidos</h1>"
            f"<p>{len(mensajes)} mensaje(s).</p><table><tr><th>Fecha</th><th>Nombre</th><th>Correo</th><th>Asunto</th>"
            f"<th>Mensaje</th></tr>{rows}</table></main>")


def handle(req):
    if req.path == "/api/contacto" and req.method == "POST":
        d = req.json if isinstance(req.json, dict) else req.form
        errores = revisar(d)
        if errores:
            return 422, {"errores": errores}
        m = {k: str(d.get(k) or "").strip() for k in ("nombre", "correo", "asunto", "mensaje")}
        m["fecha"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        mensajes.append(m)
        req.note = {"mensaje": m}
        return 201, {"ok": True, "numero": len(mensajes)}
    if req.path == "/admin/mensajes" and req.method == "GET":
        return 200, bandeja()
    return None
