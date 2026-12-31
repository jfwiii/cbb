import assert from "node:assert";
import fs from "node:fs";
import test from "node:test";
import { START, actual, gameOf, graded, optimize, publicReach, rules, slotsOf } from "../site/lib/pool.mjs";

const d = JSON.parse(fs.readFileSync(new URL("../data/tournament/d1-2026.json", import.meta.url)));
const slots = slotsOf(d), slot = (n) => slots.findIndex((s) => s.teams.some((t) => d.teams[t].name === n));
const points = [1, 2, 4, 8, 16, 32], sims = 800;
const real = (p) => { for (let r = 1; r < 6; r++) for (let g = START[r]; g < (START[r + 1] ?? 63); g++) assert.ok([0, 1].includes([p[START[r - 1] + 2 * (g - START[r])], p[START[r - 1] + 2 * (g - START[r]) + 1]].indexOf(p[g])), `game ${g}`); };

test("the bracket's slots pair 1 with 16 down to 2 with 15", () => {
  assert.equal(slots.length, 64);
  for (let i = 0; i < 64; i += 2) assert.equal(slots[i].seed + slots[i + 1].seed, 17);
});

test("a bracket is possible, and keeps to the overrides", () => {
  const locks = [{ slot: slot("Illinois"), kind: "must", wins: 4 }, { slot: slot("Duke"), kind: "cant", wins: 3 }];
  const r = optimize(d, { size: 50, points, sims, locks });
  real(r.picks); real(r.favorites.picks);
  assert.equal(r.picks[gameOf(slot("Illinois"), 3)], slot("Illinois"));
  assert.notEqual(r.picks[gameOf(slot("Duke"), 2)], slot("Duke"));
  assert.ok(r.win > 0 && r.win < 1);
});

test("overrides that clash are reported", () => {
  assert.deepEqual(rules([{ slot: slot("Duke"), kind: "must", wins: 6 }, { slot: slot("Arizona"), kind: "must", wins: 6 }]).error?.length, 2);
  assert.equal(optimize(d, { size: 10, points, sims, locks: [{ slot: 0, kind: "must", wins: 3 }, { slot: 0, kind: "cant", wins: 2 }] }).error, "conflict");
  const both = [0, 1].map((s) => ({ slot: s, kind: "cant", wins: 1 }));
  assert.equal(optimize(d, { size: 10, points, sims, locks: both }).error, "impossible");
});

test("it beats the favorites in a big pool, and other scoring works", () => {
  const r = optimize(d, { size: 200, points, sims: 1500 });
  assert.ok(r.win > r.favorites.win && r.win > 1 / 200);
  const s = optimize(d, { size: 20, points: [10, 20, 30, 40, 60, 100], seedBonus: true, sims });
  real(s.picks); assert.ok(s.points > 0);
});

test("the public's picks add up and match what ncaa.com reported for 2026", () => {
  const p = publicReach(slots);
  for (let r = 0; r < 6; r++) assert.ok(Math.abs(p.reduce((a, x) => a + x[r], 0) - 64 / 2 ** (r + 1)) < 1e-6);
  for (const [n, r, real] of [["Duke", 3, 0.612], ["Duke", 5, 0.2515], ["Michigan", 2, 0.7795], ["Houston", 2, 0.6076], ["Tennessee", 2, 0.0736]])
    assert.ok(Math.abs(p[slot(n)][r] - real) < 0.12, `${n} ${p[slot(n)][r]}`);
});

test("a perfect bracket scores 192", () => {
  const g = graded(d, [...actual(d)], points, false);
  assert.equal(g.points, 192); assert.equal(g.right, 63); assert.equal(g.beat, 1);
});
