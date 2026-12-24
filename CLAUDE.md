# Gym tracker: guide for Claude

Personal gym and food tracker, used on an iPhone from the home screen, often mid-workout with bad signal. The repo is public and GitHub Pages serves `main`, so **every push to `main` goes live**.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The whole app: styles, data, coach, views, sync, actions. The font is embedded, so skip the `@font-face` line |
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

- One look, dark and light. `S.settings.mode` is `auto` (follows the phone), `light` or `dark`; `applyMode()` puts it on `<html data-mode>`, and a small script in the head does the same before the first paint. Colors are variables at the top of the styles: change both versions, and check both at 390 and 320 px.
- An iPhone always draws the clock of an installed app in white, so in light mode the strip under it (`#edge`) and the header (`.top`) stay dark. The menu and the Save bar do too: they all take the dark variables, from one rule at the top of the styles.
- On the four main pages in light mode, the first card or row of buttons starts inside the header (`--lap`). A main page that starts with plain text needs the class `bare` on `main`, or that text lands on the dark header.
- Blue text on a light surface uses `--accent-ink`, not `--accent`.
- Blue means the main button, today and what's done. In charts the past is grey and only the current one is blue. Everything else is neutral: no glow, no glass, no gradients.
- No red or green. Done is filled, missed is hollow with a cross. Dashed only means "not done yet".
- Seven text sizes (`--fs-…`), weights 400, 500 and 600, spacing on a 4 px grid. The tests check all three.
- The menu (`drawNav`) is on every page except the workout, where Save has its place. The barbell in the middle is the way to train from any screen: `trainNow()` decides what it does. It is blue until today is done, so no other button that starts or continues a workout is bright.
- Besides the barbell, one bright button per screen at most. In the workout it's Done; Save stays on screen but only turns bright once everything is ticked.
- The rep ladder (`ladder()`) is the app's own sign: one step per rep in the range, filled to the lowest set, blue when the weight goes up. Use it instead of arrows, and leave it out when there is nothing logged.
- Numbers in full with their unit (20,147 kg, not 20k), and say what a total adds up.
- Touch areas are at least 44 px, and everything reacts when pressed.
- No empty charts or rows of dashes: leave the block out until there is something in it.
- Offer Undo when something can be undone. Ask first when it can't.
- Motion stays quiet: press feedback and sheets only. Nothing animates while logging, switching tabs or reading charts. Respect reduced motion.
- Interface text is in English only. Plain labels, no greetings, no hype, no exclamation marks.

## Releasing

1. Write a failing test, then change the code.
2. Raise `APP_VERSION` in `index.html` and `CACHE` in `sw.js` to the same version. A test checks they match.
3. Run all three test files, and the app tests on another weekday too (`DAY=2027-01-07`): most screens depend on it.
4. Update the README, then push to `main`.

Chrome can't show everything an iPhone does: the keyboard, the notch, double-tap zoom and the installed app need a real phone. WebKitGTK (`webkit2gtk-driver` with Selenium) runs Safari's engine and has caught what Chrome didn't, such as a tapped number losing its selection.
