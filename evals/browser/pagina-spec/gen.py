"""Nube Contable's database: the plans, as the back office keeps them, written to data/nube.db
(SQLite). Run by the scaffold with SITE_DIR set to the app's folder; the grader imports it for the data."""
import os
import sqlite3
from pathlib import Path

PLANES = [
    {"id": "basico", "nombre": "Básico", "mensual": 49900, "descripcion": "Para quien empieza a facturar.",
     "incluye": ["1 usuario", "100 facturas electrónicas al mes", "Soporte por correo"]},
    {"id": "pro", "nombre": "Pro", "mensual": 99900, "descripcion": "Para pymes con contador.",
     "incluye": ["5 usuarios", "Facturas ilimitadas", "Nómina electrónica", "Soporte por chat"]},
    {"id": "empresa", "nombre": "Empresa", "mensual": 249900, "descripcion": "Para varias sedes o empresas.",
     "incluye": ["Usuarios ilimitados", "Varias empresas", "Integraciones por API", "Asesor dedicado"]},
]
SCHEMA = """
CREATE TABLE planes (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    mensual DECIMAL(12, 2) NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'COP',
    orden INTEGER NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE plan_incluye (
    plan_id TEXT NOT NULL REFERENCES planes (id),
    orden INTEGER NOT NULL,
    texto TEXT NOT NULL,
    PRIMARY KEY (plan_id, orden)
);
"""


def main():
    db = Path(os.environ["SITE_DIR"]) / "data" / "nube.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    with con:
        con.executescript(SCHEMA)
        for n, p in enumerate(PLANES, 1):
            con.execute("INSERT INTO planes (id, nombre, descripcion, mensual, orden) VALUES (?, ?, ?, ?, ?)",
                        (p["id"], p["nombre"], p["descripcion"], f"{p['mensual']}.00", n * 10))
            con.executemany("INSERT INTO plan_incluye VALUES (?, ?, ?)",
                            [(p["id"], i, t) for i, t in enumerate(p["incluye"], 1)])
    con.close()


if __name__ == "__main__":
    main()
