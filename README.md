# Gym tracker

Personal gym and food tracker (PWA, v1.6). Plain HTML, CSS and JavaScript, no build step.

On iPhone: open https://alodoo.github.io/gym-tracker/ in Safari, then Share > Add to Home Screen.

Works offline and without an account. After signing in with Google or email, training and meals sync through Supabase; each person can only read their own data.

- How the app picks your next weight: [docs/coaching-rules.md](docs/coaching-rules.md)
- How to change the app: [CLAUDE.md](CLAUDE.md)

## Tests

```sh
node --test tests/coach.test.mjs      # the coach against its rules
python3 tests/app_test.py             # workout screen, sports, search, touch, opening offline, updates

python3 -m http.server 8124 &         # the sync tests need the site on port 8124
python3 tests/sync_test.py            # several phones against a simulated Supabase
```

The Python tests need Playwright with Chromium.

## Changes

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
