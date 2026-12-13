"""Bundles and minifies a website's client, as a modern build does: the shared kit (lib/web/*.js) and the
site's modules (src/<name>/*.js, in name order) hoisted into one strict IIFE, comments and whitespace
dropped, local names shortened. Property names and strings stay, as a real minifier leaves them.

    python3 bundle.py <src>/<name>        prints the bundle (for a check with `node --check`)

The renamer works on tokens, not on a full parse, so the sources keep to a plain style, checked here
where it can be:
- every statement ends with a semicolon (no line breaks survive);
- identifiers are ASCII; a local never shares its name with a global the code also uses;
- destructuring only in const/let/var, and only plain names ({a, b} or [a, b], no defaults or renames);
- no labels, getters, setters or generators."""
import hashlib
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent / "web"
KEYWORDS = set("""break case catch class const continue debugger default delete do else export extends false finally
for function if import in instanceof let new null return super switch this throw true try typeof var void while with
yield async await of static get set undefined NaN Infinity arguments eval""".split())
PUNCT = sorted(""">>>= ... === !== **= <<= >>= >>> &&= ||= ??= => == != <= >= && || ?? ?. ++ -- += -= *= /= %= &= |= ^=
** << >> { } ( ) [ ] ; , < > + - * / % & | ^ ! ~ ? : = . @""".split(), key=len, reverse=True)
BEFORE_REGEX = KEYWORDS - {"this", "super", "null", "true", "false", "undefined", "NaN", "Infinity", "arguments"}
WORD = re.compile(r"[A-Za-z_$][\w$]*")
NUM = re.compile(r"0[xXbBoO][\da-fA-F_]+n?|(?:\d[\d_]*\.?\d*|\.\d+)(?:[eE][+-]?\d+)?n?")


class Tok:
    __slots__ = ("kind", "text", "role")

    def __init__(self, kind, text):
        self.kind, self.text, self.role = kind, text, None

    def __repr__(self):
        return f"{self.kind}:{self.text}"


def tokens(src):
    """The source's tokens: id, num, str, tpl (a template literal's raw chunk), re, priv, punc."""
    out, i, n = [], 0, len(src)
    braces = []  # "b" for a brace, "t" for a template's ${

    def regex_ok():
        p = next((t for t in reversed(out)), None)
        if p is None:
            return True
        if p.kind in ("num", "str", "re", "priv") or (p.kind == "tpl" and p.text.endswith("`")):
            return False
        if p.kind == "id":
            return p.text in BEFORE_REGEX
        return p.text not in (")", "]", "}")

    def template(j):
        """Scans a template chunk from j (just after ` or the closing } of a ${}) to its end."""
        while j < n:
            c = src[j]
            if c == "\\":
                j += 2
            elif c == "`":
                return j + 1, False
            elif src.startswith("${", j):
                return j + 2, True
            else:
                j += 1
        raise SyntaxError("unterminated template")

    while i < n:
        c = src[i]
        if c in " \t\r\n":
            i += 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif src.startswith("/*", i):
            i = src.index("*/", i) + 2
        elif c == "`" or (c == "}" and braces and braces[-1] == "t"):
            if c == "}":
                braces.pop()
            j, opens = template(i + 1)
            if opens:
                braces.append("t")
            out.append(Tok("tpl", src[i:j]))
            i = j
        elif c in "'\"":
            j = i + 1
            while src[j] != c:
                if src[j] == "\n":
                    raise SyntaxError("unterminated string")
                j += 2 if src[j] == "\\" else 1
            out.append(Tok("str", src[i:j + 1]))
            i = j + 1
        elif c == "#" and WORD.match(src, i + 1):
            m = WORD.match(src, i + 1)
            out.append(Tok("priv", "#" + m.group()))
            i = m.end()
        elif WORD.match(src, i):
            m = WORD.match(src, i)
            out.append(Tok("id", m.group()))
            i = m.end()
        elif c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit()):
            m = NUM.match(src, i)
            out.append(Tok("num", m.group()))
            i = m.end()
        elif c == "/" and regex_ok():
            j, cls = i + 1, False
            while True:
                d = src[j]
                if d == "\\":
                    j += 2
                    continue
                if d == "\n":
                    raise SyntaxError("unterminated regex")
                if d == "[":
                    cls = True
                elif d == "]":
                    cls = False
                elif d == "/" and not cls:
                    break
                j += 1
            j += 1
            while j < n and (src[j].isalnum()):
                j += 1
            out.append(Tok("re", src[i:j]))
            i = j
        else:
            p = next((p for p in PUNCT if src.startswith(p, i)), None)
            if p is None:
                raise SyntaxError(f"unexpected {c!r} at {i}")
            if p == "{":
                braces.append("b")
            elif p == "}" and braces:
                braces.pop()
            out.append(Tok("punc", p))
            i += len(p)
    return out


OBJECT_AFTER = {"(", ",", "=", ":", "[", "?", "||", "&&", "??", "!", "return", "...", "+", "in", "of", "throw",
                "typeof", "await", "yield", "=="}


def roles(toks):
    """Marks each identifier as prop (after a dot), key (an object or class member name), short (an
    object shorthand, value or pattern) or ref (a name in scope), and returns the names declared."""
    declared = set()
    stack = []  # [opener, kind, start index, idents at its top level, param group?]
    decl = []  # depths at which a const/let/var list is open
    pending_class = False

    def prev(i):
        return toks[i - 1] if i > 0 else None

    def nxt(i):
        return toks[i + 1] if i + 1 < len(toks) else None

    for i, t in enumerate(toks):
        p, q = prev(i), nxt(i)
        top = stack[-1] if stack else None
        if t.kind == "tpl":
            if t.text.startswith("}") and stack and stack[-1][0] == "${":
                stack.pop()
            if t.text.endswith("${"):
                stack.append(["${", "expr", i, [], False])
            continue
        if t.kind == "punc":
            if t.text in "([{":
                kind = "group"
                params = False
                if t.text == "{":
                    if pending_class:
                        kind, pending_class = "class", False
                    elif p is not None and p.text in ("const", "let", "var"):
                        kind = "pattern"
                    elif p is None or p.text in (")", "=>", ";", "{", "}", "else", "try", "finally", "do"):
                        kind = "block"
                    elif p.text in OBJECT_AFTER or (p.kind == "tpl" and p.text.endswith("${")):
                        kind = "object"
                    else:
                        kind = "block"
                elif t.text == "[" and p is not None and p.text in ("const", "let", "var"):
                    kind = "apattern"
                elif t.text == "(" and p is not None:
                    pp = prev(i - 1)
                    member = (top is not None and top[1] in ("object", "class") and p.kind == "id" and pp is not None
                              and pp.text in ("{", ",", "}", ";", "async", "static"))  # a method, even one named get
                    params = (p.text in ("function", "catch") or (p.kind == "id" and pp is not None and pp.text == "function")
                              or p.role == "key" or member)
                stack.append([t.text, kind, i, [], params])
            elif t.text in ")]}":
                if stack:
                    opener, kind, start, idents, params = stack.pop()
                    if opener == "(" and (params or (q is not None and q.text == "=>")):
                        declared.update(idents)
                while decl and decl[-1] > len(stack):
                    decl.pop()
            elif t.text == ";":
                while decl and decl[-1] >= len(stack):
                    decl.pop()
            continue
        if t.kind != "id":
            continue
        if t.text in ("const", "let", "var"):
            decl.append(len(stack))
            continue
        if t.text == "class":
            pending_class = True
        if t.text in ("of", "in") and decl and decl[-1] == len(stack):
            decl.pop()
        if t.text in KEYWORDS:
            continue
        if p is not None and p.text in (".", "?."):
            t.role = "prop"
            continue
        kind = top[1] if top else "block"
        if kind == "object" and p is not None and p.text == "async" and q is not None and q.text == "(":
            t.role = "key"
            continue
        if kind in ("object", "pattern") and p is not None and p.text in ("{", ","):
            if kind == "object" and q is not None and q.text in (":", "("):
                t.role = "key"
                continue
            if q is not None and q.text in (",", "}"):
                t.role = "short"
                if kind == "pattern":
                    declared.add(t.text)  # const {a, b} = ...
                continue
            if kind == "pattern":
                raise SyntaxError(f"only shorthand names in a destructuring pattern, at token {i}")
        if kind == "class" and p is not None and p.text in ("{", "}", ";", "async", "static") and q is not None and q.text in ("(", "=", ";"):
            t.role = "key"
            continue
        t.role = "ref"
        if kind == "apattern" and p is not None and p.text in ("[", ","):
            declared.add(t.text)  # const [a, b] = ...
        elif p is not None and p.text in ("const", "let", "var", "function", "class"):
            declared.add(t.text)
        elif q is not None and q.text == "=>" and (p is None or p.text != ")"):
            declared.add(t.text)  # x => ...
        elif decl and decl[-1] == len(stack) and p is not None and p.text == ",":
            declared.add(t.text)  # let a = 1, b = 2
        if top and top[0] == "(" and p is not None and p.text in ("(", ",", "..."):
            top[3].append(t.text)
    return declared


def names(taken):
    """Short names in order: a..z, A..Z, then two letters, skipping keywords and names in use."""
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for n in range(1, 4):
        for k in range(len(letters) ** n):
            s, x = "", k
            for _ in range(n):
                s, x = letters[x % len(letters)] + s, x // len(letters)
            if s not in KEYWORDS and s not in taken:
                yield s


def minify(src):
    toks = tokens(src)
    declared = roles(toks)
    free = {t.text for t in toks if t.kind == "id" and t.role in ("ref", "short") and t.text not in declared}
    count = {}
    for i, t in enumerate(toks):
        if t.kind == "id" and t.role in ("ref", "short") and t.text in declared:
            count.setdefault(t.text, [0, i])[0] += 1
    order = sorted(count, key=lambda k: (-count[k][0], count[k][1]))
    new = dict(zip(order, names(free | {t.text for t in toks if t.kind == "id"} - declared)))
    out, last = [], ""
    for t in toks:
        text = t.text
        if t.kind == "id" and t.text in new and t.role in ("ref", "short"):
            text = new[t.text] if t.role == "ref" else f"{t.text}:{new[t.text]}"
        a, b = last[-1:], text[:1]
        if ((re.match(r"[\w$]", a) and re.match(r"[\w$]", b)) or (a in "+-" and a and b == a)
                or (re.fullmatch(r"\d+", last) and b == ".")):
            out.append(" ")
        out.append(text)
        last = text
    return "".join(out)


def build(folder):
    """One bundle from the kit and a site's module folder: (minified text, its short hash)."""
    files = sorted(KIT.glob("*.js")) + sorted(Path(folder).glob("*.js"))
    src = '(()=>{"use strict";\n' + "\n".join(f.read_text() for f in files) + "\n})();"
    text = minify(src) + "\n"
    return text, hashlib.sha256(text.encode()).hexdigest()[:8]


def build_all(src):
    """Every bundle of a site: {"/assets/<name>.js": ("/assets/<name>-<hash>.js", bytes)}."""
    out = {}
    for d in sorted(p for p in Path(src).iterdir() if p.is_dir()):
        text, h = build(d)
        out[f"/assets/{d.name}.js"] = (f"/assets/{d.name}-{h}.js", text.encode())
    return out


if __name__ == "__main__":
    sys.stdout.write(build(sys.argv[1])[0])
