// Live Excitement from a game's play-by-play so far. readGame runs in the Netlify function
// (site/netlify/functions/pbp.mjs), the rest in the browser. A compact version of
// pipeline/pbp.py for games in progress: it needs no rosters, so it reads only what the
// Excitement rating uses. Checked against the pipeline in reports/phase5/live-excitement.md.

import { discounted, scaled } from "./quality.mjs";

const GLUED = /([A-Za-z.')])(makes|misses) /g;
const SHOT = /^(.+?) (makes|misses) (two|three) point ([a-z][a-z -]*)/;
const FT = /^(.+?) (makes|misses) [a-z]+ free throw(?: (\d) of (\d))?/;
const REB = /^(.+?) (?:offensive |defensive |deadball |dead ball )? ?rebound/;
const TOV = /^(.+?) turnover/;
const BLK = /^.+? blocks (.+?)'s? (two|three) point/;
const BY = /^([A-Za-z0-9 -]+?)( MISSED)?\s+by (.+)$/;
const FT_POSS = 0.475, TRANSITION = 8;

const key = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
const clock = (c) => { const m = /^(\d+):(\d\d)/.exec(c || ""); return m ? +m[1] * 60 + +m[2] : null; };

/** {el, period, timeline: [[elapsed, home, away, period]], poss, threes, dunks, trans, home,
 *  away}, up to `until` seconds of game time. */
export function readGame(pbp, until = Infinity) {
  let base = 0, el = 0, period = 1, h = 0, a = 0;
  let fga = 0, oreb = 0, tov = 0, ftMiss = 0, threes = 0, dunks = 0, trans = 0, fgPts = 0;
  let missSide = null, shots = 0, rebs = 0;
  const seen = new Set(), won = { true: null, false: null }, timeline = [];
  const dup = (...k) => { const s = k.join("|"); if (seen.has(s)) return true; seen.add(s); return false; };
  const shot = (n, cs, who, side, made, pts, kind, glued) => {
    const twin = ["t", n, cs, who, made, pts].join("|");
    if (glued && seen.has(twin)) return;
    if (dup("s", n, cs, who, made, pts, made ? 0 : rebs)) return;
    seen.add(twin);
    fga++; shots++;
    if (made) { fgPts += pts; if (pts === 3) threes++; if (/dunk/.test(kind)) dunks++; } else missSide = side;
    const w = won[side];
    if (w != null && el - w >= 0 && el - w <= TRANSITION && made) trans += pts;
    won[side] = null;
  };
  for (const per of pbp.periods || []) {
    const n = per.periodNumber || 1, len = n <= 2 ? 1200 : 300;
    for (const e of per.playbyplayStats || []) {
      const cs = clock(e.clock), t = base + (cs == null ? 0 : len - cs);
      if (t > until) continue;
      if (t > el) el = t;
      period = Math.max(period, n);
      const raw = (e.eventDescription || e.homeText || e.visitorText || "").trim();
      const glued = /[A-Za-z.')](makes|misses) /.test(raw);
      const text = raw.replace(GLUED, "$1 $2 ").replace("  ", " ");
      const side = !!e.isHome, ph = h, pa = a;
      if (e.homeScore != null && e.visitorScore != null && e.homeScore >= h && e.visitorScore >= a &&
          (e.homeScore > h || e.visitorScore > a)) {
        h = e.homeScore; a = e.visitorScore; timeline.push([el, h, a, n]);
      }
      if (/gets a rebound from a dead ball/i.test(text)) { missSide = null; continue; }
      let m = BY.exec(text);
      if (m && m[3].includes("'s ")) {
        const act = m[1].trim().toLowerCase(), who = key(m[3].slice(m[3].lastIndexOf("'s ") + 3)), miss = !!m[2];
        if (/jumper|pointer|layup|dunk|tip.?in|hook shot|alley oop/.test(act)) {
          const rise = h - ph + a - pa;
          shot(n, cs, who, side, !miss, /^3/.test(act) || (act === "jumper" && !miss && rise === 3) ? 3 : 2, act, false);
        } else if (act === "free throw") { if (miss && !dup("f", n, cs, who, rebs)) { ftMiss++; missSide = side; } }
        else if (/rebound/.test(act)) {
          if (!dup("r", n, cs, who, shots)) { rebs++; if (/^off/.test(act)) oreb++; else won[side] = el; missSide = null; }
        } else if (/turnover/.test(act)) { if (!dup("o", n, cs, who)) tov++; } else if (act === "steal") won[side] = el;
        continue;
      }
      if ((m = SHOT.exec(text))) { shot(n, cs, key(m[1]), side, m[2] === "makes", m[3] === "three" ? 3 : 2, m[4], glued); continue; }
      if ((m = FT.exec(text))) {
        if (m[2] === "misses" && !dup("f", n, cs, key(m[1]), m[3], m[4])) { ftMiss++; missSide = m[3] && m[3] !== m[4] ? null : side; }
        continue;
      }
      if ((m = BLK.exec(text))) {      // some feeds log a blocked shot only as the block
        const pts = m[2] === "three" ? 3 : 2;
        if (!seen.has(["t", n, cs, key(m[1]), false, pts].join("|"))) shot(n, cs, key(m[1]), !side, false, pts, "", false);
        continue;
      }
      if ((m = REB.exec(text)) && !text.includes("foul")) {
        if (!dup("r", n, cs, key(m[1]), shots)) { rebs++; if (missSide === side) oreb++; else if (missSide != null) won[side] = el; missSide = null; }
        continue;
      }
      // a steal shows only on the second copy of its turnover, filed under the team that stole it
      if ((m = TOV.exec(text))) { if (!dup("o", n, cs, key(m[1]))) tov++; if (/steals\)/.test(text)) won[side] = el; }
    }
    base += len;
  }
  const fta = Math.max(0, h + a - fgPts) + ftMiss;
  const poss = (fga - oreb + tov + FT_POSS * fta) / 2;
  return { el, period, timeline, poss, threes, dunks, trans, home: h, away: a };
}

function erf(x) {      // Abramowitz-Stegun 7.1.26, within 2e-7
  const t = 1 / (1 + 0.3275911 * Math.abs(x));
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return x < 0 ? -y : y;
}

const zOf = (margin, left, spread) => (margin + (1.5 * spread - 1) * left / 2400) / (16 * Math.sqrt(left / 2400));

/** Home win probability from the margin, seconds left and pregame spread: the same model and
 *  constants as win_prob in pipeline/pbp.py (Drama). */
export function winProb(margin, left, spread) {
  if (left <= 0) return margin > 0 ? 1 : margin < 0 ? 0 : 0.5;
  return 0.5 * (1 + erf(zOf(margin, left, spread) / Math.SQRT2));
}

/** Percentile of v on a 101-point curve. */
function pct(curve, v) {
  if (v <= curve[0]) return 0;
  if (v >= curve[100]) return 100;
  let i = 1;
  while (curve[i] < v) i++;
  return i - 1 + (v - curve[i - 1]) / (curve[i] - curve[i - 1]);
}

/** The most points that go by between two entries of the score timeline. Normal feeds stay at 5 or
 *  less; some schools' feeds skip whole stretches of a game (24 to 78 points in 3 of 135 games on
 *  2026-12-30), and the swing in them can't be measured. */
const HOLE = 12;
export function hole(r) {
  let most = 0, was = 0;
  for (const [, h, a] of r.timeline) { most = Math.max(most, h + a - was); was = h + a; }
  return Math.max(most, r.home + r.away - was);
}

/** The game's projected final Excitement, in the shape of the postgame one: {excitement, drama,
 *  style, q, stakes}. `r` is readGame's result, `ref` excitement/live.json, `c` the pregame Watch
 *  Score components, `score` [away, home] from the scoreboard (some play-by-play has the teams the
 *  other way round). null without a pregame Watch Score, before anything has happened, or when
 *  the play-by-play has a hole in it. */
export function project(r, ref, c, spread, score, over = false) {
  if (!r?.el || !r.poss || !ref || c?.q == null || c.stakes == null || hole(r) > HOLE) return null;
  const off = (h, a) => Math.abs(h - score[1]) + Math.abs(a - score[0]);
  const sgn = score && off(r.away, r.home) < off(r.home, r.away) ? -1 : 1;
  const end = 2400 + 300 * Math.max(0, r.period - 2), m = sgn * (r.home - r.away);
  let left = over ? 0 : Math.max(0, end - r.el);
  if (!over && !left && !m) left = 300;                         // tied at the horn: overtime next
  let p = winProb(0, 2400, spread), swing = 0;
  const step = (q) => { swing += Math.abs(q - p); p = q; };
  for (const [t, h, a, n] of r.timeline) step(winProb(sgn * (h - a), Math.max(0, 2400 + 300 * Math.max(0, n - 2) - t), spread));
  step(winProb(m, left, spread));
  if (left) swing += ref.swing * Math.sqrt(left / 2400) * Math.exp(-(zOf(m, left, spread) ** 2) / 2) / Math.sqrt(2 * Math.PI);
  const k = 2400 / r.el;
  const x = { pace: r.poss * k, eff: 100 * Math.min(r.home, r.away) / r.poss, threes: r.threes * k, dunks: r.dunks * k, trans: r.trans * k };
  const z = Object.entries(ref.stats).map(([s, [mu, sd]]) => Math.max(-ref.cap, Math.min(ref.cap, (x[s] - mu) / sd)));
  const rest = Math.min(1, left / 2400), w = r.el / (r.el + ref.style_sec * rest);
  const ps = Math.min(0.99, Math.max(0.01, c.style ?? 0.5));
  const prior = ref.style_prior * Math.log(ps / (1 - ps)) / 1.7;      // about the normal quantile
  const drama = pct(ref.drama, swing), style = pct(ref.style, w * z.reduce((a, b) => a + b, 0) / z.length + (1 - w) * prior);
  const [wd, wx, ws] = ref.w;
  return { excitement: Math.round(scaled(wd * discounted(drama, c.q) + wx * style + ws * 100 * c.stakes, ref.scale)),
    drama: Math.round(drama), style: Math.round(style), q: Math.round(100 * c.q), stakes: Math.round(100 * c.stakes) };
}
