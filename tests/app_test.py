# Browser tests for the workout screen, the search, touch and opening offline.
# Run: python3 tests/app_test.py   (starts its own web server; needs Playwright and Chrome)
# DAY=2027-01-07 python3 tests/app_test.py   runs them as if it were that day
import glob, http.server, os, re, threading, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLOW = {"seconds": 0}
DAY = os.environ.get("DAY")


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
        if DAY: g.clock.install(time=f"{DAY}T18:00:00")
        g.on("pageerror", lambda e: ok("no script errors", False, e))
        g.goto(URL); g.wait_for_timeout(300)
        return g

    def go(g, h): g.evaluate("h => { location.hash = h }", h); g.wait_for_timeout(150)

    LIFT_DAY = "(() => { for (let i = 0, d = nextSessionDate(); i < 14; i++, d = D.addIso(d, 1)) if (dayFor(d)?.day.type === 'lift' && !recordFor(d)) return d })()"

    def workout(width=390):
        """Demo data, today's (or the next) lifting session open. Returns page, date and number of exercises."""
        g = phone(width); g.evaluate("A.loadDemo()"); g.wait_for_timeout(150)
        d = g.evaluate(LIFT_DAY)
        go(g, f"#/log?date={d}")
        return g, d, g.evaluate("S.draft.items.length")

    SEVEN = [["squats", 3, 5, 8], ["pullups", 4, 8, 12], ["dips", 3, 10, 15], ["ohp-db", 5, 4, 6], ["lat-raises", 3, 8, 12], ["bicep-curls", 3, 8, 12], ["oh-ext", 3, 10, 12]]

    def seven(width=390, last=True):
        """Today has seven exercises, the longest day. last: they were logged a week ago, so the coach knows them."""
        g = phone(width)
        g.evaluate("""([list, last]) => { S = freshState(); const t = D.todayIso(), w = D.addIso(t, -7);
            const days = [0,1,2,3,4,5,6].map(() => ({ type: 'rest', label: 'Rest', items: [] }));
            days[D.wd(t)] = { type: 'lift', label: 'Full Body A', items: list.map(([ex, sets, min, reps]) => ({ ex, sets, min, reps })) };
            S.programs = [{ id: 'm', name: 'Maintenance', start: last ? D.addIso(w, -7) : t, weeks: 0, days, createdAt: w }];
            if (last) S.sessions = [D.addIso(w, -7), w].map((date) => ({ id: 'l' + date, date, programId: 'm', type: 'lift', label: 'Full Body A', items: list.map(([ex, sets, min, max]) => ({ ex, name: S.library[ex].name, sets, reps: min,
              setReps: Array(sets).fill(min), targets: Array(sets).fill(min), min, max, tag: 'solid', weight: S.library[ex].type === 'bodyweight' ? 0 : 20, done: true })) }));
            saveState(); location.hash = '#/log?date=' + t; render() }""", [SEVEN, last])
        g.wait_for_timeout(200); return g, g.evaluate("D.todayIso()")

    def type_into(g, sel, text): g.locator(sel).focus(); g.keyboard.press("Control+A"); g.keyboard.type(text) if text else g.keyboard.press("Delete")
    # On an iPhone, tapping a button leaves the cursor in the field, so the browser never says "changed".
    # A click from script behaves the same way: the field keeps the focus.
    def iphone_tap(g, sel): g.evaluate("s => document.querySelector(s).click()", sel); g.wait_for_timeout(80)
    rec = lambda g, d: g.evaluate("d => recordFor(d) || null", d)
    item = lambda i=0: g.evaluate("i => S.draft.items[i]", i)
    opened = lambda: g.evaluate("[...document.querySelectorAll('.lrow.open')].map((e) => e.id.slice(4))")
    toast = lambda: g.inner_text("#toast") if g.locator("#toast.show").count() else ""
    sheet = lambda: g.inner_text("#sheet-root") if g.locator("#sheet-root.open").count() else ""
    save = lambda: (g.locator(".savebar .btn").click(), g.wait_for_timeout(200))
    tick = lambda i: (g.locator(f"#row-{i} .tick").click(), g.wait_for_timeout(400))
    minus = lambda what: g.locator(f"[data-step='{what}'][data-by='-1']")
    plus = lambda what: g.locator(f"[data-step='{what}'][data-by='1']")

    def open_row(i):
        if opened() != [str(i)]: g.locator(f"#row-{i} .lrow-t").click(); g.wait_for_timeout(60)

    def menu(what): # the ⋯ of the whole workout
        g.locator("#log-menu").click(); g.wait_for_timeout(60); g.locator("#sheet-root").get_by_text(what, exact=True).click(); g.wait_for_timeout(200)

    def ex_menu(i, what): # the ⋯ of one exercise
        open_row(i); g.locator(f"#row-{i} .lrow-b .ib").click(); g.wait_for_timeout(60); g.locator("#sheet-root").get_by_text(what, exact=True).click(); g.wait_for_timeout(200)

    def finger(g, x, y0, y1, steps=8, ms=12): # a real drag, as the browser sees a finger
        c = g.context.new_cdp_session(g)
        c.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y0}]})
        for k in range(1, steps + 1): c.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0 + (y1 - y0) * k / steps}]}); g.wait_for_timeout(ms)
        c.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); g.wait_for_timeout(80)

    # ---------- One exercise at a time ----------
    g, t = seven()
    ok("one exercise is open, the first", opened() == ["0"], opened())
    seen = g.evaluate("() => { const bar = document.querySelector('.savebar').getBoundingClientRect().top; return [...document.querySelectorAll('.lrow')].filter((e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= bar + 1 }).length }")
    ok("you see where you are: five exercises or more at once", seen >= 5, seen)
    ok("the longest day takes less than a screen and a half", g.evaluate("document.documentElement.scrollHeight") < 844 * 1.5, g.evaluate("document.documentElement.scrollHeight"))
    ok("closed exercises say what to do", "4 × 9" in g.inner_text("#row-1") and "20 kg" in g.inner_text("#row-3"), [g.inner_text("#row-1"), g.inner_text("#row-3")])
    if opened() == ["0"]:
        act = lambda i=0: g.locator(f"#row-{i} .act p").inner_text()
        sets = lambda i=0: g.locator(f"#row-{i} .set.on").count()
        tags = lambda i=0: g.locator(f"#row-{i} .tags label").all_inner_texts()
        y = lambda i: g.locator(f"#row-{i}").bounding_box()["y"]
        ok("says which set you're on", "Set 1" in act() and tags() == [], act())
        g.locator("#row-0 .set-done").click()
        ok("one tap per set", sets() == 1 and "Set 2" in act() and item()["ok"] is False, act())
        minus("r:0").click()
        ok("− changes only the set you're on", item()["setReps"] == [6, 5, 6] and g.input_value("#r-0") == "5", item()["setReps"])
        g.locator("#row-0 .set-done").click(); g.wait_for_timeout(400)
        ok("the last set asks how it felt", "Last set" in act() and g.locator("#row-0 .set-done").count() == 0 and [x.split("\n")[0] for x in tags()] == ["Easy", "Solid", "Max"], tags())
        top, q = y(0), g.locator("#row-0 .tags label").nth(2).bounding_box()
        g.touchscreen.tap(q["x"] + 30, q["y"] + 20); g.touchscreen.tap(q["x"] + 30, q["y"] + 20); g.wait_for_timeout(100)
        ok("the answer finishes the exercise", item()["ok"] and item()["tag"] == "max" and item()["setReps"] == [6, 5, 6], item())
        ok("and the next one opens in the same place", opened() == ["1"] and abs(y(1) - top) <= 1, [opened(), top, y(1)])
        ok("a double tap doesn't touch the next exercise", not item(1)["ok"] and sets(1) == 0, item(1))
        ok("the finished one says what you did", "6·5·6" in g.inner_text("#row-0") and "20 kg" in g.inner_text("#row-0"), g.inner_text("#row-0"))
        g.wait_for_timeout(400); tick(1)
        ok("one tap on the circle: done as planned", item(1)["ok"] and item(1)["tag"] == "solid" and opened() == ["2"], [item(1), opened()])
        tick(5); ok("ticking a closed one leaves your place alone", item(5)["ok"] and opened() == ["2"], opened())
        ok("Save shows how far you are", "3 of 7" in g.inner_text(".savebar"), g.inner_text(".savebar"))
        # correcting
        for k in range(2): g.locator("#row-2 .set-done").click(); g.wait_for_timeout(50)
        g.locator("#row-2 .set").nth(0).click(); ok("a set you tap again is open again", sets(2) == 1 and "Set 1" in act(2), act(2))
        minus("r:2").click(); g.locator("#row-2 .set-done").click()
        ok("fixed, and back to where you were", item(2)["setReps"] == [10, 11, 11] and sets(2) == 2 and len(tags(2)) == 3, [item(2)["setReps"], act(2)])
        open_row(0); ok("a finished exercise opens again", opened() == ["0"] and sets(0) == 3 and g.locator("#row-0 .tags .on").inner_text().startswith("Max"), tags(0))
        g.locator("#row-0 .set").nth(1).click(); plus("r:0").click()
        ok("and is corrected without unticking it", item(0)["ok"] and item(0)["setReps"] == [6, 6, 6] and opened() == ["0"], item(0))
        ok("the half-done one remembers its sets", "2 of 3 sets" in g.inner_text("#row-2"), g.inner_text("#row-2"))
        tick(0); ok("a second tap unticks", not item(0)["ok"] and "2 of 7" in g.inner_text(".savebar"), g.inner_text(".savebar"))
        # a row you tap stays under your finger, and opens completely
        a = y(4); g.locator("#row-4 .lrow-t").click(); g.wait_for_timeout(60); bar = g.locator(".savebar").bounding_box()["y"]; q = g.locator("#row-4").bounding_box()
        ok("a tapped exercise doesn't jump away", y(4) <= a + 1, (a, y(4))); ok("and is fully visible", q["y"] >= 0 and q["y"] + q["height"] <= bar + 1, (q, bar))
        g.wait_for_timeout(400); g.locator("#row-4 .lrow-t").click(); ok("tapping it again closes it", opened() == [], opened())

        # numbers without the keyboard, and with it
        g, t = seven(); q = g.locator("#r-0").bounding_box()
        g.touchscreen.tap(q["x"] + q["width"] / 2, q["y"] + q["height"] / 2); g.wait_for_timeout(120); g.keyboard.type("5"); iphone_tap(g, "#row-0 .set-done")
        ok("typing replaces the number that was there", item()["setReps"] == [5, 6, 6], item()["setReps"])
        w = float(g.input_value("#w-0")); plus("w:0").click(); ok("+ adds one step", float(g.input_value("#w-0")) == w + 2.5, g.input_value("#w-0"))
        q = plus("w:0").bounding_box(); g.mouse.move(q["x"] + 20, q["y"] + 20); g.mouse.down(); g.wait_for_timeout(1300); g.mouse.up(); g.wait_for_timeout(80); held = float(g.input_value("#w-0"))
        ok("holding + keeps going", held >= w + 2.5 + 15 and item()["weight"] == held, held); g.wait_for_timeout(300)
        ok("and stops when you let go", float(g.input_value("#w-0")) == held, (held, g.input_value("#w-0")))
        open_row(1); ok("bodyweight says so instead of 0", g.input_value("#w-1") == "" and g.get_attribute("#w-1", "placeholder") == "BW" and "0 kg" not in g.inner_text("#row-1"), g.inner_text("#row-1"))
        plus("w:1").click(); ok("and takes extra weight", item(1)["weight"] == 2.5 and g.input_value("#w-1") == "2.5", item(1)["weight"])
        ex_menu(1, "Add a set"); ok("a set more", len(item(1)["setReps"]) == 5 and len(item(1)["targets"]) == 5 and g.locator("#row-1 .set").count() == 5)
        ex_menu(1, "Remove the last set"); ex_menu(1, "Remove the last set"); ok("or fewer", len(item(1)["setReps"]) == 3, item(1)["setReps"])

        # the first time, there is no weight yet
        g, t = seven(last=False)
        g.locator("#row-0 .set-done").click(); g.wait_for_timeout(100)
        ok("without a weight, asks for it first", sets() == 0 and "weight" in toast() and g.evaluate("document.activeElement.id") == "w-0", (sets(), toast(), g.evaluate("document.activeElement.id")))
        g.keyboard.type("60"); iphone_tap(g, "#row-0 .set-done"); ok("and then it counts", sets() == 1 and item()["weight"] == 60, item())
        g.wait_for_timeout(400); g.locator("#row-3 .tick").click(); g.wait_for_timeout(100)
        ok("also with the circle of a closed one", not item(3)["ok"] and opened() == ["3"] and g.evaluate("document.activeElement.id") == "w-3", opened())
        g.keyboard.type("0"); g.wait_for_timeout(400); iphone_tap(g, "#row-3 .tick .tap"); ok("0 is an answer too", item(3)["ok"] and item(3)["weight"] == 0, item(3))
        tick(1); ok("bodyweight needs none", item(1)["ok"])
        save(); g.get_by_role("button", name="I did them all").click(); g.wait_for_timeout(100)
        ok("“I did them all” also asks for missing weights", rec(g, t) is None and opened() == ["4"], opened())
        g, t = seven(last=False); type_into(g, "#w-0", "60"); iphone_tap(g, "#row-0 .tick .tap"); g.wait_for_timeout(400); open_row(0); type_into(g, "#w-0", ""); save(); g.get_by_role("button", name="Save what's ticked").click(); g.wait_for_timeout(100)
        ok("a weight deleted after ticking is asked for again", rec(g, t) is None and opened() == ["0"] and "weight" in toast(), (rec(g, t), toast()))

    # ---------- Half-finished workouts survive ----------
    g, d, n = workout()
    type_into(g, "#w-0", "111"); g.locator("#row-0 .set-done").click(); type_into(g, "#r-0", "1"); g.locator("#w-0").focus()
    menu("Previous day")
    ok("another day opens", g.evaluate("S.draft.date") < d, g.evaluate("S.draft.date"))
    go(g, f"#/log?date={d}")
    ok("half-finished workout survives a look at another day", [g.input_value("#w-0"), g.input_value("#r-0"), sets()] == ["111", "1", 1], [g.input_value("#w-0"), g.input_value("#r-0"), sets()])
    go(g, "#/home"); g.reload(); g.wait_for_timeout(300); go(g, f"#/log?date={d}")
    ok("and survives closing the app", g.input_value("#w-0") == "111", g.input_value("#w-0"))
    g, d, n = workout()
    w0 = g.input_value("#w-0")
    menu("Previous day")
    g.evaluate("""() => { const s = [...S.sessions].reverse().find(x => x.type === 'lift' && x.items.some(i => i.ex === S.programs[0].days[D.wd('%s')].items[0].ex));
        s.items.find(i => i.ex === S.programs[0].days[D.wd('%s')].items[0].ex).weight += 20; saveState() }""" % (d, d))
    go(g, f"#/log?date={d}")
    ok("an untouched workout still gets fresh suggestions", g.input_value("#w-0") != w0, (w0, g.input_value("#w-0")))

    # ---------- Coming back to a workout ----------
    g, t = seven(); tick(0); tick(1); open_row(4); minus("r:4").click(); g.wait_for_timeout(60)
    go(g, "#/home"); hero = g.inner_text(".hero")
    ok("home offers to continue", "Continue" in hero and "2 of 7" in hero and "Start" not in hero, hero)
    ok("and what's left shows its weight, as before starting", "20 kg" in hero and "×" not in hero, hero)
    g.goto(URL); g.wait_for_timeout(400)
    ok("closed by iOS mid-workout: opens where you left it", f"#/log?date={t}" in g.evaluate("location.hash") and opened() == ["4"] and g.input_value("#r-4") == "8", (g.evaluate("location.hash"), opened()))
    q = g.locator("#row-4").bounding_box(); ok("with that exercise in view", q["y"] >= 0 and q["y"] + q["height"] <= g.locator(".savebar").bounding_box()["y"] + 1, q)
    g.go_back(); g.wait_for_timeout(200); ok("and home is one step back", g.evaluate("location.hash") == "#/home", g.evaluate("location.hash"))
    g.evaluate("S.draft.at -= 5 * 3600e3; saveState()"); g.goto("about:blank"); g.goto(URL); g.wait_for_timeout(400)
    ok("hours later it opens on home", g.locator(".hero").count() == 1 and "Continue" in g.inner_text(".hero"), g.evaluate("location.hash"))
    g, t = seven(); g.goto("about:blank"); g.goto(URL); g.wait_for_timeout(400); ok("a workout you only looked at doesn't", g.locator(".hero").count() == 1 and "Start session" in g.inner_text(".hero"))

    # ---------- Saving with exercises left unticked ----------
    g, d, n = workout()
    ok("exercises start unticked", g.locator(".tick.on").count() == 0)
    g.locator("#row-1 .lrow-t").click(); g.wait_for_timeout(400)  # a second tap on the same spot within 0.35 s is ignored on purpose
    for k in range(len(item(1)["setReps"]) - 1): g.locator("#row-1 .set-done").click(); g.wait_for_timeout(30)
    g.wait_for_timeout(400); g.locator("#row-1 .tags label").nth(0).click(); g.wait_for_timeout(100); save()
    ok("asks before saving a partly ticked workout", rec(g, d) is None and f"{n - 1} exercises aren't ticked" in sheet(), sheet())
    g.get_by_text("Keep going").click(); g.wait_for_timeout(50)
    ok("Keep going saves nothing", rec(g, d) is None and sheet() == "")
    save(); g.get_by_role("button", name="Save what's ticked").click(); g.wait_for_timeout(200)
    r = rec(g, d)
    ok("saves only what you ticked", r and len(r["items"]) == 1 and r["items"][0]["tag"] == "easy", r)
    ok("ticks aren't stored in the log", r and not {"ok", "sd", "cur"} & set(r["items"][0]), r and r["items"][0].keys())
    g, t = seven()
    for k in range(2): g.locator("#row-0 .set-done").click(); g.wait_for_timeout(30)
    minus("r:0").click(); tick(1); save()
    ok("an exercise left halfway is mentioned", "2 of 3 sets" in sheet(), sheet())
    g.get_by_role("button", name="Save what's ticked").click(); g.wait_for_timeout(200); r = rec(g, t)
    ok("and the sets you did are saved", [i["setReps"] for i in r["items"]] == [[6, 6], [9, 9, 9, 9]] and r["items"][0]["sets"] == 2 and len(r["items"][0]["targets"]) == 2, r["items"])
    g, d, n = workout(); save()
    ok("an untouched workout isn't saved by one tap", rec(g, d) is None and "Nothing is ticked yet" in sheet(), sheet())
    g.get_by_role("button", name=f"Yes, save all {n}").click(); g.wait_for_timeout(200)
    ok("but you can still say you did it all", len(rec(g, d)["items"]) == n)
    go(g, f"#/history?date={d}"); names = g.evaluate("[...document.querySelectorAll('.hist .hn b')].every((e) => e.scrollWidth <= e.clientWidth + 1)"); ok("a past workout shows whole names, and only says how it felt when it wasn't Solid", names and "olid" not in g.inner_text(".hist"), g.inner_text(".hist")[:200])
    g.get_by_text("Edit this log").click(); g.wait_for_timeout(150)
    ok("editing a saved log: all ticked, all closed", g.locator(".tick.on").count() == n and opened() == [], opened())
    open_row(0); type_into(g, "#w-0", "77.5"); save()
    ok("editing saves without questions", rec(g, d)["items"][0]["weight"] == 77.5 and len(rec(g, d)["items"]) == n)
    ok("and goes back to that workout", g.evaluate("location.hash") == f"#/history?date={d}", g.evaluate("location.hash"))
    g, t = seven()
    for i in range(7): tick(i)
    ok("everything ticked: nothing left open", opened() == [] and "Save session" in g.inner_text(".savebar"), g.inner_text(".savebar"))
    save(); ok("everything ticked: saves straight away", len(rec(g, t)["items"]) == 7 and g.evaluate("location.hash") == "#/home")
    hero = g.inner_text(".hero")
    ok("home says it's done, and what's next", "Done today" in hero and "Full Body A" in hero and "7 exercises" in hero and g.locator(".hero .btn.primary").count() == 0, hero)
    g, d, n = workout()
    g.evaluate("S.draft.items.forEach(i => delete i.ok); delete S.draft.touched; S.draft.items[0].weight = 99; writeState()"); g.reload(); g.wait_for_timeout(300)
    ok("a workout begun in v1.4 opens unticked with its numbers", g.locator(".tick.on").count() == 0 and g.input_value("#w-0") == "99")

    # ---------- Undo ----------
    g, t = seven(); type_into(g, "#w-0", "33"); g.locator("#row-0 .set-done").click(); ex_menu(0, "Remove from today")
    ok("removed from today", len(g.evaluate("S.draft.items")) == 6 and "Squats" in toast(), toast())
    g.locator("#toast button").click(); g.wait_for_timeout(100)
    ok("undo puts it back as it was", len(g.evaluate("S.draft.items")) == 7 and item(0)["ex"] == "squats" and item(0)["weight"] == 33 and sets() == 1 and opened() == ["0"], item(0))
    pid = "m"; go(g, f"#/day?id={pid}&d={g.evaluate('D.wd(D.todayIso())')}"); g.locator("#item-2 .lrow-t").click(); g.wait_for_timeout(60); g.locator("#item-2").get_by_text("Remove").click(); g.wait_for_timeout(80)
    ok("removed from the program", g.evaluate("S.programs[0].days[D.wd(D.todayIso())].items.length") == 6)
    g.locator("#toast button").click(); g.wait_for_timeout(100); ok("undo there too", [i["ex"] for i in g.evaluate("S.programs[0].days[D.wd(D.todayIso())].items")] == [x[0] for x in SEVEN])
    # changing the plan: one line per exercise, and numbers without the keyboard
    plan = lambda i: g.evaluate("i => S.programs[0].days[D.wd(D.todayIso())].items[i]", i); now = lambda: [e[5:] for e in g.evaluate("[...document.querySelectorAll('.lrow.open')].map((e) => e.id)")]
    go(g, "#/home"); go(g, f"#/day?id={pid}&d={g.evaluate('D.wd(D.todayIso())')}")
    ok("a day of the program is a list you can read", now() == [] and "3 × 5–8" in g.inner_text("#item-0") and g.evaluate("document.documentElement.scrollHeight") < 844 * 1.2, (now(), g.inner_text("#item-0"), g.evaluate("document.documentElement.scrollHeight")))
    g.locator("#item-1 .lrow-t").click(); g.wait_for_timeout(60); plus("p:sets").click(); minus("p:min").click(); plus("p:reps").click()
    ok("sets and reps with − and +", [plan(1)[k] for k in ("sets", "min", "reps")] == [5, 7, 13] and "5 × 7–13" in g.inner_text("#item-1") and now() == ["1"], plan(1))
    type_into(g, "#p-min", "15"); iphone_tap(g, "#item-1 [aria-label='Move down']")
    ok("the range stays a range, also when typed", plan(2)["min"] == 15 and plan(2)["reps"] == 15, plan(2))
    ok("moved down, still open", plan(2)["ex"] == "pullups" and plan(1)["ex"] == "dips" and now() == ["2"], [plan(1)["ex"], plan(2)["ex"], now()])
    q = plus("p:sets").bounding_box(); g.mouse.move(q["x"] + 20, q["y"] + 20); g.mouse.down(); g.wait_for_timeout(1500); g.mouse.up(); g.wait_for_timeout(60); ok("holding stops at ten sets, and is saved", plan(2)["sets"] == 10 and g.evaluate("JSON.parse(localStorage.gt_state_v3).programs[0].days[D.wd(D.todayIso())].items[2].sets") == 10, plan(2))
    g.locator("#item-2").get_by_text("Swap").click(); g.wait_for_timeout(100); g.fill("#libq", "chin"); g.locator("#libres .res").first.click(); g.wait_for_timeout(300)
    ok("swapped in its place, with its sets and reps", plan(2)["ex"] != "pullups" and plan(2)["sets"] == 10 and plan(2)["min"] == 15 and len(g.evaluate("S.programs[0].days[D.wd(D.todayIso())].items")) == 7, plan(2))
    go(g, "#/fuel"); g.get_by_text("+500").click(); g.wait_for_timeout(80); g.get_by_text("+250").click(); g.wait_for_timeout(80); g.locator("#toast button").click(); g.wait_for_timeout(80)
    ok("undo a quick add", g.evaluate("S.food[D.todayIso()].kcal") == 500 and "500" in g.inner_text(".kcal .big-n"), g.evaluate("S.food"))

    # ---------- Mark as missed ----------
    g, d, n = workout()
    type_into(g, "#w-0", "111"); g.locator("#row-0 .set-done").click()
    menu("Mark as missed")
    ok("marked as missed", rec(g, d)["type"] == "missed")
    g.locator("#toast button").click(); g.wait_for_timeout(200)
    ok("undo brings the workout back", rec(g, d) is None and d in g.evaluate("location.hash") and g.input_value("#w-0") == "111" and sets() == 1, g.evaluate("location.hash"))
    for i in range(n): tick(i)
    save(); go(g, f"#/log?date={d}"); g.locator("#log-menu").click(); g.wait_for_timeout(60)
    ok("a saved workout can't be marked as missed", "Mark as missed" not in sheet() and "Delete this log" in sheet(), sheet())
    g, t = seven(); g.evaluate("() => { const p = S.programs[0], t = D.todayIso(), y = D.addIso(t, -1); p.days[D.wd(y)] = { ...p.days[D.wd(t)], label: 'Yesterday' }; p.start = y; S.sessions = []; saveState(); location.hash = '#/home' }"); g.wait_for_timeout(200)
    hero, over = g.inner_text(".hero"), g.inner_text(".over") if g.locator(".over").count() else ""
    ok("today comes first, even with yesterday unlogged", "Today" in hero and "Full Body A" in hero and "Yesterday" not in hero, hero)
    ok("and yesterday's is offered next to it", "yesterday" in over.lower() and "Log it" in over, over)
    if over:
        g.locator(".over").get_by_text("Log it").click(); g.wait_for_timeout(200); ok("it opens on its own day", g.evaluate("location.hash") == f"#/log?date={g.evaluate('D.addIso(D.todayIso(), -1)')}", g.evaluate("location.hash")); g.go_back(); g.wait_for_timeout(200)
        g.locator(".over").get_by_text("Skipped").click(); g.wait_for_timeout(200)
        ok("skipping it takes one tap and stays on home", g.evaluate("location.hash") == "#/home" and g.locator(".over").count() == 0 and g.evaluate("S.sessions.map((s) => s.type).join()") == "missed", g.evaluate("S.sessions"))
        g.locator("#toast button").click(); g.wait_for_timeout(200); ok("with undo", g.evaluate("S.sessions.length") == 0 and g.locator(".over").count() == 1)
    g.evaluate("() => { S.programs[0].days[D.wd(D.todayIso())] = { type: 'rest', label: 'Rest', items: [] }; saveState(); render() }"); g.wait_for_timeout(100)
    ok("on a rest day, yesterday's is the main thing", "Yesterday, still to do" in g.inner_text(".hero") and g.locator(".hero").get_by_text("I skipped it").count() == 1, g.inner_text(".hero"))

    # ---------- Typed numbers count even with the keyboard open ----------
    g, d, n = workout()
    type_into(g, "#r-0", "1"); iphone_tap(g, "#row-0 .tick .tap")
    ok("typed reps survive ticking", g.evaluate("S.draft.items[0].setReps[0]") == 1 and item(0)["ok"], item(0)["setReps"])
    g.wait_for_timeout(400); type_into(g, "#w-1", "10"); iphone_tap(g, "#row-1 [data-step='w:1'][data-by='1']")
    step = g.evaluate("stepFor(S.draft.items[1].ex)")
    ok("typed weight survives tapping +", float(g.input_value("#w-1")) == 10 + step, g.input_value("#w-1"))
    type_into(g, "#w-1", "55"); iphone_tap(g, "#row-2 .lrow-t"); ok("and opening another exercise", item(1)["weight"] == 55 and opened() == ["2"], item(1)["weight"])
    type_into(g, "#w-2", "55"); go(g, "#/home"); go(g, f"#/log?date={d}")
    ok("typed weight survives swiping back", g.input_value("#w-2") == "55", g.input_value("#w-2"))
    type_into(g, "#w-2", "61.25"); iphone_tap(g, "#row-1 .lrow-t"); ok("quarter kilos aren't rounded away", "61.25 kg" in g.inner_text("#row-2"), g.inner_text("#row-2"))
    g.locator("text=Add exercise").click(); g.wait_for_timeout(150); type_into(g, "#libq", "curl"); iphone_tap(g, "#libres .res:not(.added)")
    ok("the search field keeps the cursor after adding", g.evaluate("document.activeElement.id") == "libq")

    # ---------- Getting around ----------
    g = phone(); g.evaluate("A.loadDemo()"); go(g, "#/library"); g.evaluate("window.scrollTo(0, 1800)"); g.wait_for_timeout(80); g.locator(".lrow-link").nth(30).click(); g.wait_for_timeout(200)
    ok("a page opens at the top", g.evaluate("scrollY") == 0); g.go_back(); g.wait_for_timeout(200)
    ok("going back keeps your place", abs(g.evaluate("scrollY") - 1800) < 3, g.evaluate("scrollY"))
    g.locator(".lrow-link").nth(30).click(); g.wait_for_timeout(200); g.locator("a.back").click(); g.wait_for_timeout(250)
    ok("also with the arrow at the top", abs(g.evaluate("scrollY") - 1800) < 3 and g.evaluate("location.hash") == "#/library", (g.evaluate("scrollY"), g.evaluate("location.hash")))
    go(g, "#/home"); go(g, "#/progress")
    for r in ("3M", "6M", "1Y"): g.locator("main .chips").get_by_text(r, exact=True).click(); g.wait_for_timeout(60)
    ok("the range changes", "range=1y" in g.evaluate("location.hash") and g.locator("main .chips .on").inner_text() == "1Y")
    g.go_back(); g.wait_for_timeout(200); ok("one swipe back leaves the page, whatever you filtered", g.evaluate("location.hash") == "#/home", g.evaluate("location.hash"))
    ex = g.evaluate("S.programs[0].days.find((d) => d.items?.length).items[0].ex"); go(g, f"#/exercise?id={ex}"); g.evaluate("window.scrollTo(0, 180)"); g.wait_for_timeout(50); y0 = g.evaluate("scrollY")
    g.locator("main .chips").get_by_text("All", exact=True).click(); g.wait_for_timeout(100); ok("changing a chart doesn't move the page", abs(g.evaluate("scrollY") - y0) < 3, (y0, g.evaluate("scrollY")))
    go(g, "#/library?g=Core"); q = g.locator(".chips .on").bounding_box(); ok("the chosen group is in view", 0 <= q["x"] and q["x"] + q["width"] <= 390, q)
    go(g, "#/progress"); g.evaluate("window.scrollTo(0, 900)"); g.wait_for_timeout(60); g.locator("#nav a.on").click(); g.wait_for_timeout(700); ok("tapping the tab you're on goes to the top", g.evaluate("scrollY") == 0, g.evaluate("scrollY"))
    t0 = g.evaluate("performance.now()"); g.reload(wait_until="commit"); g.wait_for_selector("#nav a"); g.wait_for_timeout(60)
    ok("no logo in the way when it opens", g.evaluate("(() => { const s = document.getElementById('splash'); return !s || getComputedStyle(s).pointerEvents === 'none' })()"))

    # panels
    g, d, n = workout(); ex = lambda: (open_row(0), g.locator("#row-0 .lrow-b .ib").click(), g.wait_for_timeout(450), g.locator(".sheet").bounding_box())
    q = ex()[-1]; finger(g, 195, q["y"] + 10, q["y"] + 40); g.wait_for_timeout(350); ok("a short pull lets the panel go back", sheet() != "" and abs(g.locator(".sheet").bounding_box()["y"] - q["y"]) < 2, g.locator(".sheet").count())
    finger(g, 195, q["y"] + 10, q["y"] + 200); ok("pulling a panel down closes it", sheet() == "", sheet()); g.wait_for_timeout(300); ok("and it leaves nothing behind", g.locator(".sheet").count() == 0 and not g.evaluate("document.body.classList.contains('sheet-open')"))
    q = ex()[-1]; finger(g, 195, q["y"] + 60, q["y"] + 130, steps=3, ms=8); ok("a quick flick is enough", sheet() == "", sheet())
    g.wait_for_timeout(300); g.locator("text=Add exercise").click(); g.wait_for_timeout(450); g.evaluate("document.querySelector('.sheet-list').scrollTop = 400"); finger(g, 195, 500, 700)
    ok("scrolling a list doesn't close its panel", sheet() != "")
    q = g.locator(".sheet").bounding_box(); finger(g, 120, q["y"] + 20, q["y"] + 260); ok("pulling its title does", sheet() == "", sheet())

    # on an iPhone, in a Safari tab
    IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.3.1 Mobile/15E148 Safari/604.1"
    def iphone(installed):
        c = browser.new_context(viewport={"width": 390, "height": 664}, is_mobile=True, has_touch=True, service_workers="block", user_agent=IPHONE); c.route("https://*.supabase.co/**", lambda r: r.abort())
        c.add_init_script(f"Object.defineProperty(navigator, 'standalone', {{ value: {str(installed).lower()} }})"); g = c.new_page(); g.set_default_timeout(4000); g.goto(URL); g.wait_for_timeout(300); g.evaluate("A.loadDemo()"); g.wait_for_timeout(150); return g
    g = iphone(False); ok("in a Safari tab: says how to install it", "Add to Home Screen" in g.inner_text("main"), g.inner_text("main")[:200])
    if g.locator(".install").count(): g.locator(".install .ib").click()
    g.reload(); g.wait_for_timeout(300); ok("dismissed once, gone for good", "Add to Home Screen" not in g.inner_text("main"))
    g = iphone(True); ok("installed: never", "Add to Home Screen" not in g.inner_text("main"))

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

    # ---------- Sports and days with both ----------
    def week(today, tomorrow="{ type: 'cardio', label: 'Padel', items: [], cardio: { ex: 'padel', min: 90 } }", width=390):
        """A program that starts today, with these two days and rest after them"""
        g = phone(width)
        g.evaluate("""([a, b]) => { S = freshState(); const t = D.todayIso(), day = (x) => new Function('return ' + x)();
            const days = [0,1,2,3,4,5,6].map(() => ({ type: 'rest', label: 'Rest', items: [] }));
            days[D.wd(t)] = day(a); days[D.wd(D.addIso(t, 1))] = day(b);
            S.programs = [{ id: 'mix', name: 'Mix', start: t, weeks: 0, days, createdAt: t }]; saveState(); location.hash = '#/home'; render() }""", [today, tomorrow])
        g.wait_for_timeout(150)
        return g, g.evaluate("D.todayIso()")
    BOTH = "{ type: 'lift', label: 'Run + Arms', sport: { ex: 'run', km: 5 }, items: [{ ex: 'hammer-curls', sets: 3, min: 10, reps: 15 }, { ex: 'skull-crushers', sets: 3, min: 10, reps: 15 }] }"

    # ---------- The first days, with nothing logged ----------
    PADEL = "{ type: 'cardio', label: 'Padel', items: [], cardio: { ex: 'padel', min: 90 } }"
    g, t = week(PADEL, "{ type: 'rest', label: 'Rest', items: [] }"); home = g.inner_text("main")
    ok("home has no empty charts", g.locator("main .tile.hero").count() == 1 and "Weekly volume" not in home, home[:400])
    ok("a sport isn't named twice", "90 min" in g.inner_text(".hero") and g.inner_text(".hero").count("Padel") == 1, g.inner_text(".hero"))
    go(g, "#/plan"); ok("nor in the plan", "Today, 90 min" in g.inner_text("main") and g.inner_text("main").count("Padel") == 1, g.inner_text("main")[:300])
    go(g, "#/progress"); prog = g.inner_text("main"); ok("progress says what will be there, and nothing else", "first session" in prog and "—" not in prog and not g.locator("main svg.chart, main .heat, main .chip").count() and g.locator("main .btn").count() == 1, prog[:300])
    g.locator("main .btn").click(); g.wait_for_timeout(100); ok("and takes you there", g.evaluate("location.hash") == f"#/log?date={t}", g.evaluate("location.hash"))
    g.locator(".savebar .btn").click(); g.wait_for_timeout(150); go(g, "#/progress"); prog = g.inner_text("main")
    ok("with only sports logged: charts for those, no empty ones for lifting", "Consistency" in prog and "Volume lifted" not in prog and "—" not in prog, prog[:500])

    g, t = seven(last=False); hero = g.evaluate("location.hash = '#/home'") and g.wait_for_timeout(150) or g.inner_text(".hero")
    ok("before the first time it lists sets and reps, not a mix", "4 × 8" in hero and "BW" not in hero, hero)
    go(g, f"#/log?date={t}"); head = g.evaluate("(() => { const a = document.querySelector('#row-0 .lrow-t b').getBoundingClientRect(), c = document.querySelector('#row-0 .tick').getBoundingClientRect(); return Math.abs(a.top + a.height / 2 - c.top - c.height / 2) })()")
    ok("a name without a second line is level with its circle", head < 3, head)
    tap = lambda s: (g.locator(s).click(), g.wait_for_timeout(120)); tap("#row-0 .set-done"); asked = toast(); g.keyboard.type("90"); g.wait_for_timeout(60)
    ok("asking for the weight goes away as you type it", "weight" in asked and toast() == "", (asked, toast()))
    tap("#row-0 .set-done"); ok("and the set counts", item()["sd"][0] and item()["weight"] == 90, item())
    go(g, "#/exercise?id=ohp-db"); ex = g.inner_text("main"); ok("an exercise you never did has no empty chart", "First time" in ex and "—" not in ex and not g.locator("main .chip").count(), ex)
    g.evaluate("() => { const p = S.programs[0], t = D.todayIso(), w = D.addIso(t, -2); p.days[D.wd(w)] = { ...p.days[D.wd(t)], label: 'Upper' }; p.start = w; S.draft = null; S.drafts = {}; saveState(); location.hash = '#/home'; render() }"); g.wait_for_timeout(100)
    today = g.inner_text(".hero-title"); go(g, "#/progress"); ok("progress offers the same session as home", g.inner_text("main .btn") == f"Log {today}" == "Log Full Body A", (g.inner_text("main .btn"), today)); go(g, "#/home")
    if g.locator(".over").count(): ok("an earlier session takes one line", g.evaluate("(() => { const e = document.querySelector('.over small'); return e.getClientRects().length === 1 && e.offsetHeight < 24 })()"), g.inner_text(".over"))

    # the program editor
    g = phone(); g.evaluate("A.startMine()"); g.evaluate("A.createProgram('blank', D.nextMonday(D.todayIso()))"); g.wait_for_timeout(150)
    pid = g.evaluate("S.programs[1].id"); day = lambda i: g.evaluate("i => S.programs[1].days[i]", i)
    seg = lambda t: (g.locator(".seg.wide").get_by_text(t, exact=True).click(), g.wait_for_timeout(100))
    chip = lambda t: (g.locator("main .chips").get_by_text(t, exact=True).click(), g.wait_for_timeout(100))
    go(g, f"#/day?id={pid}&d=1")
    ok("a day can be rest, lift, sport or both", g.locator(".seg.wide > *").all_inner_texts() == ["Rest", "Lift", "Sport", "Both"], g.locator(".seg.wide > *").all_inner_texts())
    seg("Both")
    offered = g.locator("main .chips .chip").all_inner_texts()
    ok("the sports are there", {"Run", "Bike", "Swim", "Walk", "Padel", "Tennis", "Football", "Basketball", "Hiking"} <= set(offered), offered)
    ok("both: a sport and exercises", g.get_by_text("Target distance (km)").count() == 1 and g.get_by_text("Add exercise").count() == 1)
    chip("Padel")
    ok("padel is planned by time only", g.get_by_text("Target time (min)").count() == 1 and g.get_by_text("Target distance (km)").count() == 0)
    g.locator("#sport-target").fill("75"); g.locator("#sport-target").blur(); g.wait_for_timeout(100)
    ok("and the time is saved", day(1)["type"] == "lift" and day(1)["sport"]["ex"] == "padel" and day(1)["sport"]["min"] == 75, day(1))
    g.get_by_text("Add exercise").click(); g.wait_for_timeout(150); g.fill("#libq", "hammer"); g.locator("#libres .res").first.click(); g.evaluate("A.closeSheet()"); g.wait_for_timeout(100)
    seg("Sport")
    ok("sport only: named after the sport", day(1)["type"] == "cardio" and day(1)["cardio"]["min"] == 75 and day(1)["label"] == "Padel" and g.get_by_text("Add exercise").count() == 0, day(1))
    seg("Both"); ok("going back to both keeps sport and exercises", day(1)["sport"]["min"] == 75 and len(day(1)["items"]) == 1, day(1))
    seg("Lift"); ok("lift only: the sport is out of the plan", "sport" not in day(1) and len(day(1)["items"]) == 1, day(1))
    seg("Both"); ok("and comes back with its time", day(1)["sport"].get("min") == 75, day(1))
    g.fill(".frow.solo input", "Court day"); g.locator(".frow.solo input").blur(); chip("Tennis")
    ok("your own name for the day stays", day(1)["label"] == "Court day" and day(1)["sport"]["ex"] == "tennis", day(1))
    go(g, f"#/day?id={pid}&d=2"); seg("Sport"); ok("a new sport day is a 5K run", day(2)["label"] == "5K Run" and day(2)["cardio"]["km"] == 5, day(2))
    g.get_by_text("New sport").click(); g.wait_for_timeout(150)
    ok("new sport: no muscles or weights asked", "Muscle group" not in g.locator("#sheet-root").inner_text() and "Weight jump" not in g.locator("#sheet-root").inner_text(), g.locator("#sheet-root").inner_text())
    g.fill("#exname", "Surf"); g.get_by_role("button", name="Create sport").click(); g.wait_for_timeout(150)
    ok("new sport is created and chosen", day(2)["cardio"]["ex"] == "c-surf" and day(2)["label"] == "Surf" and g.evaluate("S.library['c-surf'].type + S.library['c-surf'].by") == "cardiotime", day(2))
    go(g, f"#/program?id={pid}"); txt = g.locator(".drows").inner_text()
    ok("the week shows what each day has", "Tennis, 75 min + 1 exercise" in txt and re.search(r"Surf\s+60 min", txt), txt)
    go(g, "#/library?g=Cardio"); ok("the library calls them sports", "Sports" in g.inner_text("main") and "Padel" in g.inner_text("main") and "Cardio" not in g.inner_text("main"))
    g.get_by_role("button", name="New").first.click(); g.wait_for_timeout(100); g.locator("#ext").get_by_text("Sport").click()
    ok("choosing Sport as the type swaps the questions", g.locator("#exg").is_hidden() and g.locator("#exi").is_hidden() and g.locator("#exby").is_visible())
    g.locator("#ext").get_by_text("Weights").click(); ok("and back", g.locator("#exg").is_visible() and g.locator("#exby").is_hidden())
    g.evaluate("A.closeSheet()")

    # a day with both
    g, t = week(BOTH)
    hero = g.inner_text(".hero"); ok("home shows the run and the lifts", "Run" in hero and "5 km" in hero and "Hammer Curls" in hero and "2 exercises" in hero, hero)
    go(g, f"#/log?date={t}")
    ok("the workout has the run and both lifts", g.locator(".lrow").count() == 3 and "0 of 3" in g.inner_text(".savebar"), g.locator(".savebar").inner_text())
    ok("the run comes first", opened() == ["s"], opened())
    type_into(g, "#sp-min", "29"); iphone_tap(g, "[data-step='km'][data-by='1']"); iphone_tap(g, "[data-step='km'][data-by='-1']")
    ok("shows the pace", "5:48 per km" in g.inner_text("#row-s"), g.inner_text("#row-s"))
    type_into(g, "#sp-min", "29"); iphone_tap(g, "#row-s .tick .tap")
    ok("typed time survives ticking the run", g.evaluate("[S.draft.cardio.min, S.draft.cardio.ok].join()") == "29,true" and "1 of 3" in g.inner_text(".savebar"), g.inner_text(".savebar"))
    ok("and says what you ran", "5 km in 29 min" in g.inner_text("#row-s") and opened() == ["0"], g.inner_text("#row-s"))
    save()
    ok("asks about the lifts", "2 exercises aren't ticked" in sheet() and "Hammer Curls" in sheet(), sheet())
    g.get_by_role("button", name="Save what's ticked").click(); g.wait_for_timeout(200); r = rec(g, t)
    ok("only the run is saved", r["type"] == "cardio" and r["cardio"]["km"] == 5 and r["cardio"]["min"] == 29 and "ok" not in r["cardio"], r)
    hero = g.inner_text(".hero"); ok("home says what's left of the day", "Half done" in hero and "Log the lifting" in hero, hero)
    g.locator(".hero .btn").click(); g.wait_for_timeout(200)
    ok("later the same day: the run is ticked, the lifts are waiting", g.locator("#row-s .tick.on").count() == 1 and g.locator(".tick.on").count() == 1 and g.locator(".lrow").count() == 3 and opened() == ["0"], (g.locator(".tick.on").count(), opened()))
    for i in (0, 1): open_row(i); type_into(g, f"#w-{i}", "12.5"); g.wait_for_timeout(350); tick(i)
    save(); r = rec(g, t)
    ok("one log with everything", r["type"] == "lift" and [i["weight"] for i in r["items"]] == [12.5, 12.5] and r["cardio"]["min"] == 29 and g.evaluate("S.sessions.length") == 1, r)
    go(g, f"#/history?date={t}"); txt = g.inner_text("main"); ok("history shows the run and the lifts", "5 km" in txt and "29 min" in txt and "Hammer Curls" in txt, txt)
    go(g, "#/history"); txt = g.inner_text("main"); ok("and sums them up in the list", "2 exercises" in txt and "5 km in 29 min" in txt, txt)
    go(g, f"#/log?date={t}"); tick("s"); save(); g.get_by_role("button", name="Save what's ticked").click(); g.wait_for_timeout(200)
    ok("the run can be taken out of the log", "cardio" not in rec(g, t) and len(rec(g, t)["items"]) == 2, rec(g, t))
    g, t = week(BOTH); go(g, f"#/log?date={t}"); type_into(g, "#sp-km", "7"); g.locator("#row-s .set-done").click(); go(g, "#/home"); g.reload(); g.wait_for_timeout(300); go(g, f"#/log?date={t}")
    ok("a half-finished run survives closing the app", "7 km" in g.inner_text("#row-s") and g.locator("#row-s .tick.on").count() == 1, g.inner_text("#row-s"))
    g, t = week("{ type: 'lift', label: 'Arms', cardio: { ex: 'run', km: 5 }, items: [{ ex: 'hammer-curls', sets: 3, min: 10, reps: 15 }] }"); go(g, f"#/log?date={t}")
    ok("a lift day that was once a run stays a lift day", g.locator("#row-s").count() == 0 and "0 of 1" in g.inner_text(".savebar"))

    # sports measured by time
    g, t = week("{ type: 'cardio', label: 'Padel', items: [], cardio: { ex: 'padel', min: 90 } }")
    ok("home shows the minutes", re.search(r"Padel\s+90 min", g.inner_text(".hero")) and "km" not in g.inner_text(".hero"), g.inner_text(".hero"))
    go(g, f"#/log?date={t}"); txt = g.inner_text("main")
    ok("padel asks for time, not distance", "Distance" not in txt and "per km" not in txt and g.input_value("#sp-min") == "90", txt)
    save(); r = rec(g, t); ok("padel is saved with its time", r["type"] == "cardio" and r["cardio"]["ex"] == "padel" and r["cardio"]["min"] == 90, r)
    go(g, "#/history"); txt = g.inner_text("main"); ok("history shows minutes only", "90 min" in txt and "km" not in txt, txt)
    go(g, f"#/history?date={t}"); ok("also inside", "km" not in g.inner_text("main") and "90 min" in g.inner_text("main"), g.inner_text("main"))

    # your weights don't depend on sports
    g = phone(); held = g.evaluate("""() => { const t = D.todayIso(), start = D.addIso(D.monday(t), -21), out = {};
        const lift = { type: 'lift', label: 'L', items: [{ ex: 'bench', sets: 3, min: 6, reps: 10 }] }, sport = { type: 'cardio', label: 'Padel', items: [], cardio: { ex: 'padel', min: 90 } };
        const log = (d) => ({ id: uid(), date: d, programId: 'p', type: 'lift', label: 'L', items: [{ ex: 'bench', name: 'Bench', sets: 3, reps: 10, setReps: [10, 10, 10], targets: [10, 10, 10], min: 6, max: 10, tag: 'solid', weight: 80, done: true }] });
        const run = (name, days, keep) => { S = freshState(); S.programs = [{ id: 'p', name: 'P', start, weeks: 0, days, createdAt: start }];
          for (let d = start; d < t; d = D.addIso(d, 1)) { const x = keep(dayFor(d).day, d); if (x) S.sessions.push(x); }
          const c = coachContext(t); out[name] = [c.missed, c.rate]; };
        run('sports', [lift, sport, lift, sport, lift, sport, sport], (x, d) => x === lift && log(d));
        run('lifts', [lift, sport, lift, sport, lift, sport, sport], (x, d) => x === sport && { id: uid(), date: d, programId: 'p', type: 'cardio', label: 'Padel', cardio: { ex: 'padel', name: 'Padel', km: 0, min: 90 } });
        const both = { ...lift, sport: { ex: 'run', km: 5 } };
        run('half', [both, both, both, both, both, both, both], (x, d) => ({ id: uid(), date: d, programId: 'p', type: 'cardio', label: 'L', cardio: { ex: 'run', name: 'Run', km: 5, min: 29 } }));
        return out }""")
    ok("skipped sports don't hold your weights", held["sports"][0] == 0, held)
    ok("skipped lifting does", held["lifts"][0] >= 4 and held["lifts"][1] == 0, held)
    ok("a run on its own doesn't count as lifting", held["half"][0] >= 10, held)

    # adding exercises: sports stay out of the lifts
    g, d, n = workout(); g.locator("text=Add exercise").click(); g.wait_for_timeout(150)
    got = find("padel"); txt = g.inner_text("#libres"); ok("padel among the lifts: says where it goes", got == [] and "Padel is a sport" in txt and "No match" not in txt, txt)
    find("natación"); ok("in Spanish too", "Swim is a sport" in g.inner_text("#libres"), g.inner_text("#libres"))
    ok("rowing machines don't get in the way of rows", "is a sport" not in (find("row") and g.inner_text("#libres")))
    for name, group in [("Machine Crunch", "Core"), ("Walking Lunge", "Legs"), ("Cable Curl", "Arms"), ("Lateral Raise Machine", "Shoulders")]:
        find(name); g.locator("#libres .create").click(); g.wait_for_timeout(100)
        ok(f"new exercise “{name}” is a lift", g.evaluate("n => { const e = Object.values(S.library).find((x) => x.name === n); return e.type + e.group }", name) == f"weights{group}", g.evaluate("n => Object.values(S.library).find((x) => x.name === n)", name))

    # a program that is saved but not scheduled
    g, t = week(BOTH)
    g.evaluate("() => { const t = D.todayIso(), s = D.addIso(t, 5); S.programs.push({ ...makeProgram('fullbody3', s, 8), id: 'old', end: D.addIso(s, -1) }); saveState(); render() }")
    ok("a program without dates never takes over", g.evaluate("[0,5,6,12,40].every((i) => programFor(D.addIso(D.todayIso(), i)).id === 'mix')") and "Next:" not in g.inner_text("main"), g.inner_text("main"))
    go(g, "#/plan"); txt = g.inner_text(".progs"); ok("the plan says so", "Saved, not scheduled" in txt.replace("SAVED, NOT SCHEDULED", "Saved, not scheduled") and "Starts" not in txt, txt)
    go(g, "#/program?id=old"); g.get_by_text("12 wk").click(); g.wait_for_timeout(100); ok("changing its length doesn't schedule it", g.evaluate("programFor(D.addIso(D.todayIso(), 6)).id") == "mix")
    g.get_by_role("button", name="Start it today").click(); g.wait_for_timeout(100); g.get_by_role("button", name="Start today").click(); g.wait_for_timeout(150)
    ok("and it can still be started", g.evaluate("programFor(D.todayIso()).id") == "old")

    # an open day follows its program until you touch it
    g = phone(); g.evaluate("A.loadDemo()")
    g.evaluate("() => { S.sessions = []; S.programs.length = 1; S.programs[0].start = D.addIso(D.todayIso(), 5); saveState(); }")
    PLAN = "(ex) => { const p = S.programs[0], t = D.todayIso(); p.start = D.addIso(t, -1); p.days[D.wd(t)] = { type: 'lift', label: 'Arms', items: [{ ex, sets: 3, min: 10, reps: 15 }], sport: { ex: 'run', km: 5 } }; saveState(); render(); }"
    go(g, f"#/log?date={g.evaluate('D.todayIso()')}"); ok("nothing planned is a rest day", "Rest day" in g.inner_text("main"))
    g.evaluate(PLAN, "hammer-curls"); g.wait_for_timeout(100); ok("a program that arrives while the day is open shows up", "Hammer Curls" in g.inner_text("main"), g.inner_text("main")[:120])
    g.evaluate(PLAN, "skull-crushers"); g.wait_for_timeout(100); ok("so does a change to it", "Skull Crushers" in g.inner_text("main"), g.inner_text("main")[:200])
    g.evaluate("S.draft.cardio.min = 31; touch()"); g.evaluate(PLAN, "hammer-curls"); g.wait_for_timeout(100)
    ok("but never over what you typed", g.input_value("#sp-min") == "31" and "Skull Crushers" in g.inner_text("main"), g.inner_text("main")[:200])

    # ---------- The look (1.8): one design, dark and light ----------
    page = open(os.path.join(ROOT, "index.html"), encoding="utf8").read()
    css = re.sub(r"@font-face \{.*?\}\n", "", "".join(re.findall(r"<style>(.*?)</style>", page, re.S)), flags=re.S)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    sizes = set(re.findall(r"--fs-\d+: (\d+px)", css)); loose = re.findall(r"font-size: (?!var\(--fs-)[^;]+", css)
    ok("at most eight text sizes", len(sizes) <= 8 and not loose, (sizes, loose))
    weights = set(re.findall(r"font-weight: ([\w-]+)", css)) | set(re.findall(r'font-weight="(\w+)"', page))
    ok("no heavy weights", weights <= {"400", "500", "600"}, weights)
    off = [m for m in re.findall(r"(?<![\w-])(?:padding|margin|gap|(?:padding|margin)-\w+): ([^;}]+)", css) for n in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)px", m) if float(n) % 4 and float(n) > 2]
    ok("spacing sits on the 4 px grid", not off, off)
    ok("no glow, glass or coloured gradients", not re.search(r"radial-gradient|backdrop-filter|box-shadow|linear-gradient\((?![^;]*(?:transparent))", css) and "linearGradient" not in page)
    ok("one look and one font", "data-look" not in page and page.count("@font-face") == 1 and "Barlow" not in page and "Sora" not in page, page.count("@font-face"))
    ok("the app is at least a third smaller than 1.7", len(page) < 515450 * 0.67, len(page))
    ok("all in one language", not re.search(r"\bPeso\b|\bSeries\b", page), re.findall(r".{20}\b(?:Peso|Series)\b.{20}", page)[:3])

    mode = lambda: g.evaluate("[document.documentElement.dataset.mode, getComputedStyle(document.body).backgroundColor, document.querySelector('meta[name=theme-color]').content]")
    for phone_is in ["dark", "light"]:
        g = phone(color_scheme=phone_is); a = mode()
        ok(f"Auto: a {phone_is} phone gets the {phone_is} version, also on the welcome screen", a[0] == phone_is, a)
    g = phone(color_scheme="light"); g.evaluate("A.loadDemo()"); g.wait_for_timeout(100); day = mode()
    g.emulate_media(color_scheme="dark"); g.wait_for_timeout(100); night = mode()
    ok("Auto: changes by itself when the phone does", day[0] == "light" and night[0] == "dark" and day[1] != night[1], (day, night))
    ok("the browser bar is dark in both, like the header under it", day[2] == night[2] == "#0b0c0e", (day, night))
    go(g, "#/me"); g.get_by_role("button", name="Light", exact=True).click(); g.wait_for_timeout(100); a = mode()
    ok("you can choose Light", a[0] == "light" and g.locator(".look .on").inner_text() == "Light", a)
    g.goto("about:blank"); g.goto(URL); g.wait_for_timeout(300); ok("and it stays chosen", mode()[0] == "light", mode())
    g.route(URL, lambda r: r.fulfill(body=page[:page.index('<div id="app">')] + "</body></html>", content_type="text/html")); g.goto("about:blank"); g.goto(URL)
    ok("no flash of the other version while it opens", g.evaluate("document.documentElement.dataset.mode") == "light", g.evaluate("document.documentElement.dataset.mode"))
    g = phone(color_scheme="light"); g.evaluate("""() => { const s = seedDemo(); s.settings = { name: 'Alex', theme: 'bento', kcal: 2600, protein: 150 }; localStorage.setItem('gt_state_v3', JSON.stringify(s)) }"""); g.reload(); g.wait_for_timeout(300)
    ok("coming from 1.7 with another look: starts on Auto, nothing lost", mode()[0] == "light" and g.evaluate("S.settings.mode") == "auto" and g.evaluate("S.sessions.length") > 5, mode())
    ok("the strip under the iPhone's white clock is dark in light mode too", g.evaluate("(() => { const c = getComputedStyle(document.getElementById('edge')).backgroundColor.match(/\\d+/g).map(Number); return Math.max(...c.slice(0, 3)) < 40 })()"))

    # Text you can read: 4.5 to 1 against whatever is behind it
    CONTRAST = """() => { const out = [], P = (c) => { const m = c.match(/[\\d.]+/g).map(Number); return m.length < 4 ? [...m, 1] : m };
        const lum = (c) => { const f = c.slice(0, 3).map((v) => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2] };
        const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
        const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
        while ((n = w.nextNode())) { const e = n.parentElement; if (!n.data.trim() || !e.getClientRects().length || e.closest('#toast, #tip, #splash, script, :disabled')) continue;
          e.scrollIntoView({ block: 'center', inline: 'center' }); const R = document.createRange(); R.selectNodeContents(n); const q = R.getBoundingClientRect(), at = document.elementsFromPoint(q.x + q.width / 2, q.y + q.height / 2), k = at.indexOf(e);
          const s = getComputedStyle(e), svg = !!e.closest('svg'), stack = [], up = []; for (let x = e; x; x = x.parentElement) up.push(x);
          for (const x of k < 0 ? up : at.slice(k)) { const b = P(getComputedStyle(x).backgroundColor); stack.push(b); if (b[3] === 1) break; } // what is really behind it, not only its parents
          const bg = stack.reverse().reduce((a, b) => over(b, a)), fg = over(P(svg ? s.fill : s.color), bg), a = lum(fg), b = lum(bg), r = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
          if (r < 4.5) out.push([n.data.trim().slice(0, 30), r.toFixed(2)]); } return out }"""
    for look in ["dark", "light"]:
        bad = []
        g, d, n = workout(); g.evaluate("k => A.setting('mode', k)", look)
        for h in ["#/home", f"#/log?date={d}", "#/plan", "#/progress", "#/fuel", "#/me", "#/library", "#/exercise?id=bench", "#/history", "#/new-program", "#/backup", "#/fuel?day=y", f"#/history?date={g.evaluate('S.sessions[S.sessions.length - 1].date')}", f"#/program?id={g.evaluate('S.programs[0].id')}", f"#/day?id={g.evaluate('S.programs[0].id')}&d=0"]:
            go(g, h); bad += [(h, *x) for x in g.evaluate(CONTRAST)]
        go(g, f"#/log?date={d}"); tick(0); g.locator("#row-1 .lrow-t").click(); g.wait_for_timeout(100)
        for k in range(20):
            if not g.locator(".set-done").count(): break
            g.locator(".set-done").click(); g.wait_for_timeout(400)
        bad += [("workout", *x) for x in g.evaluate(CONTRAST)]
        A_OPEN = "A.openLibrary('log')"; g.evaluate(A_OPEN); g.wait_for_timeout(400); bad += [("library sheet", *x) for x in g.evaluate(CONTRAST)]
        g = phone(); g.evaluate("k => { S = freshState(); S.settings.mode = k; saveState(); location.hash = '#/home'; render() }", look); g.wait_for_timeout(100)
        for h in ["#/home", "#/plan", "#/progress", "#/fuel", "#/me", "#/history"]:
            go(g, h); bad += [("empty " + h, *x) for x in g.evaluate(CONTRAST)]
        ok(f"{look}: all text is readable", not bad, bad[:12])

    # ---------- Light: the header and the menu keep the dark version's colors (1.10) ----------
    BGS = "() => ['.top', '#nav', '.savebar'].map((x) => document.querySelector(x)).map((e) => e && e.getClientRects().length ? getComputedStyle(e).backgroundColor : '')"
    for width in [390, 320]:
        g, d, n = workout(width); g.evaluate("A.setting('mode', 'dark')"); w0 = g.evaluate(BGS); go(g, "#/home"); h0 = g.evaluate(BGS); go0 = g.evaluate("getComputedStyle(document.querySelector('#nav .go'), '::before').backgroundColor"); base = g.evaluate("getComputedStyle(document.body).backgroundColor")
        g.evaluate("A.setting('mode', 'light')"); go(g, "#/home"); h1 = g.evaluate(BGS); page_bg = g.evaluate("getComputedStyle(document.body).backgroundColor")
        ok(f"{width}: header as dark as the page in dark mode, same menu, same barbell", h1[0] == base == g.evaluate("getComputedStyle(document.getElementById('edge')).backgroundColor") and h1[1] == h0[1] and go0 == g.evaluate("getComputedStyle(document.querySelector('#nav .go'), '::before').backgroundColor") and page_bg != base, (h0, h1, base, page_bg))
        BOX = "x => { const r = document.querySelector(x).getBoundingClientRect(); return [r.top, r.bottom] }"
        band, card = g.evaluate(BOX, ".top"), g.evaluate(BOX, "main > :first-child"); ok(f"{width}: the first card sits over the edge of the header", card[0] >= g.evaluate(BOX, ".top-title")[1] + 8 and card[0] < band[1] - 20 < card[1], (band, card))
        go(g, "#/plan"); band, card = g.evaluate(BOX, ".top"), g.evaluate(BOX, "main > :first-child"); ok(f"{width}: also in Plan", card[0] < band[1] - 20 < card[1], (band, card))
        for h in ["#/progress", "#/fuel"]:
            go(g, h); band, bar_, nxt = g.evaluate(BOX, ".top"), g.evaluate(BOX, "main > :first-child"), g.evaluate(BOX, "main > .tile"); ok(f"{width} {h}: its buttons are inside the header, the page starts under it", bar_[1] <= band[1] - 12 and nxt[0] >= band[1] + 12, (band, bar_, nxt))
        go(g, f"#/log?date={d}"); w1 = g.evaluate(BGS); ok(f"{width}: the workout too, with the Save bar", w1[0] == base and w1[2] == w0[2], (w0, w1))
        ok(f"{width}: the title has room under the header", g.evaluate("document.querySelector('main').getBoundingClientRect().top - document.querySelector('.top').getBoundingClientRect().bottom") >= 16)
    g = phone(1000); g.evaluate("A.loadDemo()"); g.evaluate("A.setting('mode', 'light')"); go(g, "#/home"); ok("on a wide screen the header reaches both edges, with nothing to scroll sideways", g.evaluate("(() => { const s = getComputedStyle(document.querySelector('.top'), '::before'); return s.backgroundColor === getComputedStyle(document.querySelector('.top')).backgroundColor && parseFloat(s.width) >= innerWidth - 1 && document.documentElement.scrollWidth <= innerWidth })()"))
    g = phone(); g.evaluate("A.loadDemo()"); g.evaluate("A.setting('mode', 'light')"); go(g, "#/home"); g.evaluate("Object.defineProperty(window, 'scrollY', { value: -40, configurable: true }); window.dispatchEvent(new Event('scroll'))")
    ok("pulling the page down shows the header's color above it", g.evaluate("getComputedStyle(document.documentElement).backgroundColor") == g.evaluate("getComputedStyle(document.querySelector('.top')).backgroundColor"))

    # ---------- Wording and figures (1.8) ----------
    g = phone(); g.evaluate("A.loadDemo()"); g.wait_for_timeout(100)
    ok("Home is titled with the day, not a greeting", g.inner_text(".top-title") == g.evaluate("D.DAYS_LONG[D.wd(D.todayIso())]") and "Hi," not in g.inner_text("#app"), g.inner_text(".top-title"))
    home = g.inner_text("main"); want = g.evaluate("(() => { const b = buckets('5w').filter((x) => !x.current && x.value > 0).pop(); return fmtInt(b.value) + ' kg' })()")
    ok("the weekly total is written in full, and says what it is", want in home.replace("\n", " ") and "k kg" not in home and "all sets added up" in home, home[-260:])
    go(g, "#/fuel"); ok("the target on the chart reads like the one above it", "Target 2,600" in g.inner_text("main"), g.locator(".ref-l").all_inner_texts())
    for r in ["5w", "3m", "all"]:
        go(g, f"#/progress?range={r}"); txt = g.locator(".consistency").inner_text(); crosses = g.locator(".hm-x").count(); full = g.locator(".hm.done").count()
        ok(f"{r}: done and missed match the grid", f"{full} done, {crosses} missed" in txt, (txt[:120], full, crosses))
    ok("charts: only the current one is blue", g.evaluate("(() => { const b = [...document.querySelectorAll('.bar')], c = (e) => getComputedStyle(e).fill; return new Set(b.filter((e) => !e.classList.contains('cur')).map(c)).size === 1 && b.every((e) => e.classList.contains('cur') || c(e) !== c(b[b.length - 1])) })()"))
    g = phone(); g.evaluate("""() => { S = freshState(); const t = D.todayIso(), start = D.addIso(D.monday(t), 7), days = [0,1,2,3,4,5,6].map((i) => i < 5 ? { type: 'lift', label: 'A', items: [{ ex: 'squats', sets: 3, min: 5, reps: 8 }] } : { type: 'rest', label: 'Rest', items: [] });
        S.programs = [{ id: 'm', name: 'Maintenance', start, weeks: 0, days, createdAt: t }]; saveState(); location.hash = '#/home'; render() }"""); g.wait_for_timeout(150)
    home = g.inner_text("main"); ok("a program that hasn't started says when it does, with no 0/0", "Starts" in home and "Mon" in home and "/0" not in home and "0 sessions" not in home and g.locator(".week").count() == 0, home)

    # ---------- Done, Save and the rep ladder (1.8) ----------
    g, t = seven(); BG = "s => getComputedStyle(document.querySelector(s)).backgroundColor"; BLUE = "s => { const e = document.createElement('i'); e.style.color = 'var(--accent)'; document.querySelector(s).append(e); const c = getComputedStyle(e).color; e.remove(); return c }"; blue = g.evaluate(BLUE, "main"); blue_bar = g.evaluate(BLUE, ".savebar")
    ok("Done is the bright button, Save waits", g.evaluate(BG, "#row-0 .set-done") == blue and g.evaluate(BG, ".savebar .btn") not in (blue, blue_bar), (blue, g.evaluate(BG, "#row-0 .set-done"), g.evaluate(BG, ".savebar .btn")))
    steps = lambda i: g.evaluate("i => { const l = document.querySelector(`#row-${i} .ladder`); return l && [l.children.length, l.querySelectorAll('.on').length, l.classList.contains('up')] }", i)
    ok("the ladder has one step per rep in the range, filled to last time's lowest set", steps(0) == [4, 1, False] and steps(2) == [6, 1, False], (steps(0), steps(2)))
    ok("it says so to VoiceOver", "5 of 8" in (g.locator("#row-0 .ladder").get_attribute("aria-label") or ""), g.locator("#row-0 .ladder").count() and g.locator("#row-0 .ladder").get_attribute("aria-label"))
    for k in range(3): plus("r:0").click(); g.wait_for_timeout(40)
    for i in range(7): tick(i)
    ok("a finished exercise shows today", steps(0)[1] == 2 if steps(0) else False, steps(0))
    ok("everything ticked: now Save is the bright one", g.evaluate(BG, ".savebar .btn") == blue_bar and g.locator(".set-done").count() == 0)
    g.evaluate("() => { S.draft = null; S.at = null; S.sessions.forEach((s) => s.items.forEach((i) => { i.setReps = i.setReps.map(() => i.max) })); saveState(); location.hash = '#/home'; render() }"); g.wait_for_timeout(150)
    rows = g.evaluate("[...document.querySelectorAll('.hero-list .ladder')].map((l) => l.classList.contains('up') && l.querySelectorAll('.on').length === l.children.length)")
    ok("Home: every set at the top last time is a full blue ladder, no arrows", len(rows) == 4 and all(rows) and g.locator(".hero .hl-up, .hero .tag").count() == 0, rows)
    ok("Home says how many go up", "Weight up on 7" in g.inner_text(".hero"), g.inner_text(".hero"))
    go(g, "#/exercise?id=squats"); ok("the exercise page shows the ladder with its numbers", g.locator(".next-s .ladder.big.up i.on").all_inner_texts() == ["5", "6", "7", "8"], g.inner_text(".next-s"))
    g.evaluate("() => { S.sessions.forEach((s) => s.items.forEach((i) => { i.tag = 'max' })); S.sessions.shift(); saveState(); location.hash = '#/home'; render() }"); g.wait_for_timeout(150)
    ok("full but at your limit isn't blue: the weight stays", g.locator(".hero-list .ladder").count() == 4 and g.locator(".hero-list .ladder.up").count() == 0)
    g, t = seven(last=False); ok("no empty ladders before the first time", g.locator(".ladder").count() == 0); go(g, "#/home"); ok("nor on Home", g.locator(".ladder").count() == 0)

    # ---------- The menu and its barbell (1.9) ----------
    menu = lambda: g.locator("#nav").is_visible()
    lit = lambda: g.locator("#nav a.on").all_inner_texts()
    bar = lambda: [g.locator("#nav .go").get_attribute("aria-label"), g.locator("#nav .go").get_attribute("class"), g.locator("#nav .go .ring").count()]
    hash_ = lambda: g.evaluate("location.hash")
    g = phone(); ok("no menu on the welcome screen", not menu()); go(g, "#/backup"); ok("nor on Restore before you start", not menu())
    g, d, n = workout(); pid = g.evaluate("S.programs[0].id"); ok("no menu in the workout: Save is there", not menu() and g.locator(".savebar").is_visible())
    for h, tab in [("#/home", "Home"), ("#/plan", "Plan"), (f"#/program?id={pid}", "Plan"), (f"#/day?id={pid}&d=0", "Plan"), ("#/new-program", "Plan"), ("#/library", "Plan"), ("#/exercise?id=bench&from=library", "Plan"),
                   ("#/progress", "Progress"), ("#/exercise?id=bench", "Progress"), ("#/history", "Progress"), ("#/fuel", "Fuel"), ("#/me", None), ("#/backup", None)]:
        go(g, h); ok(f"{h.split('&')[0]}: the menu is there, on {tab or 'no tab'}", menu() and lit() == ([tab] if tab else []), (menu(), lit()))
        g.evaluate("scrollTo(0, document.body.scrollHeight)"); g.wait_for_timeout(60)
        q = g.evaluate("(() => { const m = document.querySelector('main'), e = [...m.querySelectorAll('a, button, input, textarea, p')].filter((x) => x.getClientRects().length); return [Math.max(...e.map((x) => x.getBoundingClientRect().bottom)), document.getElementById('nav').getBoundingClientRect().top] })()")
        ok(f"{h.split('&')[0]}: the menu covers nothing at the end", q[0] <= q[1], q)
    go(g, f"#/program?id={pid}"); g.locator("#nav a.on").click(); g.wait_for_timeout(150); ok("the lit tab takes you to the top of its section", hash_() == "#/plan", hash_())
    go(g, f"#/day?id={pid}&d=0"); r = g.locator(".lrow-t").count() - 1; g.locator(".lrow-t").nth(r).click(); g.wait_for_timeout(200)
    q = [g.locator(".lrow.open").bounding_box(), g.locator("#nav").bounding_box()]; ok("day editor: the exercise you open isn't behind the menu", q[0]["y"] + q[0]["height"] <= q[1]["y"], q)

    g, t = seven(); go(g, "#/home"); b = bar()
    ok("the barbell offers today's workout", b[0] == "Start Full Body A" and b[2] == 0, b)
    ok("it is the bright button; the one on Home is not", g.evaluate("getComputedStyle(document.querySelector('#nav .go'), '::before').backgroundColor") == g.evaluate(BLUE, "#nav") and g.locator(".hero .btn").count() == 1 and g.locator(".hero .btn.primary").count() == 0)
    q = g.locator("#nav .go").bounding_box(); w = g.locator("#nav").bounding_box(); ok("in the middle, inside the bar, easy to hit", abs(q["x"] + q["width"] / 2 - 195) < 1 and q["y"] >= w["y"] and q["y"] + q["height"] <= w["y"] + w["height"] and q["width"] >= 48 and q["height"] >= 48, (q, w))
    g.locator("#nav .go").click(); g.wait_for_timeout(200); ok("one tap and you're in the workout", hash_() == f"#/log?date={t}" and opened() == ["0"], hash_())
    tick(0); g.wait_for_timeout(300); g.locator("#row-1 .set-done").click(); g.wait_for_timeout(100); type_into(g, "#w-1", "7.5")
    g.locator(".back").click(); g.wait_for_timeout(200); g.locator("#nav a", has_text="Fuel").click(); g.wait_for_timeout(150); b = bar()
    ok("mid-workout, on another screen: the barbell shows how far you are", b[0] == "Continue Full Body A, 1 of 7 done" and b[2] == 1, b)
    g.locator("#nav .go").click(); g.wait_for_timeout(250)
    ok("and takes you back to the same exercise, with everything as it was", hash_() == f"#/log?date={t}" and opened() == ["1"] and sets(1) == 1 and item(0)["ok"] and g.input_value("#w-1") == "7.5", (hash_(), opened()))
    q = g.locator("#row-1").bounding_box(); ok("on screen", q["y"] >= 0 and q["y"] + q["height"] <= g.locator(".savebar").bounding_box()["y"], q)
    ex_menu(1, "See progress"); g.locator("#nav .go").click(); g.wait_for_timeout(250); g.locator(".back").click(); g.wait_for_timeout(200)
    ok("back from there is Home, not a loop", hash_() == "#/home", hash_())
    g.evaluate("S.draft.at = Date.now() - 5 * 3600e3; saveState(); render()"); ok("still there hours later", bar()[2] == 1, bar())
    g.locator("#nav .go").click(); g.wait_for_timeout(200)
    for i in range(1, 7): tick(i)
    save(); g.wait_for_timeout(200); b = bar()
    ok("after saving: done, no longer bright", "done" in b[1].split() and b[0] == "Full Body A, done today", b)
    g.locator("#nav .go").click(); g.wait_for_timeout(200); ok("and it opens what you logged", hash_() == f"#/history?date={t}", hash_())
    menu_edit = g.locator("main .btn").first; menu_edit.click(); g.wait_for_timeout(200); g.locator("#row-0 .lrow-t").click(); g.wait_for_timeout(100); plus("w:0").click(); g.wait_for_timeout(80); g.locator(".back").click(); g.wait_for_timeout(200)
    go(g, "#/home"); ok("changes you haven't saved bring it back to the workout", bar()[0].startswith("Continue") and "done" not in bar()[1].split(), bar())

    REST = "{ type: 'rest', label: 'Rest', items: [] }"
    g, t = week(REST, "{ type: 'lift', label: 'Upper', items: [{ ex: 'db-bench', sets: 3, min: 8, reps: 12 }] }"); tomorrow = g.evaluate("D.addIso(D.todayIso(), 1)")
    b = bar(); g.locator("#nav .go").click(); g.wait_for_timeout(300)
    ok("rest day: says so and offers the next one", "Rest day" in sheet() and "Upper" in sheet() and "omorrow" in sheet() and hash_() == "#/home", (b, sheet()))
    g.locator("#sheet-root").get_by_text("Start it early").click(); g.wait_for_timeout(350); ok("starting it early opens it", hash_() == f"#/log?date={tomorrow}" and not sheet(), (hash_(), sheet()))
    g.locator("#row-0 .lrow-t").click() if opened() != ["0"] else None; type_into(g, "#w-0", "20"); g.locator("#row-0 .set-done").click(); g.wait_for_timeout(80); g.locator(".back").click(); g.wait_for_timeout(200)
    ok("a workout started early is one tap away too", bar()[0].startswith("Continue Upper"), bar())
    g, t = week(REST, "{ type: 'lift', label: 'Upper', items: [{ ex: 'db-bench', sets: 3, min: 8, reps: 12 }] }")
    g.evaluate("() => { const p = S.programs[0], y = D.addIso(D.todayIso(), -1); p.start = y; p.days[D.wd(y)] = { type: 'cardio', label: 'Padel', items: [], cardio: { ex: 'padel', min: 90 } }; saveState(); render() }"); g.locator("#nav .go").click(); g.wait_for_timeout(300)
    ok("rest day with yesterday's not logged: offers both", "Not logged yet: Padel, yesterday" in sheet() and "Log Padel" in sheet() and "Start Upper early" in sheet(), sheet())
    g.locator("#sheet-root").get_by_text("Log Padel").click(); g.wait_for_timeout(350); ok("and opens yesterday's", hash_() == f"#/log?date={g.evaluate('D.addIso(D.todayIso(), -1)')}", hash_())
    g, t = week(BOTH); go(g, f"#/log?date={t}"); type_into(g, "#sp-min", "28"); tick("s"); save(); g.locator("#sheet-root .btn.primary").click(); g.wait_for_timeout(300); go(g, "#/home")
    b = bar(); g.locator("#nav .go").click(); g.wait_for_timeout(200); ok("run logged, weights left: the barbell opens them", "lifting" in b[0] and "done" not in b[1].split() and hash_() == f"#/log?date={t}", (b, hash_()))
    g, t = week(PADEL, REST); b = bar(); g.locator("#nav .go").click(); g.wait_for_timeout(200); ok("a sport day opens the sport", b[0] == "Log Padel" and hash_() == f"#/log?date={t}" and g.locator("#sp-min").count() == 1, (b, hash_()))
    g.evaluate("() => { S = freshState(); saveState(); location.hash = '#/home'; render() }"); g.wait_for_timeout(150); b = bar(); g.locator("#nav .go").click(); g.wait_for_timeout(150); ok("without a program it leads to making one", b[0] == "Create a program" and hash_() == "#/new-program", (b, hash_()))

    # ---------- Reach and touch ----------
    SMALL = """() => { const out = {}; document.querySelectorAll('button:not(:disabled), .chip, .seg > a, .avatar, .btn, .tick, .act label, .next-up, #nav a, #nav button').forEach((e) => {
                    if (!e.offsetParent || e.closest('#toast')) return; e.scrollIntoView({ block: 'center', inline: 'center' });
                    const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
                    const hit = (a, b) => { const t = document.elementFromPoint(a, b); return t && (t === e || e.contains(t)); };
                    if (!hit(x, y - 21.5) || !hit(x, y + 21.5) || r.width < 43.5) out[e.className || e.innerText] = Math.round(r.width) + 'x' + Math.round(r.height); }); return out }"""
    # Words written over two lines, like "Serie-s". Long names may, but nothing in the examples is that long
    SPLIT = """() => { const out = [], w = document.createTreeWalker(document.querySelector('#app'), NodeFilter.SHOW_TEXT); let n;
                    while ((n = w.nextNode())) { if (!n.parentElement.getClientRects().length) continue;
                      for (const m of n.data.matchAll(/[^\\s·×–\\-\\/+,.%]{2,}/g)) { const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
                        if (new Set([...r.getClientRects()].filter((q) => q.width).map((q) => Math.round(q.top))).size > 1) out.push(m[0]); } } return out }"""
    for look in ["dark", "light"]:
        for width in [390, 320]:
            split = []
            g, d, n = workout(width); g.evaluate("k => A.setting('mode', k)", look); g.wait_for_timeout(150)
            box = g.locator(".savebar .btn").bounding_box()
            ok(f"{look} {width}: Save is on screen without scrolling", box and box["y"] + box["height"] <= 844, box)
            g.evaluate("window.scrollTo(0, document.body.scrollHeight)"); g.wait_for_timeout(100)
            last = g.locator(".add-row").bounding_box(); bar = g.locator(".savebar").bounding_box()
            ok(f"{look} {width}: Save covers nothing at the end", last["y"] + last["height"] <= bar["y"], (last, bar))
            for h in [f"#/log?date={d}", "#/home", "#/fuel", "#/progress", "#/plan", "#/library", "#/me", "#/history", "#/backup", "#/new-program", f"#/day?id={g.evaluate('S.programs[0].id')}&d=0"]:
                go(g, h)
                small = g.evaluate(SMALL); split += [(h, x) for x in g.evaluate(SPLIT)]
                ok(f"{look} {width} {h.split('?')[0]}: buttons are at least 44 px", not small, small)
                ok(f"{look} {width} {h.split('?')[0]}: nothing sticks out sideways", g.evaluate("document.documentElement.scrollWidth") == width, g.evaluate("document.documentElement.scrollWidth"))
            g2, t = week(BOTH, width=width); g, keep = g2, g; g.evaluate("k => A.setting('mode', k)", look); g.wait_for_timeout(150)
            for h in [f"#/log?date={t}", f"#/log?date={g.evaluate('D.addIso(D.todayIso(), 1)')}", f"#/day?id=mix&d={g.evaluate('D.wd(D.todayIso())')}", "#/home", "#/program?id=mix"]:
                go(g, h); small = g.evaluate(SMALL); split += [(h, x) for x in g.evaluate(SPLIT)]
                ok(f"{look} {width} both {h.split('?')[0]}: buttons are at least 44 px", not small, small)
                ok(f"{look} {width} both {h.split('?')[0]}: nothing sticks out sideways", g.evaluate("document.documentElement.scrollWidth") == width, g.evaluate("document.documentElement.scrollWidth"))
            ok(f"{look} {width}: no word is split over two lines", not split, split)
    g, t = seven(); go(g, "#/progress"); had = g.inner_text("main"); g.evaluate("() => { S.sessions.pop(); saveState(); render() }"); g.wait_for_timeout(50)
    ok("a streak shows while there is one", "2 in a row" in had and "in a row" not in g.inner_text("main") and "Consistency" in g.inner_text("main"), had[:300])
    g, t = seven(320); g.evaluate("() => { const i = S.sessions[1].items[0]; i.sets = 10; i.setReps = [12,12,12,12,12,12,12,11,10,10]; i.targets = Array(10).fill(10); i.weight = 127.25; saveState() }"); go(g, "#/exercise?id=squats")
    ok("ten sets fit on the smallest phone", g.evaluate("document.documentElement.scrollWidth") == 320, g.evaluate("document.documentElement.scrollWidth"))
    q = g.evaluate("(() => { const t = document.querySelector('.stats3'), r = t.closest('.tile').getBoundingClientRect().right, e = [...t.querySelectorAll('b')].map((b) => { const g = document.createRange(); g.selectNodeContents(b); return g.getBoundingClientRect().right }); return [r, Math.max(...e), t.innerText] })()")
    ok("long weights stay inside their tile, and the change isn't rounded", q[1] <= q[0] - 12 and "107.25 kg" in q[2], q)
    g, d, n = workout()
    for sel in [".sb", ".tick", ".set", ".act label", ".savebar .btn", ".add-row"]:
        ok(f"{sel}: quick taps don't zoom", g.evaluate("s => getComputedStyle(document.querySelector(s)).touchAction", sel) == "manipulation")
    go(g, "#/home")

    def pressed(sel):
        b = g.locator(sel).first; b.scroll_into_view_if_needed(); q = b.bounding_box()
        g.mouse.move(q["x"] + q["width"] / 2, q["y"] + q["height"] / 2); a = b.evaluate("e => getComputedStyle(e).transform + getComputedStyle(e).opacity + getComputedStyle(e).backgroundColor")
        g.mouse.down(); g.wait_for_timeout(250); z = b.evaluate("e => getComputedStyle(e).transform + getComputedStyle(e).opacity + getComputedStyle(e).backgroundColor")
        g.mouse.move(1, 1); g.mouse.up(); return a != z
    for h, sels in [("#/home", [".hero .btn", ".qbtn", "#nav a", "#nav .go", ".tile-link", ".dp"]), (f"#/log?date={d}", [".sb", ".tick", ".set", ".act label", ".lrow-t", ".savebar .btn"]), ("#/library", [".chip", ".lrow-link"]), ("#/me", [".row-link", ".seg button"])]:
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
    ok("weak signal: your data is there", g.locator("main.home .hero").count() == 1)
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
        away = phone(sw="allow"); away.wait_for_function("navigator.serviceWorker.controller"); away.evaluate("A.loadDemo()"); away.wait_for_timeout(150)
        srv.RequestHandlerClass = Next
        g.goto(URL)
        try: g.wait_for_selector("#toast.act.show", timeout=15000)
        except Exception: pass
        ok("new version: says so and offers to reload", "Update ready" in g.inner_text("#toast") and g.evaluate("APP_VERSION") == version[1], g.inner_text("#toast"))
        if g.locator("#toast button").count(): g.locator("#toast button").click(); g.wait_for_timeout(800)
        ok("reload opens the new version", g.evaluate("APP_VERSION") == "99", g.evaluate("APP_VERSION"))
        g.wait_for_timeout(3000); ok("and doesn't offer it again", not g.locator("#toast.show").count())
        # missed the message? The new version takes over when you come back to the app, with your workout as it was
        d = away.evaluate(LIFT_DAY); go(away, f"#/log?date={d}"); type_into(away, "#w-0", "77")
        away.evaluate("navigator.serviceWorker.getRegistration().then((r) => r.update())")
        try: away.wait_for_selector("#toast.act.show", timeout=15000)
        except Exception: pass
        away.locator("#w-0").focus(); away.keyboard.press("Control+A"); away.keyboard.type("88")
        SEEN = "(v) => { Object.defineProperty(document, 'visibilityState', { value: v, configurable: true }); document.dispatchEvent(new Event('visibilitychange')) }"
        away.evaluate(SEEN, "hidden"); away.evaluate(SEEN, "visible"); away.wait_for_timeout(1200)
        ok("coming back to the app: already on the new version", away.evaluate("APP_VERSION") == "99", away.evaluate("APP_VERSION"))
        ok("and nothing you were typing is lost", away.evaluate("location.hash") == f"#/log?date={d}" and away.input_value("#w-0") == "88", (away.evaluate("location.hash"), away.locator("#w-0").count() and away.input_value("#w-0")))
        srv.RequestHandlerClass = Server
    browser.close()

print("ALL PASS" if not fails else f"FAILED ({len(fails)}): {fails}")
raise SystemExit(bool(fails))
