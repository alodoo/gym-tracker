// Checks the coach in index.html against the test cases in docs/coaching-rules.md.
// Run: node --test tests/coach.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const code = html.slice(html.indexOf("/* COACH:START"), html.indexOf("/* COACH:END */"));
assert.ok(code.length > 1000, "coach code not found between COACH:START and COACH:END");
const COACH = new Function(`${code}\nreturn COACH;`)();

const TODAY = "2026-12-14";
const ago = (n) => new Date(Date.parse(`${TODAY}T12:00:00Z`) - n * 86400000).toISOString().slice(0, 10);
const bench = { type: "weights", inc: 2.5 };
const squat = { type: "weights", inc: 5 };
const pullup = { type: "bodyweight", inc: 2.5 };

/* Sessions newest first: [days ago, weight, reps, tag] */
const history = (...rows) => rows.map(([d, weight, setReps, tag = "solid", deload = false]) => ({ date: ago(d), weight, setReps, tag, deload }));
const next = (ex, plan, hist, ctx = {}) => COACH.next({ ex, hist, plan: { sets: plan[0], min: plan[1], max: plan[2] }, iso: TODAY, ctx });
const expect = (s, weight, targets) => assert.deepEqual([s.weight, s.targets], [weight, targets], s.why);

/* ---------- The numbered cases in the rules ---------- */
test("case 1: every set at the top, Solid → add weight, back to the bottom", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [10, 10, 10]])), 82.5, [6, 6, 6]);
});
test("case 2: every set at the top, Max → same again once more", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [10, 10, 10], "max"])), 80, [10, 10, 10]);
});
test("case 3: below the top, Solid → +1 rep per set", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [9, 8, 7]])), 80, [10, 9, 8]);
});
test("case 4: below the top, Easy → +2 reps per set, capped at the top", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [9, 8, 7], "easy"])), 80, [10, 10, 9]);
});
test("case 5: two sets under the range → one jump lighter", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [6, 5, 4]])), 77.5, [6, 6, 6]);
});
test("case 6: a jump over 7.5% starts 2 reps below the range", () => {
  expect(next(bench, [4, 8, 12], history([3, 25, [12, 12, 12, 12]])), 27.5, [6, 6, 6, 6]);
});
test("case 6: the note explains why the reps start under the range", () => {
  const big = next(bench, [5, 4, 6], history([3, 25, [6, 6, 6, 6, 6]])), small = next(bench, [3, 6, 10], history([3, 80, [10, 10, 10]]));
  assert.deepEqual([big.weight, big.targets[0]], [27.5, 3]);
  assert.match(big.why, /big jump, so start at 3 reps/);
  assert.doesNotMatch(small.why, /big jump/);
});
test("case 6: the session after a big jump doesn't drop the weight", () => {
  const s = next(bench, [4, 8, 12], history([3, 27.5, [6, 6, 6, 6]], [6, 25, [12, 12, 12, 12]]));
  expect(s, 27.5, [7, 7, 7, 7]);
});
test("case 7: a drop of 3 reps counts as Max even if tagged Easy", () => {
  expect(next(bench, [3, 8, 12], history([3, 70, [11, 10, 8], "easy"])), 70, [12, 11, 9]);
});
test("case 8: 3 sessions without progress → 10% lighter, smaller jumps from then on", () => {
  const same = [5, 5, 5];
  const s = next(squat, [3, 4, 8], history([2, 100, same], [4, 100, same], [7, 100, same], [9, 100, same]));
  expect(s, 90, [4, 4, 4]);
  assert.equal(s.kind, "stall");
  assert.equal(COACH.incOf({ ...squat, stalls: [TODAY] }), 2.5);
});
test("case 9: warm-up sets", { todo: "not built yet" });
test("case 10: two main lifts stalled → deload at the same weight, half the sets", () => {
  const deload = COACH.deloadState({ iso: TODAY, weekNo: 3, stalledMain: 2 });
  assert.equal(deload.active, true);
  const same = [5, 5, 5, 5];
  const s = next(squat, [4, 4, 8], history([2, 100, same], [4, 100, same], [7, 100, same], [9, 100, same]), { deload });
  expect(s, 100, [4, 4]);
});
test("case 11: calorie suggestion from the weight trend", { todo: "not built yet" });
test("case 12: 25 days off → 10% lighter, bottom of the range", () => {
  expect(next(squat, [3, 4, 8], history([25, 100, [8, 8, 8]])), 90, [4, 4, 4]);
});
test("case 13: 15 days off → repeat last time", () => {
  expect(next(bench, [3, 6, 10], history([15, 80, [10, 9, 8]])), 80, [10, 9, 8]);
});

/* ---------- The rest of the rules ---------- */
test("Max at the top twice in a row → add weight", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [10, 10, 10], "max"], [6, 80, [10, 10, 10], "max"])), 82.5, [6, 6, 6]);
});
test("a skipped tag counts as Solid", () => {
  const h = history([3, 80, [10, 10, 10]]);
  delete h[0].tag;
  expect(next(bench, [3, 6, 10], h), 82.5, [6, 6, 6]);
});
test("ranges topping out at 8 or less: a drop of 2 reps counts as Max", () => {
  assert.equal(COACH.effTag({ setReps: [8, 7, 6], tag: "easy" }, 8), "max");
  assert.equal(COACH.effTag({ setReps: [12, 11, 10], tag: "easy" }, 12), "easy");
});
test("slipped sessions → repeat last time", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [10, 10, 10]]), { rate: 0.5, missed: 2 }), 80, [10, 10, 10]);
});
test("one slipped session changes nothing", () => {
  expect(next(bench, [3, 6, 10], history([3, 80, [10, 10, 10]]), { rate: 0.5, missed: 1 }), 82.5, [6, 6, 6]);
});
test("eating under target → a stall takes 4 sessions instead of 3", () => {
  const same = [7, 7, 7];
  const three = history([2, 80, same], [4, 80, same], [7, 80, same], [9, 80, same]);
  assert.notEqual(next(bench, [3, 6, 10], three, { deficit: true }).kind, "stall");
  assert.equal(next(bench, [3, 6, 10], [...three, ...history([11, 80, same])], { deficit: true }).kind, "stall");
});
test("second stall within 8 weeks → hold and suggest a change", () => {
  const same = [7, 7, 7];
  const s = next({ ...bench, stalls: [ago(30)] }, [3, 6, 10], history([2, 80, same], [4, 80, same], [7, 80, same], [9, 80, same]));
  assert.equal(s.kind, "stall2");
  assert.equal(s.weight, 80);
});
test("deload every 6th week, not in between", () => {
  assert.equal(COACH.deloadState({ iso: TODAY, weekNo: 6 }).active, true);
  assert.equal(COACH.deloadState({ iso: TODAY, weekNo: 5 }).active, false);
});
test("deload early when most of the week was Max", () => {
  assert.equal(COACH.deloadState({ iso: TODAY, weekNo: 3, maxCount: 6, maxShare: 0.6 }).active, true);
  assert.equal(COACH.deloadState({ iso: TODAY, weekNo: 3, maxCount: 6, maxShare: 0.5 }).active, false);
});
test("after a deload, progress resumes from the last normal session", () => {
  expect(next(bench, [4, 6, 10], history([3, 80, [6, 6], "easy", true], [8, 80, [10, 10, 10, 10]])), 82.5, [6, 6, 6, 6]);
});
test("first time: no weight for lifts, bodyweight for pull-ups", () => {
  expect(next(bench, [3, 6, 10], []), null, [6, 6, 6]);
  expect(next(pullup, [3, 5, 8], []), 0, [5, 5, 5]);
});
test("bodyweight at the top → add weight on a belt", () => {
  assert.equal(next(pullup, [3, 5, 8], history([3, 0, [8, 8, 8]])).weight, 2.5);
});
