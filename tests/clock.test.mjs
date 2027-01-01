import assert from "node:assert";
import test from "node:test";
import { hourET, lastNight, stillOn, todayET } from "../site/lib/clock.mjs";

const at = (s) => Date.parse(s);
const g = (nid, tip, status = "scheduled") => ({ nid, tip, status, home: { div: "d1" }, away: { div: "d1" } });
const day = (...games) => ({ date: "2026-12-31", games });
const NOW = at("2027-01-01T05:45:00Z");                       // 12:45 AM ET, January 1

test("last night lasts from midnight to 5 AM ET", () => {
  assert.equal(lastNight(at("2027-01-01T04:59:00Z")), null);  // 11:59 PM
  assert.equal(lastNight(at("2027-01-01T05:00:00Z")), "2026-12-31");
  assert.equal(lastNight(at("2027-01-01T09:59:00Z")), "2026-12-31");
  assert.equal(lastNight(at("2027-01-01T10:00:00Z")), null);
  assert.equal(todayET(NOW), "2027-01-01"); assert.equal(hourET(NOW), 0);
});

test("the day holds while a game is on and ends with the last one", () => {
  const late = g("1", "2027-01-01T03:30:00Z"), early = g("2", "2026-12-31T23:00:00Z", "final");
  assert.equal(stillOn(day(late, early), null, NOW), null);                                   // needs the feed
  assert.equal(stillOn(day(late, early), { games: { 1: ["live"] } }, NOW), true);
  assert.equal(stillOn(day(late, early), { games: { 1: ["final"] } }, NOW), false);
  assert.equal(stillOn(day(early), null, NOW), false);
});

test("games without live scores go by tip time; unknown tips and stuck games don't hold the day", () => {
  const feed = { games: { 1: ["pre"] } };
  assert.equal(stillOn(day(g("1", "2027-01-01T04:00:00Z")), feed, NOW), true);
  assert.equal(stillOn(day(g("1", "2027-01-01T03:00:00Z")), feed, NOW), false);
  assert.equal(stillOn(day(g("1", "2027-01-01T06:00:00Z")), feed, NOW), true);                // Hawaii, 1 AM ET
  assert.equal(stillOn(day(g("1", "2026-12-31T05:00:00Z")), feed, NOW), false);               // tip never announced
  assert.equal(stillOn(day(g("3", "2026-12-31T23:30:00Z")), { games: { 3: ["live"] } }, NOW), false);
  assert.equal(stillOn(day(g("9", "2027-01-01T04:00:00Z")), null, NOW, true), true);
});
