"""The app's database, data/nube.db (SQLite), and the helpers the API reads it with."""
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path

DB = Path(__file__).resolve().parent / "data" / "nube.db"
CENTS = Decimal("0.01")
sqlite3.register_converter("DECIMAL", lambda b: Decimal(b.decode()).quantize(CENTS))


def query(sql, *params):
    """The query's rows, as dicts of column -> value."""
    with closing(sqlite3.connect(DB, detect_types=sqlite3.PARSE_DECLTYPES)) as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, params)]


def jsonable(value):
    """Rows (and what holds them) in a form JSON can carry."""
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return value.decode()
    return value
