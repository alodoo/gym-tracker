# Gym tracker

Personal gym and food tracker (PWA, v1.10). Plain HTML, CSS and JavaScript, no build step.

On iPhone: open https://alodoo.github.io/gym-tracker/ in Safari, then Share > Add to Home Screen.

Works offline and without an account. After signing in with Google or email, training and meals sync through Supabase; each person can only read their own data.

- How the app picks your next weight: [docs/coaching-rules.md](docs/coaching-rules.md)
- How to change the app: [CLAUDE.md](CLAUDE.md)

## Tests

```sh
node --test tests/coach.test.mjs      # the coach against its rules
python3 tests/app_test.py             # every screen, touch, opening offline, updates
DAY=2027-01-07 python3 tests/app_test.py   # the same, as if it were that day

python3 -m http.server 8124 &         # the sync tests need the site on port 8124
python3 tests/sync_test.py            # several phones against a simulated Supabase
```

The Python tests need Playwright with Chromium.

## Changes

**1.10**
- New light version: white cards on grey, with the header and the menu in the dark version's black. Dark is unchanged.

**1.9**
- The menu stays on every screen except the workout.
- A barbell in the middle of the menu starts today's workout. During one, it shows how far you are and takes you back to the same exercise. On a rest day it offers the next one early, and once you're done it opens what you logged.
- Restore a backup works again on the welcome screen.

**1.8**
- One look, now in dark and light. Auto follows the phone; You > Appearance has Light and Dark too. Logbook and Bento are gone, and the app is about half the size.
- Calmer: no glow or glass, lighter text in fewer sizes, and blue only for the main button, today and what's done.
- The rep ladder shows how far your lowest set got in the rep range. When it's full and blue, the weight goes up.
- In the workout, Done is the bright button. Save turns bright once everything is ticked.
- Home is titled with the day, says when a program starts, and writes the weekly total in full.
- The missed days in Consistency match the grid.
- All labels in English.

**1.7**
- The workout shows one exercise at a time, the rest on one line each. Tap Done after every set: the last one asks how it felt and opens the next exercise.
- − and + change weight and reps, and speed up while held. Tapping a number selects it, so typing replaces it.
- Going back returns to where you were, and a workout reopens at the same exercise.
- Home offers to continue a workout, says what you did after saving it, and keeps today first when an earlier session was never logged.
- Undo for removed exercises, calories and meals.
- The day editor of a program works like the workout, with Swap and Order.
- An exercise asks for its weight before you can tick it, so the coach can use it next time.
- No empty charts in the first days.
- New versions load when you come back to the app.

**1.6**
- A day can have lifting, a sport or both, saved together as one log.
- New sports: hiking, padel, tennis, football and basketball, or add your own. Each is logged by distance and time, or by time only.
- Your weights only depend on lifting days. A skipped run or match no longer holds them back.
- An open day follows changes to the program until you type something in it.
- A program can be saved without being scheduled.

**1.5**
- Exercises start unticked. Tick one when it's done, or tap how the last set felt. Save asks about anything left unticked.
- A half-finished workout survives a look at another day.
- Mark as missed can be undone, and no longer appears on a saved workout.
- Numbers typed with the keyboard still open always count.
- Opens at once on a weak signal. New versions offer a Reload button.
- Exercise search forgives typos and understands Spanish names.
- Save stays on screen, buttons are at least 44 px and react when pressed.

**1.4** Training syncs with the account. **1.3** Google sign-in on the welcome screen. **1.2** Google sign-in. **1.1** First installable version.
