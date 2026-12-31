import assert from "node:assert";
import fs from "node:fs";
import test from "node:test";
import { lockTime, optimizerOpen, pagesOpen, tournamentOpen } from "../site/lib/calendar.mjs";

test("brackets lock at noon on the first Thursday of the tournament", () => {
  const days = { 2022: 17, 2023: 16, 2024: 21, 2025: 20, 2026: 19, 2027: 18 };
  for (const [y, d] of Object.entries(days)) assert.equal(lockTime(Number(y)), `${y}-03-${d}T12:00`);
  const d = JSON.parse(fs.readFileSync(new URL("../data/tournament/d1-2026.json", import.meta.url)));
  const tip = d.games.filter((g) => g.round === 1).map((g) => `${g.date}T${g.time}`).sort()[0];
  assert.ok(lockTime(2026) <= tip && tip.slice(0, 10) === lockTime(2026).slice(0, 10));
});

test("the calendar turns over in Eastern time", () => {
  const at = (s) => new Date(s);
  for (const [s, section, tool] of [["2027-01-01T04:59:00Z", false, true], ["2027-01-01T05:00:00Z", true, true],
    ["2027-03-18T15:59:00Z", true, true], ["2027-03-18T16:00:00Z", true, false], ["2027-10-01T03:59:00Z", true, false],
    ["2027-10-01T04:00:00Z", false, false], ["2027-12-15T12:00:00Z", false, false], ["2028-01-01T05:00:00Z", true, true]]) {
    assert.equal(tournamentOpen(at(s)), section, s);
    assert.equal(pagesOpen(at(s)), section || s === "2027-01-01T04:59:00Z", s);
    assert.equal(optimizerOpen(at(s)), tool, s);
  }
  assert.equal(optimizerOpen(at("2027-12-31T12:00:00Z")), false);
});
