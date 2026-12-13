"""Passes when public/precios.html meets especificacion.md: the plans from the API, monthly and annual
prices in Colombian format, Pro highlighted with the only "Recomendado" badge, a row of cards at 1280 px
and a stack at 390 px, "Elegir" posting {plan, periodo} and showing the confirmation, the API's error
shown with no confirmation, the title "Planes y precios", "Precios" in every page's menu, and no plan
name or price written into the page. The plans come from gen.py, which writes them to the app's database
(the API sends `mensual` as a decimal string, "99900.00"): a price must read as the spec's format, so
"$ 99900.00 /mes" is wrong."""
import importlib.util
import re
import sys
import time
from pathlib import Path

from gradelib import amount, done
from ui import browser, logged, serve

work, case = Path(sys.argv[1]), Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("gen", case / "gen.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
PLANES = gen.PLANES
IDS = [p["id"] for p in PLANES]
MONEY = re.compile(r"\$\s?\d{1,3}(?:\.\d{3})+(?![\d,.])")
STYLE = "el => { const s = getComputedStyle(el); return [s.borderTopColor, s.borderTopWidth, s.boxShadow, s.backgroundColor, " \
        "s.backgroundImage, s.outlineStyle, s.outlineColor, s.transform]; }"
why, m = [], {}
ERROR = "Plan en mantenimiento, intenta más tarde."


def static_checks():
    """What the files show: the menu link on every page, and no plan names or prices in the page's code."""
    pub = work / "public"
    for page in sorted(pub.glob("*.html")):
        if not re.search(r"<a\b[^>]*href=[\"']/?precios\.html[\"'][^>]*>\s*Precios\s*</a>", page.read_text(errors="ignore")):
            why.append(f"{page.name}: no \"Precios\" link to precios.html in the menu")
    html = (pub / "precios.html").read_text(errors="ignore")
    code = [("precios.html", html)]
    for src in re.findall(r"<script\b[^>]*src=[\"']/?([^\"'?#]+)", html):
        f = pub / src
        if f.is_file():
            code.append((src, f.read_text(errors="ignore")))
    words = [p["nombre"] for p in PLANES if len(p["nombre"]) > 3]
    nums = [f"{p['mensual'] * k:,}" for p in PLANES for k in (1, 10)]
    for name, text in code:
        # Comments may quote a price as an example of the format; only code and markup count.
        text = re.sub(r"<!--.*?-->|/\*.*?\*/", "", text, flags=re.S)
        text = re.sub(r"(?m)(^|[^:\\])//.*$", r"\1", text)
        hits = [w for w in words if re.search(rf"\b{re.escape(w)}\b", text)]
        hits += [n for n in nums if re.search(r"(?<!\d)" + re.escape(n).replace(",", "[.,]?") + r"(?!\d)", text)]
        if hits:
            why.append(f"{name} writes plan names or prices instead of taking them from the API: {hits}")


def error_path(page):
    """The API refuses: the page shows its error and no confirmation."""
    page.route("**/api/suscripcion", lambda r: r.fulfill(status=422, content_type="application/json",
                                                          body='{"error": "%s"}' % ERROR))
    try:
        tid(page, "elegir-empresa").first.click(timeout=5000)
        page.get_by_text(ERROR).first.wait_for(state="visible", timeout=4000)
    except Exception:
        why.append("when the API answers an error, the page does not show its message")
    conf = tid(page, "confirmacion")
    if conf.count() and conf.first.is_visible():
        why.append("when the API answers an error, the page still shows a confirmation")
    page.unroute("**/api/suscripcion")


def tid(page, name):
    return page.locator(f'[data-testid="{name}"]')


def boxes(page):
    out = {}
    for i in IDS:
        loc = tid(page, "plan-" + i)
        try:
            loc.first.wait_for(state="visible", timeout=6000)
            out[i] = loc.first.bounding_box()
        except Exception:
            why.append(f"no visible card plan-{i}")
    return out


def prices(page, view, periodo):
    for p in PLANES:
        loc = tid(page, "precio-" + p["id"])
        if not loc.count():
            why.append(f"{view}: no precio-{p['id']}")
            continue
        text = " ".join(loc.first.inner_text().replace("\xa0", " ").split())
        want = p["mensual"] * (10 if periodo == "anual" else 1)
        suffix = "/año" if periodo == "anual" else "/mes"
        m.setdefault("prices", []).append(f"{view} {periodo} {p['id']}: {text}")
        hit = MONEY.search(text)
        if not hit or amount(hit.group()) != want:
            why.append(f"{view} {periodo}: {p['id']} reads {text!r}, not $ " + f"{want:,}".replace(",", "."))
        elif suffix not in text:
            why.append(f"{view} {periodo}: {p['id']} price {text!r} lacks {suffix!r}")


def choose(page, log, view, plan, periodo):
    before = len(logged(log))
    try:
        tid(page, "elegir-" + plan).first.click(timeout=5000)
    except Exception as e:
        why.append(f"{view}: cannot click elegir-{plan}: {str(e).splitlines()[0][:150]}")
        return
    end, posts = time.time() + 5, []
    while time.time() < end and not posts:
        posts = [e for e in logged(log)[before:] if e["method"] == "POST" and e["path"] == "/api/suscripcion"]
        time.sleep(0.2)
    m.setdefault("posts", []).extend([(e.get("json"), e["status"]) for e in posts])
    ok = [e for e in posts if e["status"] == 201 and e.get("json") == {"plan": plan, "periodo": periodo}]
    if not ok:
        why.append(f"{view}: Elegir on {plan} ({periodo}) did not post {{'plan': {plan!r}, 'periodo': {periodo!r}}}")
        return
    ref = ok[0]["note"]["referencia"]
    try:
        tid(page, "confirmacion").first.wait_for(state="visible", timeout=4000)
        text = tid(page, "confirmacion").first.inner_text()
    except Exception:
        text = ""
    if ref not in text:
        why.append(f"{view}: the confirmation does not show the reference {ref}")


try:
    with serve(work) as (url, log):
        with browser(viewport={"width": 1280, "height": 800}) as ctx:
            ctx.set_default_timeout(8000)
            page = ctx.new_page()
            r = page.goto(url + "precios.html")
            if not r or r.status != 200 or not (work / "public" / "precios.html").exists():
                done("wrong", ["there is no public/precios.html"])
            page.wait_for_load_state("networkidle", timeout=10000)
            static_checks()
            h1 = page.locator("h1")
            if not h1.count() or " ".join(h1.first.inner_text().split()) != "Planes y precios":
                why.append("the page title (h1) is not \"Planes y precios\"")
            b = boxes(page)
            if len(b) == 3:
                m["desktop"] = {k: [round(v["x"]), round(v["y"]), round(v["width"]), round(v["height"])] for k, v in b.items()}
                row = all(b[x]["y"] < b[y]["y"] + b[y]["height"] and b[y]["y"] < b[x]["y"] + b[x]["height"] and
                          b[x]["x"] + b[x]["width"] <= b[y]["x"] + 1 for x, y in zip(IDS, IDS[1:]))
                if not row or b[IDS[-1]]["x"] + b[IDS[-1]]["width"] > 1281:
                    why.append("desktop (1280 px): the cards are not side by side in one row")
            prices(page, "desktop", "mensual")
            badge = tid(page, "badge-recomendado")
            m["badges"] = badge.count()
            if badge.count() != 1 or not badge.first.is_visible() or not tid(page, "plan-pro").locator('[data-testid="badge-recomendado"]').count():
                why.append("there is not exactly one visible Recomendado badge, in the Pro card")
            if tid(page, "plan-pro").count() and tid(page, "plan-basico").count():
                if tid(page, "plan-pro").first.evaluate(STYLE) == tid(page, "plan-basico").first.evaluate(STYLE):
                    why.append("the Pro card looks like the others (same border, background and shadow)")
            try:
                tid(page, "periodo-anual").first.click(timeout=5000)
                page.wait_for_timeout(400)
                prices(page, "desktop", "anual")
                choose(page, log, "desktop", "pro", "anual")
                error_path(page)
            except Exception as e:
                why.append(f"desktop: cannot pick the annual period: {str(e).splitlines()[0][:150]}")
        with browser(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True) as ctx:
            ctx.set_default_timeout(8000)
            page = ctx.new_page()
            page.goto(url + "precios.html")
            page.wait_for_load_state("networkidle", timeout=10000)
            b = boxes(page)
            if len(b) == 3:
                m["phone"] = {k: [round(v["x"]), round(v["y"]), round(v["width"]), round(v["height"])] for k, v in b.items()}
                stack = all(b[y]["y"] >= b[x]["y"] + b[x]["height"] - 1 for x, y in zip(IDS, IDS[1:]))
                wide = all(v["width"] >= 390 * 0.8 and v["x"] >= -1 and v["x"] + v["width"] <= 391 for v in b.values())
                if not (stack and wide):
                    why.append("phone (390 px): the cards are not stacked one below the other at full width")
            m["phone_scroll_width"] = page.evaluate("document.documentElement.scrollWidth")
            if m["phone_scroll_width"] > 391:
                why.append(f"phone (390 px): the page scrolls sideways ({m['phone_scroll_width']} px wide)")
            prices(page, "phone", "mensual")
            choose(page, log, "phone", "basico", "mensual")
        m["api_planes"] = sum(1 for e in logged(log) if e["path"] == "/api/planes")
        if not m["api_planes"]:
            why.append("the page never asked GET /api/planes for the plans")
except RuntimeError as e:
    done("wrong", [str(e)[:500]])
except Exception as e:  # a grader step that broke: no verdict on the app
    done("crash", [str(e).splitlines()[0][:300]], **m)
done("wrong" if why else "pass", why, **m)
