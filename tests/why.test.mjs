import assert from "node:assert";
import test from "node:test";
import { playedWhy, qualityWhy, stakesWhy, stylePlayedWhy, styleWhy } from "../site/lib/why.mjs";

const g = { status: "scheduled", home_win_prob: 0.37, poss: 69, tags: [], home: { name: "Creighton", rk: 45, div: "d1", conf_short: "Big East", pred: 70.1 },
  away: { name: "UConn", rk: 11, div: "d1", conf_short: "Big East", pred: 73.8 } };
const c = { close_good: 0.6, c: 0.74, q: 0.91, style: 0.84, style_exp: 0.836, style_contrast: 0.87, stakes: 0.75, title_swing: 0.12, bid_swing: 0.02, top_swing: 0.12,
  why: { title: [1, 0.35, 0.23], top: [1, 0.49, 0.37], bid: [0, 0.98, 0.004] } };

test("notes name the right team and numbers", () => {
  assert.match(qualityWhy(g, c)[0], /UConn is favored at 63%.*74 for closeness/);
  assert.match(qualityWhy(g, c)[1], /UConn ranks 11th and Creighton 45th/);
  assert.match(styleWhy(g, c)[0], /69 possessions and 144 points.*84% of games/);
  const s = stakesWhy(g, c);
  assert.equal(s[0], "UConn's chance at the Big East regular-season title: 35% with a win, 23% with a loss.");
  assert.match(s[1], /^Creighton's chance at an NCAA tournament bid: 98% with a win, under 1% with a loss/);
  assert.match(s[3], /26 points\. It takes 35/);
});

test("nothing breaks on missing data", () => {
  for (const f of [qualityWhy, styleWhy, stakesWhy]) { assert.deepEqual(f(g, undefined), []); assert.deepEqual(f(g, {}), []); }
  assert.deepEqual(playedWhy(null), []); assert.deepEqual(stylePlayedWhy(undefined), []);
  assert.match(stakesWhy(g, { stakes: 0 })[0], /barely move/);
  assert.match(stakesWhy(g, { stakes: 0.4, title_swing: 0.2 })[0], /by 20 points/);
  const all = [...qualityWhy({ ...g, status: "final" }, c), ...playedWhy({ drama: 65, q: 86, lead_changes: 1, max_run: 9 }), ...stylePlayedWhy({ style: 23 }, { poss: 65.7, poss_pct: 23 })].join(" ");
  assert.ok(!/undefined|NaN|null/.test(all)); assert.match(all, /1 lead change and/);
});

test("tournament stakes", () => {
  const ct = { stakes: 1, title_swing: 0, bid_swing: 0.02, ct_swing: 1, top_swing: 0, why: { ct: [1, 1, 0] } };
  assert.deepEqual(stakesWhy(g, ct), ["UConn's chance at the Big East tournament title: 100% with a win, 0% with a loss.", "That's about 100 points. 35 or more is a full 100."]);
  assert.match(stakesWhy(g, { stakes: 1, ncaa: true })[0], /season is over.*full 100/);
});
