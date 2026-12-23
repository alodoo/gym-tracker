# Coaching rules

These rules decide what the app tells you to lift next session. They are written for one experienced lifter, and every number is a default.

`tests/coach.test.mjs` checks the code against the test cases at the end. If they disagree, either the code or this page is wrong.

**Built:** logging, progression, stalls and deloads. **Not built yet:** warm-up sets, program generation, goal tracking, waist, and a list of the weights your gym has.

## Scope

- **Progression:** double progression, checked against an effort tag.
- **Logging:** weight and reps on every set, plus one effort tap per exercise.
- **Not covered:** cardio, nutrition plans, injuries.

## Logging

| What | When | Required |
| --- | --- | --- |
| Weight and reps | Every working set | Yes |
| Effort tag: Easy, Solid or Max | Last set of each exercise | No, a skipped tag counts as Solid |
| Body weight (kg) | Mornings, before eating | No |
| Waist (cm, at the navel) | Once a week | No |

**Effort tags:**

- **Easy:** 3 or more reps left in the tank (RIR 3+).
- **Solid:** 1 to 2 reps left (RIR 1–2). This is the target.
- **Max:** no reps left, or a rep failed.

**Ticks:** exercises start unticked. You can tick them set by set, and the last set asks for the tag, which ticks the exercise. One tap on its circle ticks it whole, as planned, and counts as Solid. Only ticked exercises are logged, unless you say you did them all. An exercise left halfway logs the sets you ticked.

**No weight, no history:** a weighted exercise logged without a weight can't be used for the next suggestion, so the app asks for it before it lets you tick (0 is a valid answer).

**Rep drop-off check:** the app also reads the reps themselves. If reps fall by 3 or more from the first to the last set at the same weight (2 or more when the range tops out at 8 or below), it treats the exercise as Max, whatever the tag says. Example: 11, 10, 8 tagged Easy counts as Max.

## Progression

Each exercise has a rep range and a load. The app adds reps first, then adds load once every working set reaches the top of the range.

After each session, the app checks the working sets against these rules in order and applies the first one that matches:

| # | Condition | Next session |
| --- | --- | --- |
| 1 | 2 or more sets below the bottom of the range | Drop the load by one increment; target the bottom of the range |
| 2 | All sets at the top of the range, tagged Easy or Solid | Add one increment; target the bottom of the range |
| 3 | All sets at the top, tagged Max | Same load and reps once more; if hit again, apply rule 2 |
| 4 | Not all sets at the top, tagged Easy | Same load; +2 reps on each set below the top, capped at the top |
| 5 | Not all sets at the top, tagged Solid or Max | Same load; +1 rep on each set below the top, capped at the top |

**Big jumps:** when one increment adds more than 7.5% to the load (common with dumbbells, such as 25 to 27.5 kg), the new target is the bottom of the range minus 2 reps, never below half the top. That can be under the range on the screen, so the note says it is a big jump. Rule 1 is skipped for the first session after the jump.

**Progress** means a higher load, or the same load with more total reps than last time. The stall rules use this definition.

**Checked before rules 1–5:**

- More than 21 days since the exercise was last done: drop 10% and target the bottom of the range.
- 13 to 21 days since: repeat the last session's weight and reps.
- Fewer than 60% of scheduled lifting sessions done in the last 14 days, with 2 or more missed: repeat the last session's weight and reps. Sports don't count here, done or missed: a cancelled padel match never holds your weights. On a day with both, only the lifting counts.
- A scheduled session more than 2 days old with no log counts as missed.

## Weight increments

Each exercise stores its own increment. Weights that drop by 10% round down to a loadable one.

| Equipment | Default increment | After the first stall |
| --- | --- | --- |
| Barbell, lower body (squat, deadlift, hip thrust) | +5 kg | +2.5 kg |
| Barbell, upper body (bench, overhead press, row) | +2.5 kg | +1.25 kg with micro plates (not built yet) |
| Dumbbells | +2 kg | Same |
| Machines and cables | +2.5 kg, or your own | Same |
| Bodyweight (pull-ups, dips) | Reps to the top, then +2.5 kg on a belt | Same |
| Isolation (raises, curls, extensions) | +1 kg | Same |

## Stalls and deloads

An exercise is stalled after 3 sessions in a row without progress (4 while eating under target).

**When an exercise stalls:**

1. First stall: drop the load 10%, rounded to a loadable weight, and build back up with the normal rules. The increment also drops to its "after the first stall" value.
2. Second stall on the same exercise within 8 weeks: the app suggests a new rep range (for example 6–10 to 8–12) or a close variation. You pick.
3. Two or more main lifts (weights with a jump of 2.5 kg or more) stalled at the same time: no individual drops. The app starts a deload instead.

**Deloads:**

- **Scheduled:** every 6th week of the program.
- **Triggered early:** 2 or more main lifts stalled, or Max tags on more than half of the last 7 days' exercises (with at least 4 logged).
- **Deload week:** same exercises and loads, half the sets, every set stopped at Easy. Progression is paused that week.
- **After the deload:** the app resumes from the last normal session.

**Eating under target** means a 7-day average below 90% of the calorie target, with at least 3 days logged.

## Not built yet

### Warm-up sets

A warm-up ramp for barbell compounds and for the first exercise of each session when the working load is over 40 kg. Warm-up sets never count for progression.

| Set | Load (% of working load) | Reps |
| --- | --- | --- |
| 1 | Empty bar (20 kg) | 10 |
| 2 | 50% | 5 |
| 3 | 70% | 3 |
| 4 | 85% | 1–2 |

- Loads round to the nearest loadable weight, and the app shows the plates per side.
- A set within 10 kg of the previous one is dropped.
- A second exercise for the same muscle gets only sets 3 and 4.
- Isolation exercises get no warm-up.

### Program generation

A 6-week block (5 training weeks plus a deload) from six inputs: days per week, session length, goal (strength, size or both), priority muscles, available equipment and exercises to avoid. Everything it generates can be edited.

| Days | Split |
| --- | --- |
| 2–3 | Full body, alternating A and B sessions |
| 4 | Upper and lower, twice |
| 5 | Upper, lower, push, pull, legs |
| 6 | Push, pull, legs, twice |

| Exercise type | Strength | Size | Both |
| --- | --- | --- | --- |
| Main compounds (squat, bench, deadlift, overhead press, row) | 3–6 | 6–10 | 4–8 |
| Secondary compounds | 6–8 | 8–12 | 6–10 |
| Isolation | 10–15 | 12–20 | 10–15 |

- Weekly working sets per muscle: 10–12 by default, 14–18 for priority muscles, 6 for muscles you only want to maintain.
- Exercises per session: 4 for 45 min, 5 for 60 min, 6 for 75 min, 7 for 90 min. 3 sets per exercise by default.
- Order: main compound first, priority muscles early, isolation last.
- Rest: 2–3 min for compounds, 2 min for secondary compounds, 60–90 s for isolation.
- After each block, main lifts stay. Accessories that stalled twice are swapped for a variation.

### Body weight and goal tracking

The app compares the weekly average of the morning weigh-ins with the target rate for the goal. Single days are ignored, and a week with fewer than 4 weigh-ins gets no suggestion.

| Goal | Target change in weekly average | Example at 80 kg |
| --- | --- | --- |
| Gain (lean) | +0.5 to 1% of body weight per month | +0.4 to 0.8 kg a month |
| Recomp | Flat, within ±0.5 kg over a month | 79.5 to 80.5 kg |
| Cut | −0.5 to 1% of body weight per week | −0.4 to 0.8 kg a week |

- **Calorie suggestion:** when the 2-week trend sits outside the target, suggest +150 or −150 kcal a day. At most one change every 2 weeks.
- **Waist check:** in Gain mode, if the waist grows 2 cm or more over 4 weeks, suggest slowing the gain by 150 kcal a day.

## Test cases

| # | Last session | Tag | Expected next session |
| --- | --- | --- | --- |
| 1 | Bench 80 kg, range 6–10: 10, 10, 10 | Solid | 82.5 kg, target 6, 6, 6 (rule 2) |
| 2 | Bench 80 kg, range 6–10: 10, 10, 10 | Max | 80 kg, target 10, 10, 10 again (rule 3) |
| 3 | Bench 80 kg, range 6–10: 9, 8, 7 | Solid | 80 kg, target 10, 9, 8 (rule 5) |
| 4 | Bench 80 kg, range 6–10: 9, 8, 7 | Easy | 80 kg, target 10, 10, 9 (rule 4, capped at 10) |
| 5 | Bench 80 kg, range 6–10: 6, 5, 4 | Solid | 77.5 kg, target 6, 6, 6 (rule 1) |
| 6 | Dumbbell shoulder press 25 kg, 2.5 kg jumps, range 8–12: 12, 12, 12, 12 | Solid | 27.5 kg, target 6 on each set; rule 1 skipped next session (big jump) |
| 7 | Row 70 kg, range 8–12: 11, 10, 8 | Easy | Counted as Max (drop-off of 3): 70 kg, target 12, 11, 9 (rule 5) |
| 8 | Squat 100 kg: no progress for 3 sessions, not eating under target | Any | First stall: 90 kg, increment now 2.5 kg |
| 9 | Squat 100 kg working load | — | Not built yet. Warm-up: 20 kg × 10, 50 kg × 5, 70 kg × 3, 85 kg × 1–2 |
| 10 | Squat and bench both stall in the same week | Any | No 10% drops; deload at the same loads, half the sets |
| 11 | Gain goal, weekly averages 80.0, 80.0, 80.1 kg | — | Not built yet. Below target for 2 weeks: suggest +150 kcal a day |
| 12 | Squat 100 kg, range 4–8, last done 25 days ago | Any | 90 kg, target 4 on each set |
| 13 | Bench 80 kg, range 6–10: 10, 9, 8, last done 15 days ago | Solid | 80 kg, target 10, 9, 8 again |
