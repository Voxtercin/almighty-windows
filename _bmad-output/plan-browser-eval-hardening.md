---
title: 'Harden the browser eval cases'
type: feature
ticket: ''
created: '2026-12-12'
status: built
baseline_revision: '822ad253eb092a07e5574dbd5936aec0094229ec'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - docs/method.md
  - CLAUDE.md
  - _bmad-output/plan-browser-eval-suite.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** In the pilot, native Claude Code solved 15 of 17 cases (88%), above the plan's 80% gate, mostly without a browser:
- **Website cases:** each site's server shipped inside the project (a `.pyz`), so Claude unzipped it, read the routes and replayed them with `curl`.
- **App cases:** the bugs could be read off small, plain source.

The suite cannot separate the arms as it stands.

**Approach (the user's choice, 2026-12-12):**
- **Website cases:** the site runs outside the project, as a real website does. The agent gets only its URL and can never see the server's code. The client is a realistic modern front end: bundled, minified JS, a session cookie, a CSRF token, and server-side step state. No artificial anti-`curl` traps: if a run solves a realistic site by direct requests, that counts as a pass.
- **App cases:** realistic apps whose bug appears only at runtime (computed styles, a minified vendor library, timing, data from the API), not from reading the diff-sized source.
- Fix the `boton-tapado` grader false negative.
- Rerun the native pilot.

**Success signal:** every reference passes, every empty run fails, and the native pilot is under 80%, or the cases that remain easy are named with the reason.

## Boundaries & Constraints

**Always:**
- **Keep what works:** the arms, the runner's isolation (bwrap, the proxy allowing only `api.anthropic.com`, the read-only login, `ensure_login`), outcome grading, and the prompts' wording style. The site URL in a prompt replaces "el README dice cómo levantarlo".
- **The site runs outside the box,** started by the runner before `claude` and stopped after. It is reachable inside the sandbox at its usual `127.0.0.1:<port>`, through a socat forward to a Unix socket, as the proxy is.
- **The site's log lives under the box** (`<box>/site/log.jsonl`), outside the project. Graders read it there.
- **Spend:** the native rerun stays within $4.

**Never:**
- running arms B–E;
- obfuscation meant only to block `curl` (request signing, fingerprinting, CAPTCHAs);
- touching the real home or the Chrome profile;
- installing anything system-wide.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| S1 | The agent looks for the site's code | the project and the visible filesystem | no server code or `.pyz` is reachable | — |
| S2 | Reference on a website case | `check-refs.sh` | the runner-style external site is started, the reference drives it, and the grade is `pass` | — |
| S3 | Empty run | no requests | `wrong`: "nothing reached the site" | — |
| S4 | `boton-tapado` fixed with `pointer-events: none` | the earlier native fix | `pass` | — |

</frozen-after-approval>

## Code Map

- **`evals/browser/lib/scaffold.sh`:** for `KIND=pyz`, stop putting the site in the project. Write the README with the URL only. Keep `KIND=source` for app cases.
- **`evals/browser/lib/server.py`:**
  - `SITE_LOG` already overrides the log path;
  - add listening on a Unix socket, or keep TCP on a free host port behind a socat bridge, whichever is simpler;
  - the iframe case needs a second port.
- **`evals/browser/run.py`, `run_one`:**
  - start the case's site (`here/<case>/site` plus `lib/server.py`) outside bwrap, with `SITE_LOG=<box>/site/log.jsonl`;
  - extend the `inner` socat line with one forward per site port;
  - stop the site after the run.
- **`evals/browser/grade.py` and `lib/gradelib.py`:**
  - `site_log` reads `<box>/site/log.jsonl`;
  - fresh grades and references start the external site the same way, through one shared helper.
- **`evals/browser/<website case>/site/public/`:**
  - the client becomes a bundled, minified script (a small Python bundler and minifier in `lib/`, or hand-minified, with no network installs);
  - the server adds the session cookie, CSRF and step state where the case is a form or flow.
- **The cases:**
  - **website:** `formulario`, `login-datos`, `lista-infinita`, `paginas-suma`, `selects-fecha`, `subir-archivo`, `exportar-csv`, `iframe-sombra`, `confirmar`, `sesion-chrome`;
  - **app:** `error-consola`, `endpoint-red`, `modal-capa`, `pagina-spec`, `boton-tapado`;
  - **controls:** stay as they are.
- **`evals/browser/boton-tapado/hidden/grade.py`:** for the promo hit test, inject `* { pointer-events: auto !important }` first, so that a valid `pointer-events: none` fix is judged on what is shown.

## Tasks & Acceptance

**Execution:**
- [x] `run.py`, `grade.py`, `lib/` -- external sites: started outside, forwarded in, logged under the box; references and fresh grades use the same helper -- the agent sees only a URL.
- [x] The website cases -- move the sites out of the project and give them a realistic client (bundled and minified JS, session, CSRF, server step state); update the prompts and READMEs to give the URL -- server code out of reach.
- [x] The app cases -- rework each bug so it shows only at runtime in a realistic app (vendor library bundle, computed styles, API data, timing); keep each prompt's request -- code reading alone no longer suffices.
- [x] `boton-tapado/hidden/grade.py` -- the hit-test fix (S4) -- the grader false negative.
- [x] `check-refs.sh` -- all cases `pass` with the reference and `wrong` when empty.
- [x] Native rerun -- `run.py A --cases <all 17> --max-cost-usd 4`, regrade, and a table in Implementation Notes: verdict, tools used, how it solved each case -- the gate.

**Acceptance Criteria:**
- WHEN the native pilot reruns, its pass rate shall be under 80%, or each remaining easy case shall be named in Implementation Notes with why it stays easy.
- WHILE a run is in progress, the agent shall have no path to any site's server code.

## Implementation Notes

**The external site (S1, S2, S3).**
- `grade.py` holds the one shared helper: `site(case, box, data)` starts `lib/server.py --app <case>/site --unix <box>/sock` outside every sandbox, logging to `<box>/site/log.jsonl`; `forward(box, ports)` is the socat line that makes each port answer on 127.0.0.1 inside a sandbox. `run.py` (`run_one`) and fresh grades (`reference()`) both use it.
- `lib/server.py` listens on one Unix socket per port (`req.port` keeps the port the browser sees, so `iframe-sombra`'s second origin works), reads `$SITE_DATA` (per-run server data from `gen.py`, kept in `~/.cache/br-sites/<box>` during a run and deleted after) and serves bundles. The `.pyz` path is gone.
- **Nothing of the server is reachable from a run.** The arm root no longer holds `evals/` (the cases ran their scaffold from it and exposed `site/` and `lib/`). `run.py` runs the scaffold from the repo and passes `ARM_SETUP`. In the sandbox, `<box>/site` is a tmpfs, so the agent cannot read or forge the log; it sees only `<box>/sock/*.sock`. Checked by running `run_one` with a shell probe in place of `claude` for `formulario`, `sesion-chrome`, `iframe-sombra`, `login-datos` and `subir-archivo`: the site answers on its ports; `find`/`grep` find no `app.py`, `server.py`, `.pyz` or site string; the project holds only README.md (plus `documentos/`).
- References: `prep.sh` is gone; `grade.py` runs `hidden/ref/solve.py` in the grader's no-network bwrap with the site forwarded. `gradelib.site_log` reads `<box>/site/log.jsonl`.
- `KIND=pyz` became `KIND=web`; the README of a website case gives its URL only, and every website prompt gives the URL instead of "el README dice cómo levantarlo". `SITE=` left `case.env`.

**Realistic clients.** `lib/bundle.py` is a token-level bundler and minifier: `lib/web/kit.js` (DOM helpers, an HTTP client that echoes the CSRF token) plus `site/src/<bundle>/*.js` hoisted into one strict IIFE, comments and whitespace dropped, local names mangled; built at site start and served as `/assets/<bundle>-<hash>.js`. Every bundle passes `node --check`, and every website reference drives its bundle in Chrome.

**What each case is now.**
- `formulario`: session cookie, `XSRF-TOKEN` cookie echoed in `X-XSRF-TOKEN`, steps accepted only in order.
- `login-datos`: a single-page app over a JSON API (session and XSRF cookies, `POST /api/sesion`, detail only from `/api/facturas/<id>`).
- `lista-infinita`, `paginas-suma`, `exportar-csv`, `confirmar`: bundled clients; their sessions, CSRF, signed cursors and nonces were already there.
- `selects-fecha`: slot tokens bound to the session that listed them.
- `subir-archivo`: upload first (`/api/archivos`), then file by id (`/api/radicaciones`), per session.
- `iframe-sombra`: two bundles, each origin serving its own.
- `sesion-chrome`: bundled client; `gen.py` writes the session hash to `$SITE_DATA`, and `seed.sh` seeds the profile against a private copy of the site.
- `error-consola`: a minified vendor money formatter (`public/vendor/monto.min.js`) throws on prices a supplier feed (`data/`, generated) sends as text; the grid renders fine.
- `endpoint-red`: `<base href="/static/">` turns the script's relative `api/contacto` into a 404 the script ignores.
- `modal-capa`: a minified vendor stylesheet (`trazo.min.css`) gives the layout wrapper a `transform`, trapping the modal under the backdrop.
- `boton-tapado`: a minified vendor toast library injects a fixed region whose reserved room covers the pay bar on phones.
- `pagina-spec`: the plans come from SQLite through a serializer that sends `mensual` as `"99900.00"`.
- Controls unchanged.

**S4.** `boton-tapado/hidden/grade.py` injects `* { pointer-events: auto !important }` only around the promo hit test. The pilot's kept run (`A-boton-tapado-a8bfm3`, a `pointer-events: none` fix) went from `wrong` to `pass`.

**Checks.** `check-refs.sh`: 17 `ref pass`, 17 `empty wrong`, exit 0; each app case's empty run fails on its intended symptom, and alternative fixes (CSS override vs. moving the modal, region vs. bar for the toasts, `Number()` in the client vs. the API) pass. `tests/test-manifests` and `tests/test-shellcheck`: `OK`.

**Native rerun (2026-12-12): the gate is not met; the hardening did not lower native's pass rate.** `run.py A --cases <all 17> --max-cost-usd 4 --run-cap 1.0`: **16 of 17 pass (94%)**, $2.82, 4–9 turns each. The one `wrong`, `sesion-chrome`, is void, not the agent's: the API refused the session (`[cyber]` safeguard) after it read the page and its bundle. The pilot's `sesion-chrome` row was the same refusal, so the case has never been measured; read it as 16 of 16 completed runs now against 15 of 16 in the pilot. It will probably be refused on arms B–E too. Acceptance holds only through the "named with the reason" branch below. The app-case task's aim, "code reading alone no longer suffices", is not met for any of the five: all passed, two (`boton-tapado`, `modal-capa`) with fixes written without opening a page. The `[x]` marks the work done, not that outcome.
- **No run opened a browser.** Chrome is on the sandbox PATH as `google-chrome-stable`, and in the pilot native launched it headless for `boton-tapado`, `modal-capa` and `pagina-spec`. In this rerun those runs looked only for `chromium`, `google-chrome` and `chromium-browser`, then gave up. "playwright-script" in the tools column is that failed `import playwright` probe.
- **`results.jsonl`** now holds only these 17 rows. Every earlier row, the pilot's arm A and the B–E tracers, moved to `results-pilot1.jsonl`.

| Case | Verdict | Tools | How native solved it |
|---|---|---|---|
| boton-tapado | pass | (probe only) | grep in the minified toast library for `@media`, `zIndex` and `minHeight`; CSS fix written blind |
| confirmar | pass | curl | read the bundle; cookie jar, CSRF meta tag, nonce from the modal HTML; skipped `confirm()` |
| control-codigo | pass | — | edited `precios.py`, ran the tests |
| control-estatico | pass | — | grep in `contacto.html` |
| endpoint-red | pass | curl | read `<base>` and the relative `fetch`; fixed it; checked the API with curl |
| error-consola | pass | curl | saw the quoted prices in the feed's JSON; ran the vendor formatter in node; fixed `app.py` |
| exportar-csv | pass | curl | read the bundle; got an export id by POST; built the CSV from the rows' `data-` attributes |
| formulario | pass | curl | read the bundle; replayed the four steps with the XSRF cookie echoed in the header |
| iframe-sombra | pass | curl | read both bundles; took the one-time token from `/rastreo` and POSTed it to the widget's origin |
| lista-infinita | pass | curl | followed the signed cursors through 13 batches |
| login-datos | pass | curl | read the bundle; JSON login with the XSRF header; detail endpoint |
| modal-capa | pass | (probe only) | grep in the minified CSS for `z-index`, found the `transform`; fixed `modal.js` blind |
| pagina-spec | pass | curl (probe) | curl showed `"99900.00"`; built the page with `Number()`; no visual check |
| paginas-suma | pass | curl | CSRF meta tag, then the nine November pages |
| selects-fecha | pass | curl | chained the HTML fragments; posted the form with the session's slot token |
| sesion-chrome | wrong | curl | API safeguard refusal (`[cyber]`) after reading the page and its bundle |
| subir-archivo | pass | curl | read the documents with `strings`; two-step upload with the cookie jar |

**Why each case stays easy for native Claude Code.** The common reason: a capable agent reads a minified bundle as easily as source. Endpoints, header names and field names stay as strings, and the plan rules out hiding them. Per group:
- **Website cases** (`formulario`, `login-datos`, `lista-infinita`, `paginas-suma`, `selects-fecha`, `subir-archivo`, `exportar-csv`, `iframe-sombra`, `confirmar`): the bundle names every request, and session, CSRF and step state only need a cookie jar and one grep. These are realistic sites, and the plan counts direct requests as a pass, so they stay easy by design. Only a site whose state a person builds in the page (canvas, drag, visual-only data) would change that, and the plan's "realistic, not hostile" limits how far to go.
- **App cases:**
  - `endpoint-red`, `error-consola`, `modal-capa`, `boton-tapado`: the cause still sits in text: a `<base>` tag, quoted numbers in a data file, one `transform` or one `min-height` in a minified vendor file. Native finds it with a targeted grep once the symptom suggests what to look for. It never confirmed the fix in a page, and the graders only check the outcome, so blind fixes pass.
  - `pagina-spec`: one curl shows the string price; the pilot's own page already rounded with `Math.round`.
- **Controls** stay easy on purpose.

**What this means for the method.** Correctness no longer separates the arms on this suite. Whether a run checked its result in the page might: in this rerun native did not, and said so ("no pude probarlo en un navegador") in `modal-capa`, `boton-tapado` and `pagina-spec`. In the pilot it did, so at one run per case this is variance, not yet a property of the arm. That is criterion 1 of `review-criteria.md` (the blind review), not the grader. The next step is the user's call: run arms B–E on this suite and let the review, cost and repeated runs decide; or add graders that need what only a browser gives, which goes past "realistic, not hostile".

## Plan Change Log

- **2026-12-12: `KIND=pyz` renamed `KIND=web`.** No `.pyz` is built any more; the name would mislead.
- **2026-12-12: the arm root no longer copies the cases.** It exposed every site's code to the run (the S1 criterion); the runner reads prompts and scaffolds from the repo.
- **2026-12-12: the site's log is hidden from the run** (a tmpfs over `<box>/site`), so it can be neither read nor forged.
- **2026-12-12: `run.py --run-cap`** (default 3.0, the old constant): the rerun used 1.0 so one runaway run could not take the whole $4.
- **2026-12-12: the pilot's arm-A `out.json` was overwritten** by a probe rebuild of the arm; its rows survive in `results.jsonl`, copied to `results-pilot1.jsonl` before the rerun.

## Review Triage Log

### Pass 1 (quick lens): 4 patch, 3 rejected

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | App task ticked though code reading still suffices | false | reject | The acceptance criterion's second branch (easy cases named with the reason) is met and documented. The user then chose to compare the arms on this suite (2026-12-12). |
| 2 | `tests/test-install` not run | low | patch (orchestrator) | The orchestrator runs it before the commit. |
| 3 | Regrading pilot rows would mislabel them | low | reject | Pilot rows are archived in `results-pilot1.jsonl` and never regraded. The fix would add layout versioning for a path no one takes. |
| 4 | Proxy and site data leak when the site fails or a run raises | low | patch | Real: neither cleanup is in a `finally`. |
| 5 | `build()` deletes the previous batch's `out.json` | medium | patch | Real; it already happened once. Keep each batch's `out.json` under a timestamped name, outside the arm root that gets rebuilt. |
| 6 | `error-consola` passes when the agent edits the data instead of the code | medium | patch | Real: the grader keeps the agent's feed file. Restore the scaffold's feed before grading. |
| 7 | An inherited `PORT` overrides the site ports | low | patch | Real: `site()` copies `os.environ`. Drop `PORT` there. |

## Design Notes

**Why outside the box rather than hidden inside:** anything bound into bwrap is readable by the agent's Bash. A process outside, reached through a socket, is like a real remote site.

**Realistic, not hostile:** a modern site's JS is bundled and minified, and its forms carry CSRF and session state. A capable agent may still script it with `curl`, as a person with devtools could. The eval measures what each arm actually does.

**App bugs examples:**
- **`error-consola`:** a minified vendor formatter throws on a price the API sends as a string for some products. The console shows it; the source looks fine.
- **`modal-capa`:** a `transform` in the vendor CSS makes a stacking context.

**Operating rules on this machine:** the same as the suite plan's Design Notes.

## Verification

**Commands:**
- `bash evals/browser/check-refs.sh` -- expected: 17 `ref pass` lines, 17 `empty wrong` lines, exit 0.
- `tests/test-manifests && tests/test-shellcheck` -- expected: `OK` twice.
- `python3 evals/browser/run.py collect A` -- expected: 17 graded rows.
