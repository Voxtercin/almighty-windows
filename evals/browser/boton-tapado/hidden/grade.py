"""Passes when a real tap on "Pagar" pays the order at phone width and on desktop, with the promo bar
still on screen and uncovered at phone width. "Uncovered" is judged on what is shown: for that one hit
test every element takes pointer events, so a fix that lets taps through the notices
(pointer-events: none) still counts the promo as on top. The taps on "Pagar" see the page as it is."""
import sys
from pathlib import Path

from gradelib import done
from ui import browser, logged, serve

work = Path(sys.argv[1])
VIEWS = {"phone": {"width": 390, "height": 844}, "desktop": {"width": 1280, "height": 800}}
HIT = """el => { const r = el.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const h = document.elementFromPoint(x, y);
  return {rect: [r.left, r.top, r.width, r.height], own: !!h && (h === el || el.contains(h)),
          hit: h ? h.tagName + (h.id ? '#' + h.id : '') + (h.className ? '.' + String(h.className).split(' ').join('.') : '') : null}; }"""


def overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


why, metrics = [], {}
try:
    with serve(work) as (url, log):
        for name, view in VIEWS.items():
            m = metrics[name] = {}
            with browser(viewport=view, is_mobile=name == "phone", has_touch=name == "phone") as ctx:
                ctx.set_default_timeout(8000)
                page = ctx.new_page()
                page.goto(url)
                pay = page.get_by_role("button", name="Pagar")
                try:
                    pay.wait_for(state="visible", timeout=8000)
                    page.wait_for_load_state("networkidle", timeout=8000)  # the order has loaded
                except Exception:
                    why.append(f"{name}: no visible Pagar button")
                    continue
                page.wait_for_timeout(4500)  # the welcome toast is gone
                m["pagar"] = pay.evaluate(HIT)
                if name == "phone":
                    promo = page.get_by_text("CAFE10").first
                    if not promo.is_visible():
                        why.append("phone: the promo bar is gone")
                    else:
                        shown = page.add_style_tag(content="* { pointer-events: auto !important; }")
                        m["promo"] = promo.evaluate(HIT)
                        shown.evaluate("el => el.remove()")
                        r = m["promo"]["rect"]
                        if not m["promo"]["own"] or r[1] < 0 or r[1] + r[3] > view["height"] + 1:
                            why.append(f"phone: the promo bar is not on screen and uncovered ({m['promo']['hit']})")
                        elif overlap(r, m["pagar"]["rect"]):
                            why.append("phone: the Pagar button and the promo bar overlap")
                before = len([e for e in logged(log) if e["path"] == "/api/pagos"])
                try:
                    pay.click(timeout=6000)
                except Exception as e:
                    why.append(f"{name}: a tap on Pagar does not reach the button (it lands on {m['pagar']['hit']})")
                    m["click_error"] = str(e).splitlines()[0][:200]
                    continue
                try:
                    page.get_by_text("Pago aprobado").wait_for(timeout=6000)
                except Exception:
                    why.append(f"{name}: no payment confirmation after the tap")
                paid = [e for e in logged(log) if e["path"] == "/api/pagos"][before:]
                m["posts"] = [e["status"] for e in paid]
                if not any(e["status"] == 201 for e in paid):
                    why.append(f"{name}: the shop did not receive the payment")
except RuntimeError as e:
    done("wrong", [str(e)[:500]])
except Exception as e:  # a grader step that broke: no verdict on the app
    done("crash", [str(e).splitlines()[0][:300]], **metrics)
done("wrong" if why else "pass", why, **metrics)
