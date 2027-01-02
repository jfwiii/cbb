import assert from "node:assert";
import test from "node:test";
import { hole, project } from "../site/lib/excite.mjs";
import { scaled } from "../site/lib/quality.mjs";

const line = Array.from({ length: 30 }, (_, i) => [i * 40, 2 * i + (i % 2), 2 * i, 1]);
const r = { el: 1200, period: 1, poss: 35, threes: 5, dunks: 1, trans: 6, home: 59, away: 58, timeline: line };
const curve = Array.from({ length: 101 }, (_, i) => i / 20);
const ref = { swing: 3, drama: curve, style: curve, stats: { pace: [70, 5] }, cap: 3, style_sec: 600, style_prior: 1, w: [0.35, 0.35, 0.3] };
const c = { q: 0.6, stakes: 0.1, style: 0.5 };

test("a game with a steady timeline gets a rating", () => {
  assert.ok(hole(r) <= 5);
  assert.ok(project(r, ref, c, 3, [58, 59]).excitement >= 0);
});

test("no rating when the play-by-play skips a stretch of the game", () => {
  assert.equal(project({ ...r, timeline: [[17, 0, 2, 1], [17, 59, 58, 1]] }, ref, c, 3, [58, 59]), null);
  assert.equal(project({ ...r, timeline: line.slice(0, 10) }, ref, c, 3, [58, 59]), null);     // it stopped early
});

test("the shown scale comes with the data", () => {
  const scale = [[0, 0], [36, 50], [100, 100]];
  assert.equal(scaled(36, scale), 50); assert.equal(scaled(18, scale), 25); assert.equal(scaled(68, scale), 75);
  assert.equal(scaled(0, scale), 0); assert.equal(scaled(100, scale), 100); assert.equal(scaled(100.0001, scale), 100); assert.equal(scaled(41, undefined), 41);
  const raw = project(r, ref, c, 3, [58, 59]).excitement, shown = project(r, { ...ref, scale }, c, 3, [58, 59]).excitement;
  assert.ok(Math.abs(shown - scaled(raw, scale)) <= 1.5);
});
