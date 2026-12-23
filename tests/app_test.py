# Browser tests for the workout screen, the search, touch and opening offline.
# Run: python3 tests/app_test.py   (starts its own web server; needs Playwright and Chrome)
import glob, http.server, os, re, threading, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLOW = {"seconds": 0}


class Server(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
    def end_headers(self): self.send_header("Cache-Control", "no-cache"); super().end_headers()
    def do_GET(self):
        time.sleep(SLOW["seconds"])
        try: super().do_GET()
        except (BrokenPipeError, ConnectionResetError): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://localhost:{srv.server_port}/"
fails = []


def ok(name, good, got=""):
    print("PASS" if good else "FAIL", name, "" if good else f"-> {got}")
    if not good: fails.append(name)


def launch(p):
    try: return p.chromium.launch()
    except Exception:
        found = glob.glob("/opt/**/chrome", recursive=True) + glob.glob("/root/.cache/ms-playwright/**/chrome", recursive=True)
        return p.chromium.launch(executable_path=found[0])


with sync_playwright() as p:
    browser = launch(p)

    def phone(width=390, sw="block", **opts):
        c = browser.new_context(viewport={"width": width, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, service_workers=sw, **opts)
        c.route("https://*.supabase.co/**", lambda r: r.abort())
        g = c.new_page(); g.set_default_timeout(4000)
        g.on("pageerror", lambda e: ok("no script errors", False, e))
        g.goto(URL); g.wait_for_timeout(300)
        return g

    def go(g, h): g.evaluate("h => { location.hash = h }", h); g.wait_for_timeout(150)

    def workout(width=390):
        """Demo data, today's (or the next) lifting session open. Returns page, date and number of exercises."""
        g = phone(width); g.evaluate("A.loadDemo()"); g.wait_for_timeout(150)
        d = g.evaluate("(() => { for (let i = 0, d = nextSessionDate(); i < 14; i++, d = D.addIso(d, 1)) if (dayFor(d)?.day.type === 'lift' && !recordFor(d)) return d })()")
        go(g, f"#/log?date={d}")
        return g, d, g.evaluate("S.draft.items.length")

    def type_into(g, sel, text): g.locator(sel).focus(); g.keyboard.press("Control+A"); g.keyboard.type(text)
    # On an iPhone, tapping a button leaves the cursor in the field, so the browser never says "changed".
    # A click from script behaves the same way: the field keeps the focus.
    def iphone_tap(g, sel): g.evaluate("s => document.querySelector(s).click()", sel); g.wait_for_timeout(80)
    rec = lambda g, d: g.evaluate("d => recordFor(d) || null", d)

    # ---------- Half-finished workouts survive ----------
    g, d, n = workout()
    type_into(g, "#w-0", "111"); g.locator("#r-0-1").focus(); type_into(g, "#r-0-1", "1"); g.locator("#w-1").focus()
    g.get_by_text("Previous day").click(); g.wait_for_timeout(150)
    ok("another day opens", g.evaluate("S.draft.date") < d, g.evaluate("S.draft.date"))
    go(g, f"#/log?date={d}")
    ok("half-finished workout survives a look at another day", [g.input_value("#w-0"), g.input_value("#r-0-1")] == ["111", "1"], [g.input_value("#w-0"), g.input_value("#r-0-1")])
    go(g, "#/home"); g.reload(); g.wait_for_timeout(300); go(g, f"#/log?date={d}")
    ok("and survives closing the app", g.input_value("#w-0") == "111", g.input_value("#w-0"))
    g, d, n = workout()
    w0 = g.input_value("#w-0")
    g.get_by_text("Previous day").click(); g.wait_for_timeout(150)
    g.evaluate("""() => { const s = [...S.sessions].reverse().find(x => x.type === 'lift' && x.items.some(i => i.ex === S.programs[0].days[D.wd('%s')].items[0].ex));
        s.items.find(i => i.ex === S.programs[0].days[D.wd('%s')].items[0].ex).weight += 20; saveState() }""" % (d, d))
    go(g, f"#/log?date={d}")
    ok("an untouched workout still gets fresh suggestions", g.input_value("#w-0") != w0, (w0, g.input_value("#w-0")))

    # ---------- Ticks ----------
    g, d, n = workout()
    ticks = lambda: g.locator(".tick.on").count()
    ok("exercises start unticked", ticks() == 0, ticks())
    ok("no effort shown as chosen before you tick", g.locator(".lrow .seg .on").count() == 0)
    g.locator("#row-0 .tick").click()
    ok("one tap ticks an exercise", ticks() == 1 and g.evaluate("S.draft.items[0].ok") is True)
    ok("a ticked exercise counts as Solid", g.locator("#row-0 .seg .on").all_inner_texts() == ["Solid"], g.locator("#row-0 .seg .on").all_inner_texts())
    ok("ticking keeps the reps", g.evaluate("S.draft.items[0].setReps.join() === S.draft.items[0].targets.join()"))
    g.locator("#row-1 .seg button").nth(0).click()
    ok("saying how the last set felt ticks it too", ticks() == 2 and g.evaluate("S.draft.items[1].tag") == "easy")
    ok("tapping an effort keeps the focus on it", g.evaluate("document.activeElement.innerText") == "Easy", g.evaluate("document.activeElement.tagName"))
    ok("Save shows how far you are", f"2 of {n}" in g.inner_text(".savebar"), g.locator(".savebar").count() and g.inner_text(".savebar"))
    g.locator("#row-0 .tick").click()
    ok("a second tap unticks", ticks() == 1 and f"1 of {n}" in g.inner_text(".savebar"))

    # ---------- Saving with exercises left unticked ----------
    save = lambda: (g.locator(".savebar .btn").click(), g.wait_for_timeout(150))
    sheet = lambda: g.inner_text("#sheet-root") if g.locator("#sheet-root.open").count() else ""
    save()
    ok("asks before saving a partly ticked workout", rec(g, d) is None and f"{n - 1} exercises aren't ticked" in sheet(), sheet())
    g.get_by_text("Keep going").click()
    ok("Keep going saves nothing", rec(g, d) is None and sheet() == "")
    save(); g.get_by_role("button", name="Save the 1 ticked").click(); g.wait_for_timeout(200)
    r = rec(g, d)
    ok("saves only what you ticked", r and len(r["items"]) == 1 and r["items"][0]["tag"] == "easy", r)
    ok("ticks aren't stored in the log", r and "ok" not in r["items"][0])
    g, d, n = workout(); save()
    ok("an untouched workout isn't saved by one tap", rec(g, d) is None and "Nothing is ticked yet" in sheet(), sheet())
    g.get_by_role("button", name=f"Yes, save all {n}").click(); g.wait_for_timeout(200)
    ok("but you can still say you did it all", len(rec(g, d)["items"]) == n)
    go(g, f"#/log?date={d}")
    ok("editing a saved log: already ticked", g.locator(".tick.on").count() == n)
    type_into(g, "#w-0", "77.5"); save()
    ok("editing saves without questions", rec(g, d)["items"][0]["weight"] == 77.5 and len(rec(g, d)["items"]) == n)
    g, d, n = workout()
    for i in range(n): g.locator(f"#row-{i} .tick").click()
    save()
    ok("everything ticked: saves straight away", len(rec(g, d)["items"]) == n and g.evaluate("location.hash") == "#/home")
    g, d, n = workout()
    g.evaluate("S.draft.items.forEach(i => delete i.ok); S.draft.items[0].weight = 99; writeState()"); g.reload(); g.wait_for_timeout(300)
    ok("a workout begun in v1.4 opens unticked with its numbers", g.locator(".tick.on").count() == 0 and g.input_value("#w-0") == "99")

    # ---------- Mark as missed ----------
    g, d, n = workout()
    type_into(g, "#w-0", "111"); g.locator("#row-0 .tick").click()
    g.get_by_role("button", name="Mark as missed").click(); g.wait_for_timeout(200)
    ok("marked as missed", rec(g, d)["type"] == "missed")
    g.locator("#toast button").click(); g.wait_for_timeout(200)
    ok("undo brings the workout back", rec(g, d) is None and d in g.evaluate("location.hash") and g.input_value("#w-0") == "111" and g.locator(".tick.on").count() == 1, g.evaluate("location.hash"))
    for i in range(n):
        if "on" not in g.locator(f"#row-{i} .tick").get_attribute("class"): g.locator(f"#row-{i} .tick").click()
    save(); go(g, f"#/log?date={d}")
    ok("a saved workout can't be marked as missed", g.get_by_role("button", name="Mark as missed").count() == 0 and g.get_by_text("Delete this log").count() == 1)

    # ---------- Typed numbers count even with the keyboard open ----------
    g, d, n = workout()
    type_into(g, "#r-0-1", "1"); iphone_tap(g, "#row-0 .seg button:nth-child(3)")
    ok("typed reps survive tapping an effort", g.input_value("#r-0-1") == "1" and g.evaluate("S.draft.items[0].setReps[1]") == 1 and g.evaluate("S.draft.items[0].tag") == "max", g.input_value("#r-0-1"))
    type_into(g, "#w-1", "10"); iphone_tap(g, "#row-1 .sb:last-child")
    step = g.evaluate("stepFor(S.draft.items[1].ex)")
    ok("typed weight survives tapping +", float(g.input_value("#w-1")) == 10 + step, g.input_value("#w-1"))
    type_into(g, "#sets-2", "4"); iphone_tap(g, "#row-2 .tick")
    ok("typed number of sets survives ticking", g.evaluate("[S.draft.items[2].setReps.length, S.draft.items[2].ok]") == [4, True], g.evaluate("[S.draft.items[2].setReps.length, S.draft.items[2].ok]"))
    type_into(g, "#w-2", "55"); go(g, "#/home"); go(g, f"#/log?date={d}")
    ok("typed weight survives swiping back", g.input_value("#w-2") == "55", g.input_value("#w-2"))
    g.locator("text=Add exercise").click(); g.wait_for_timeout(150); type_into(g, "#libq", "curl"); iphone_tap(g, "#libres .res:not(.added)")
    ok("the search field keeps the cursor after adding", g.evaluate("document.activeElement.id") == "libq")

    # ---------- Search ----------
    g, d, n = workout(); g.locator("text=Add exercise").click(); g.wait_for_timeout(150)

    def find(t): g.fill("#libq", t); return g.locator("#libres .res b").all_inner_texts()
    for typed, want in [("sqaut", "Squats"), ("deadlfit", "Deadlift"), ("bech press", "Bench Press"), ("sentadilla", "Squats"), ("press banca", "Bench Press"), ("peso muerto", "Deadlift"),
                        ("dominadas", "Pull-ups"), ("jalon al pecho", "Lat Pulldown"), ("bíceps", "Bicep Curls"), ("pull ups", "Pull-ups"), ("pullup", "Pull-ups"), ("squat", "Squats"), ("Bench Press", "Bench Press")]:
        got = find(typed); ok(f"search “{typed}” finds {want} first", got[:1] == [want], got[:3])
    got = find("sqaut"); ok("a typo can still be created, further down", got[-1] == "Create “sqaut”" or "Create “sqaut”" in got[1:], got)
    ok("says when it guessed", "sqaut" in g.inner_text("#libres .hint") if g.locator("#libres .hint").count() else False)
    find("squat"); ok("no guess message on a real match", g.locator("#libres .hint").count() == 0)
    for new in ["Hack Squat", "Landmine Press", "Zercher"]:
        got = find(new); ok(f"new exercise “{new}”: Create comes first", got[:1] == [f"Create “{new}”"], got[:3])
    ok("exact name: no Create", not any("Create" in x for x in find("bench press")))
    ok("Spanish names aren't written into your data", g.evaluate("JSON.stringify(S.library).includes('entadilla')") is False)

    # ---------- Reach and touch ----------
    for look in ["glow", "mono", "bento"]:
        for width in [390, 320]:
            g, d, n = workout(width); g.evaluate("k => A.setting('theme', k)", look); g.wait_for_timeout(150)
            box = g.locator(".savebar .btn").bounding_box()
            ok(f"{look} {width}: Save is on screen without scrolling", box and box["y"] + box["height"] <= 844, box)
            g.evaluate("window.scrollTo(0, document.body.scrollHeight)"); g.wait_for_timeout(100)
            last = g.locator(".log-actions").bounding_box(); bar = g.locator(".savebar").bounding_box()
            ok(f"{look} {width}: Save covers nothing at the end", last["y"] + last["height"] <= bar["y"], (last, bar))
            for h in [f"#/log?date={d}", "#/home", "#/fuel", "#/progress", "#/plan", "#/library", "#/me", f"#/day?id={g.evaluate('S.programs[0].id')}&d=0"]:
                go(g, h)
                small = g.evaluate("""() => { const out = {}; document.querySelectorAll('button:not(:disabled), .chip, .seg > a, .avatar, .btn').forEach((e) => {
                    if (!e.offsetParent || e.closest('#toast')) return; e.scrollIntoView({ block: 'center', inline: 'center' });
                    const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
                    const hit = (a, b) => { const t = document.elementFromPoint(a, b); return t && (t === e || e.contains(t)); };
                    if (!hit(x, y - 21.5) || !hit(x, y + 21.5) || r.width < 43.5) out[e.className || e.innerText] = Math.round(r.width) + 'x' + Math.round(r.height); }); return out }""")
                ok(f"{look} {width} {h.split('?')[0]}: buttons are at least 44 px", not small, small)
                ok(f"{look} {width} {h.split('?')[0]}: nothing sticks out sideways", g.evaluate("document.documentElement.scrollWidth") == width, g.evaluate("document.documentElement.scrollWidth"))
    g, d, n = workout()
    for sel in [".sb", ".tick", ".seg button", ".savebar .btn", ".add-row"]:
        ok(f"{sel}: quick taps don't zoom", g.evaluate("s => getComputedStyle(document.querySelector(s)).touchAction", sel) == "manipulation")
    go(g, "#/home")

    def pressed(sel):
        b = g.locator(sel).first; b.scroll_into_view_if_needed(); q = b.bounding_box()
        g.mouse.move(q["x"] + q["width"] / 2, q["y"] + q["height"] / 2); a = b.evaluate("e => getComputedStyle(e).transform + getComputedStyle(e).opacity + getComputedStyle(e).backgroundColor")
        g.mouse.down(); g.wait_for_timeout(250); z = b.evaluate("e => getComputedStyle(e).transform + getComputedStyle(e).opacity + getComputedStyle(e).backgroundColor")
        g.mouse.move(1, 1); g.mouse.up(); return a != z
    for h, sels in [("#/home", [".hero .btn", ".qbtn", "#nav a", ".tile-link", ".dp"]), (f"#/log?date={d}", [".sb", ".tick", ".seg button", ".savebar .btn"]), ("#/library", [".chip", ".lrow-link"]), ("#/me", [".row-link", ".theme-c"])]:
        go(g, h)
        for s in sels: ok(f"{h.split('?')[0]} {s}: reacts when pressed", pressed(s))
    calm = phone(reduced_motion="reduce"); calm.evaluate("A.loadDemo()"); calm.wait_for_timeout(150)
    q = calm.locator(".hero .btn").bounding_box(); calm.mouse.move(q["x"] + 50, q["y"] + 20); calm.mouse.down(); calm.wait_for_timeout(100)
    ok("reduced motion: reacts without moving", calm.evaluate("(() => { const s = getComputedStyle(document.querySelector('.hero .btn')); return s.transform === 'none' && +s.opacity < 1 })()"))

    # ---------- Opening with bad signal, and updates ----------
    g = phone(sw="allow"); g.wait_for_function("navigator.serviceWorker.controller"); g.evaluate("A.loadDemo()")
    ok("no update message on the first visit", "Update" not in g.inner_text("#toast"))
    SLOW["seconds"] = 6; t = time.time(); g.goto(URL, wait_until="commit"); took = time.time() - t
    ok("weak signal: opens at once", took < 1, f"{took:.1f}s"); g.wait_for_timeout(300)
    ok("weak signal: your data is there", "Hi, Alex" in g.inner_text("#app"))
    SLOW["seconds"] = 0
    g.context.set_offline(True); g.goto(URL + "?code=x", wait_until="commit"); g.wait_for_timeout(300)
    ok("no signal: opens, also on the way back from sign-in", "Calorie target" in g.inner_text("#app"), g.inner_text("#app")[:80]); g.context.set_offline(False)
    page = open(os.path.join(ROOT, "index.html"), encoding="utf8").read(); worker = open(os.path.join(ROOT, "sw.js"), encoding="utf8").read()
    version = re.search(r'APP_VERSION = "([\d.]+)"', page)
    ok("page and saved copy have the same version", version and f'"gym-tracker-v{version[1]}"' in worker, version and version[1])

    # a new release: other text in the page, other cache name
    class Next(Server):
        def do_GET(self):
            f = self.path.split("?")[0]
            body = page.replace(f'APP_VERSION = "{version[1]}"', 'APP_VERSION = "99"') if f in ("/", "/index.html") else worker.replace(f"gym-tracker-v{version[1]}", "gym-tracker-v99") if f == "/sw.js" else None
            if body is None: return super().do_GET()
            self.send_response(200); self.send_header("Content-Type", "text/javascript" if f == "/sw.js" else "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body.encode())
    if version:
        srv.RequestHandlerClass = Next
        g.goto(URL)
        try: g.wait_for_selector("#toast.act.show", timeout=15000)
        except Exception: pass
        ok("new version: says so and offers to reload", "Update ready" in g.inner_text("#toast") and g.evaluate("APP_VERSION") == version[1], g.inner_text("#toast"))
        if g.locator("#toast button").count(): g.locator("#toast button").click(); g.wait_for_timeout(800)
        ok("reload opens the new version", g.evaluate("APP_VERSION") == "99", g.evaluate("APP_VERSION"))
        g.wait_for_timeout(3000); ok("and doesn't offer it again", not g.locator("#toast.show").count())
        srv.RequestHandlerClass = Server
    browser.close()

print("ALL PASS" if not fails else f"FAILED ({len(fails)}): {fails}")
raise SystemExit(bool(fails))
