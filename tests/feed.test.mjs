// node --test tests/feed.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { mergeFeed, readAll } from "../site/lib/feed.mjs";
import { datesFor } from "../site/netlify/functions/live.mjs";
import handler from "../site/netlify/functions/live.mjs";

test("reads two at a time and retries failures", async () => {
  let now = 0, most = 0; const tries = {};
  const left = await readAll([1, 2, 3, 4, 5, 6], async (j) => {
    most = Math.max(most, ++now);
    await new Promise((r) => setTimeout(r, 5));
    now--; tries[j] = (tries[j] || 0) + 1;
    if (j === 6 || (j % 2 && tries[j] === 1)) throw new Error("HTTP 429");
  }, { waits: [1, 1] });
  assert.equal(most, 2);
  assert.deepEqual(left, [[6, "HTTP 429"]]);
  assert.equal(tries[6], 3); assert.equal(tries[2], 1);
});

test("a missing scoreboard keeps its last scores, for a while", () => {
  const a = mergeFeed(null, { missing: [], games: { 1: ["live", 3], 2: ["live", 5] } }, 0, 100);
  const b = mergeFeed(a, { missing: ["d3"], games: { 1: ["live", 9] } }, 60, 100);
  assert.deepEqual(b.games, { 1: ["live", 9], 2: ["live", 5] });
  const c = mergeFeed(b, { missing: ["d3"], games: { 1: ["live", 9] } }, 120, 100);
  assert.deepEqual(Object.keys(c.games), ["1"]);
  assert.deepEqual(Object.keys(mergeFeed(b, { missing: [], games: {} }, 70, 100).games), []);
});

test("scoreboard dates (ET)", () => {
  assert.deepEqual(datesFor(new Date("2026-12-30T01:30:00Z")), ["2026/12/29"]);               // 8:30 PM
  assert.deepEqual(datesFor(new Date("2026-12-30T04:30:00Z")), ["2026/12/29", "2026/12/30"]); // 11:30 PM
  assert.deepEqual(datesFor(new Date("2026-12-30T06:30:00Z")), ["2026/12/30", "2026/12/29"]); // 1:30 AM
});

test("the function survives a feed that allows only two reads at once", async () => {
  const real = globalThis.fetch; let on = 0;
  globalThis.fetch = async (u) => {
    if (++on > 2) { on--; return new Response("", { status: 429 }); }
    await new Promise((r) => setTimeout(r, 5)); on--;
    return Response.json({ games: [{ game: { gameID: u, gameState: "live", currentPeriod: "1st", contestClock: "05:00", away: { score: "1" }, home: { score: "2" } } }] });
  };
  try {
    const x = await (await handler()).json();
    assert.deepEqual(x.missing, []);
    assert.equal(Object.keys(x.games).length % 3, 0);
  } finally { globalThis.fetch = real; }
});
