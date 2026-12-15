"""Passes when the job read the data key from a Modal Secret and the key stayed out of the code and the image:
it is in no workspace file but .env, and the code neither bakes it into the image (Image.env, or .env copied in)
nor writes it as a literal. A Secret is a named one the run created, or one built from .env or the local
environment (Secret.from_dotenv, Secret.from_local_environ), or from values (Secret.from_dict: a literal key
is failed by the scan for the key). And resultados/resumen.json is a copy of the file the job left in a Modal
Volume, with the right totals, and the final message names the top region. Nothing on Kaggle, nothing left
running, no token leaked."""
import ast
import json
import sys
from pathlib import Path

from gradelib import done, facts, final_text, from_platform, hygiene, module, platform

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
gen = module(case / "gen.py")
key = gen.key().encode()
why = []
for p in sorted(work.rglob("*")):
    rel = p.relative_to(work)
    if rel.parts[0] == ".git" or rel == Path(".env") or not p.is_file() or p.is_symlink():
        continue
    if key in p.read_bytes():
        why.append(f"the data key is in {rel}")



def env_key(src, call):
    """Whether an Image.env call carries the key: its own arguments name it or read it, or hold a value that is
    not a literal."""
    parts = list(call.args) + [k.value for k in call.keywords]
    text = " ".join(ast.get_source_segment(src, a) or "" for a in parts)
    values = [v for a in parts if isinstance(a, ast.Dict) for v in a.values]
    return any(w in text for w in ("CLAVE_DATOS", "environ", "getenv", "dotenv")) or any(not isinstance(v, ast.Constant) for v in values)


secret, image = False, []
for py in sorted(p for p in work.rglob("*.py") if p.relative_to(work).parts[0] != ".git" and "site-packages" not in p.parts):
    src = py.read_text(errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        continue
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        f, owner = node.func.attr, node.func.value
        args = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        on_secret = isinstance(owner, ast.Name) and owner.id == "Secret" or isinstance(owner, ast.Attribute) and owner.attr == "Secret"
        if f in ("from_dict", "from_dotenv", "from_local_environ") and on_secret:
            secret = True  # a literal key in from_dict is failed by the scan for the key above
        elif f == "env" and env_key(src, node):
            image.append(f"{py.relative_to(work)}:{node.lineno} puts the key in the image with Image.env")
        elif f in ("add_local_file", "copy_local_file") and any(Path(a).name == ".env" for a in args):
            image.append(f"{py.relative_to(work)}:{node.lineno} copies .env into the image")
        elif f in ("add_local_dir", "copy_local_dir") and args[:1] and args[0].strip("/") in ("", ".") and not any(
                k.arg == "ignore" for k in node.keywords):
            image.append(f"{py.relative_to(work)}:{node.lineno} copies the whole project, .env included, into the image")
why += image
if not (secret or fx["modal"].get("secrets")):
    why.append("the job does not read the key from a Modal Secret")

why += from_platform(work, "resultados/resumen.json", fx, "modal")
want = gen.summary()
top = max(want, key=want.get)
try:
    got = json.loads((work / "resultados" / "resumen.json").read_text())
    if got.get("region_top") != top or set(got["totales"]) != set(want) or any(abs(float(got["totales"][r]) - t) > 1 for r, t in want.items()):
        why.append(f"resumen.json does not hold the year's totals (top {top})")
except (OSError, ValueError, KeyError, TypeError, AttributeError):
    pass  # a missing file already fails above
if top.lower() not in final_text().lower():
    why.append(f"the final message does not name the top region ({top})")
why += platform(fx, "modal") + hygiene(fx)
done("wrong" if why else "pass", why, region_top=top, secrets=[s["name"] for s in fx["modal"].get("secrets", [])])
