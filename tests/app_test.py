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
    g.evaluate("S.draft.items.forEach(i => delete i.ok); delete S.draft.touched; S.draft.items[0].weight = 99; writeState()"); g.reload(); g.wait_for_timeout(300)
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
    ok("the week shows what each day has", "Tennis, 75 min + 1 exercise" in txt and "Surf, 60 min" in txt, txt)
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
    type_into(g, "#sp-min", "29"); iphone_tap(g, "#row-s .tick")
    ok("typed time survives ticking the run", g.input_value("#sp-min") == "29" and g.evaluate("[S.draft.cardio.min, S.draft.cardio.ok].join()") == "29,true" and "1 of 3" in g.inner_text(".savebar"), g.inner_text(".savebar"))
    ok("shows the pace", "5:48 per km" in g.inner_text("#row-s"), g.inner_text("#row-s"))
    save()
    ok("asks about the lifts", "2 exercises aren't ticked" in sheet() and "Hammer Curls" in sheet(), sheet())
    g.get_by_role("button", name="Save the 1 ticked").click(); g.wait_for_timeout(200); r = rec(g, t)
    ok("only the run is saved", r["type"] == "cardio" and r["cardio"]["km"] == 5 and r["cardio"]["min"] == 29 and "ok" not in r["cardio"], r)
    go(g, f"#/log?date={t}")
    ok("later the same day: the run is ticked, the lifts are waiting", g.locator("#row-s .tick.on").count() == 1 and g.locator(".tick.on").count() == 1 and g.locator(".lrow").count() == 3, g.locator(".tick.on").count())
    for i in (0, 1): type_into(g, f"#w-{i}", "12.5"); g.locator(f"#row-{i} .tick").click()
    save(); r = rec(g, t)
    ok("one log with everything", r["type"] == "lift" and [i["weight"] for i in r["items"]] == [12.5, 12.5] and r["cardio"]["min"] == 29 and g.evaluate("S.sessions.length") == 1, r)
    go(g, f"#/history?date={t}"); txt = g.inner_text("main"); ok("history shows the run and the lifts", "5 km" in txt and "29 min" in txt and "Hammer Curls" in txt, txt)
    go(g, "#/history"); txt = g.inner_text("main"); ok("and sums them up in the list", "2 exercises" in txt and "5 km in 29 min" in txt, txt)
    go(g, f"#/log?date={t}"); g.locator("#row-s .tick").click(); save(); g.get_by_role("button", name="Save the 2 ticked").click(); g.wait_for_timeout(200)
    ok("the run can be taken out of the log", "cardio" not in rec(g, t) and len(rec(g, t)["items"]) == 2, rec(g, t))
    g, t = week(BOTH); go(g, f"#/log?date={t}"); type_into(g, "#sp-km", "7"); g.locator("#row-s .tick").click(); go(g, "#/home"); g.reload(); g.wait_for_timeout(300); go(g, f"#/log?date={t}")
    ok("a half-finished run survives closing the app", g.input_value("#sp-km") == "7" and g.locator("#row-s .tick.on").count() == 1)
    g, t = week("{ type: 'lift', label: 'Arms', cardio: { ex: 'run', km: 5 }, items: [{ ex: 'hammer-curls', sets: 3, min: 10, reps: 15 }] }"); go(g, f"#/log?date={t}")
    ok("a lift day that was once a run stays a lift day", g.locator("#row-s").count() == 0 and "0 of 1" in g.inner_text(".savebar"))

    # sports measured by time
    g, t = week("{ type: 'cardio', label: 'Padel', items: [], cardio: { ex: 'padel', min: 90 } }")
    ok("home shows the minutes", "Padel, 90 min" in g.inner_text(".hero") and "km" not in g.inner_text(".hero"), g.inner_text(".hero"))
    go(g, f"#/log?date={t}"); txt = g.inner_text("main")
    ok("padel asks for time, not distance", "Distance" not in txt and "per km" not in txt and g.get_by_label("Time in minutes").input_value() == "90", txt)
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

    # ---------- Reach and touch ----------
    SMALL = """() => { const out = {}; document.querySelectorAll('button:not(:disabled), .chip, .seg > a, .avatar, .btn').forEach((e) => {
                    if (!e.offsetParent || e.closest('#toast')) return; e.scrollIntoView({ block: 'center', inline: 'center' });
                    const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
                    const hit = (a, b) => { const t = document.elementFromPoint(a, b); return t && (t === e || e.contains(t)); };
                    if (!hit(x, y - 21.5) || !hit(x, y + 21.5) || r.width < 43.5) out[e.className || e.innerText] = Math.round(r.width) + 'x' + Math.round(r.height); }); return out }"""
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
                small = g.evaluate(SMALL)
                ok(f"{look} {width} {h.split('?')[0]}: buttons are at least 44 px", not small, small)
                ok(f"{look} {width} {h.split('?')[0]}: nothing sticks out sideways", g.evaluate("document.documentElement.scrollWidth") == width, g.evaluate("document.documentElement.scrollWidth"))
            g2, t = week(BOTH, width=width); g, keep = g2, g; g.evaluate("k => A.setting('theme', k)", look); g.wait_for_timeout(150)
            for h in [f"#/log?date={t}", f"#/log?date={g.evaluate('D.addIso(D.todayIso(), 1)')}", f"#/day?id=mix&d={g.evaluate('D.wd(D.todayIso())')}", "#/home", "#/program?id=mix"]:
                go(g, h); small = g.evaluate(SMALL)
                ok(f"{look} {width} both {h.split('?')[0]}: buttons are at least 44 px", not small, small)
                ok(f"{look} {width} both {h.split('?')[0]}: nothing sticks out sideways", g.evaluate("document.documentElement.scrollWidth") == width, g.evaluate("document.documentElement.scrollWidth"))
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
