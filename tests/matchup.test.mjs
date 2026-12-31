import assert from "node:assert";
import fs from "node:fs";
import test from "node:test";
import { blurb, factorNote, factorRows, facts, pick, predict, spoken } from "../site/lib/matchup.mjs";

const read = (f) => JSON.parse(fs.readFileSync(new URL(`../data/tournament/${f}`, import.meta.url)));

for (const div of ["d1", "d2"]) {
  const d = read(`${div}-2026.json`), P = read(`teams/${div}-2026.json`);
  test(`${div}: every game has a readable, varied card`, () => {
    const used = {}, starts = {};
    for (const g of d.games) {
      const t = g.teams.map((i) => d.teams[i]), pp = t.map((x) => P.teams[x.slug]);
      assert.ok(pp.every(Boolean));
      const text = blurb(facts(P, t, pp, g, div.toUpperCase()), used, t[0].slug + t[1].slug);
      assert.ok(text.length > 40 && !/undefined|NaN|null|\.\.|\(\w+\)'s/.test(text), text);
      const k = text.split(" ").filter((w) => /^[a-z]/.test(w)).slice(0, 5).join(" ");
      starts[k] = (starts[k] || 0) + 1;
    }
    assert.ok(Math.max(...Object.values(starts)) <= 6, JSON.stringify(starts));
  });
  test(`${div}: any two teams can be compared, with a note on every factor`, () => {
    const s = d.teams.slice(0, 30);
    for (const a of s) for (const b of s) if (a !== b) {
      const A = P.teams[a.slug], B = P.teams[b.slug], g = predict(d.model, A, B, a.site, b.site);
      assert.ok(Math.abs(g.p + predict(d.model, B, A, b.site, a.site).p - 1) < 1e-6);
      const [x, y] = spoken([a, b]).map((t) => t.name), rows = factorRows(P, A, B);
      assert.equal(rows.length, 4);
      for (const r of rows) assert.ok(!/undefined|NaN/.test(factorNote(r, x, y, "D1")));
      assert.ok(pick(facts(P, [a, b], [A, B], g), 5).length >= 3);
    }
  });
}

test("a computed game agrees with the pipeline's", () => {
  const d = read("d1-2026.json"), P = read("teams/d1-2026.json");
  for (const g of d.games.filter((x) => x.round === 1)) {
    const [i, j] = g.teams, [A, B] = [i, j].map((t) => P.teams[d.teams[t].slug]);
    const q = predict(d.model, A, B, d.stages[1].em[i], d.stages[1].em[j]);
    assert.ok(Math.abs(q.p - g.p) < 0.01 && Math.abs(q.pred[0] - g.pred[0]) < 0.6, `${q.p} ${g.p} ${q.pred} ${g.pred}`);
  }
});

test("players who may not play appear only in the lineup notes", () => {
  const d = read("d1-2026.json"), P = read("teams/d1-2026.json"), g = d.games.find((x) => x.round === 1 && x.teams);
  const t = g.teams.map((i) => d.teams[i]), pp = t.map((x) => P.teams[x.slug]);
  const all = (news) => facts(P, t, pp, g, "D1", news).flatMap((f) => f.list.map((w) => [f.group, w()]));
  for (const status of ["out", "doubtful", "questionable", "back", "probable"]) for (const p of pp[0].players.slice(0, 5)) {
    const said = all([{ pts: -2, players: [{ name: p.name, status, min: p.min, pts: -2, source: "official" }] }]).filter(([, s]) => s.includes(p.name));
    const other = said.filter(([k]) => !k.startsWith("news"));
    if (status === "back" || status === "probable") assert.equal(other.length, all([]).filter(([, s]) => s.includes(p.name)).length);
    else assert.equal(other.length, 0);
    assert.equal(said.length > other.length, status !== "probable" && p.min >= 10, `${status} ${p.name}`);
  }
  const star = pp[1].players[0], news = [undefined, { pts: -3, players: [{ name: star.name, status: "out", min: star.min, pts: -3, source: "x" }] }];
  assert.ok(blurb(facts(P, t, pp, g, "D1", news), {}, "s").includes(star.name));     // a starter's absence makes the short card
  assert.ok(!/undefined|NaN/.test(all([undefined, { players: pp[1].players.slice(0, 3).map((p) => ({ ...p, status: "questionable" })) }]).join()));
});
