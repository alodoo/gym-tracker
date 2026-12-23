# Gym tracker: guide for Claude

Personal gym and food tracker, used on an iPhone from the home screen, often mid-workout with bad signal. The repo is public and GitHub Pages serves `main`, so **every push to `main` goes live**.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The whole app: styles, data, coach, views, sync, actions. Fonts are embedded, so read it in parts and skip the `@font-face` lines |
| `sw.js` | Opens the app from its saved copy and fetches updates in the background |
| `docs/coaching-rules.md` | How the next weight is chosen. The source of truth for the coach |
| `tests/` | See the README for how to run them |

Inside `index.html`: state is `S` (saved with `saveState()`), pages are `view…()` functions that return HTML, everything a button does is in `A`, and `render()` draws the page.

- **Workout and day editor:** a list of rows with one open. `logRow(k)` draws a workout row, `S.at` remembers the open one (`"s"` is the sport). Sets ticked so far are `it.sd`. A tap redraws only its row.
- **Buttons:** `toggle()` for anything ticked: it is a real switch, which is what makes an iPhone click under your finger. `numBox()` for numbers: its − and + call `A.step(data-step, data-by)` and repeat while held.
- **Moving between pages:** links are normal `#/` links and going back restores the scroll. To close a page from code, call `leave(parent)`. Filters use `A.swap`, which replaces the address, so they don't pile up in the history.

## Rules

- **No build step, no libraries, no paid services.**
- **Never lose what someone typed.** The workout in progress is `S.draft`, others wait in `S.drafts` by date. Call `touch()` after changing it.
- **Coach:** change `docs/coaching-rules.md` first, then the tests, then the code between `COACH:START` and `COACH:END`. That block stays free of `S` and the page.
- **Days:** `type` is `rest`, `lift` or `cardio` (shown as Sport). A day with both is a `lift` day with a `sport`, saved as one `lift` log that carries `cardio`. Read a day's sport with `sportOf(day)`. Sports with `by: "time"` have no distance.
- **Saved, not scheduled:** a program whose `end` is before its `start` (`isParked`). It never runs until someone gives it a date.
- **Logs are snapshots.** Editing or deleting a program never changes a saved workout.
- **Sync:** the table `training` holds one document per person. `rev` must go up by one on every save. Drafts, demo data and the sign-in never sync.
- **No personal data in the repo:** no surnames, emails, user ids, logs or meals. Only the publishable Supabase key belongs in the page.

## Design

- Three looks share one structure: Midnight (`glow`), Logbook (`mono`), Bento (`bento`). Check all three at 390 and 320 px.
- No red or green. Done is filled, missed is hollow or dashed.
- One filled button per screen. On the workout screen it's Save, always visible.
- Touch areas are at least 44 px, and everything reacts when pressed.
- No empty charts or rows of dashes: leave the block out until there is something in it.
- Offer Undo when something can be undone. Ask first when it can't.
- Motion stays quiet: press feedback and sheets only. Nothing animates while logging, switching tabs or reading charts. Respect reduced motion.
- Interface text is in English, with Series, Reps and Peso as labels.

## Releasing

1. Write a failing test, then change the code.
2. Raise `APP_VERSION` in `index.html` and `CACHE` in `sw.js` to the same version. A test checks they match.
3. Run all three test files, and the app tests on another weekday too (`DAY=2027-01-07`): most screens depend on it.
4. Update the README, then push to `main`.

Chrome can't show everything an iPhone does: the keyboard, the notch, double-tap zoom and the installed app need a real phone. WebKitGTK (`webkit2gtk-driver` with Selenium) runs Safari's engine and has caught what Chrome didn't, such as a tapped number losing its selection.
