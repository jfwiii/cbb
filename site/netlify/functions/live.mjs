// Live scores for the Scoreboard: GET /api/live
//   {"at": ISO time, "missing": ["d2 2026/12/23", ...], "why": [error for each],
//    "games": {"<ncaa game id>": [state, away score, home score, period label, period, seconds]}}
// state is "pre", "live" or "final". period (1, 2, 3 = first OT...) and the seconds left in
// regulation (or in the overtime) are given for live games when the feed has them.
//
// ncaa.com's scoreboards can't be read from a browser on another site, so this reads them for
// D1, D2 and D3 (through the same henrygd API as the pipeline). The CDN keeps each answer for
// 45 seconds, so the upstream load stays the same however many people have the page open.

import { readAll } from "../../lib/feed.mjs";

const API = "https://ncaa-api.henrygd.me/scoreboard/basketball-men";

/** Scoreboard dates to read: today in ET; also yesterday's until 6 AM (games running past
 *  midnight), and tomorrow's from 11 PM (ncaa.com files a midnight ET tip under the next day). */
export function datesFor(now) {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York",
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23" })
    .formatToParts(now).map((x) => [x.type, x.value]));
  const day = (n) => new Date(Date.UTC(+p.year, +p.month - 1, +p.day + n)).toISOString().slice(0, 10).replaceAll("-", "/");
  const h = Number(p.hour);
  return [day(0), ...(h < 6 ? [day(-1)] : []), ...(h >= 23 ? [day(1)] : [])];
}

export function label(g) {
  const per = (g.currentPeriod || "").trim(), msg = (g.finalMessage || "").trim();
  if (g.gameState === "final") return per.toUpperCase().replace(" - ", "/") || "FINAL";
  if (g.gameState !== "live") return "";
  if (/half/i.test(per) || /^half/i.test(msg)) return "Half";
  const clock = (g.contestClock || "").replace(/^0(?=\d)/, "");
  if (/^end/i.test(msg) || /^0:00/.test(clock)) return per ? `End ${per}` : "Live";
  return [per, clock].filter(Boolean).join(" ") || "Live";
}

/** [period, seconds left in regulation or in this overtime] of a live game, or []. */
export function timeLeft(g) {
  if (g.gameState !== "live") return [];
  const per = (g.currentPeriod || "").trim(), msg = (g.finalMessage || "").trim();
  if (/half/i.test(per) || /^half/i.test(msg)) return [1, 1200];
  const n = /^1st/i.test(per) ? 1 : /^2nd/i.test(per) ? 2 : /OT/i.test(per) ? 2 + (parseInt(per, 10) || 1) : null;
  const c = (g.contestClock || "").match(/^(\d+):(\d\d)/);
  if (!n || !c) return [];
  const sec = /^end/i.test(msg) ? 0 : +c[1] * 60 + +c[2];
  return [n, n === 1 ? 1200 + sec : sec];
}

const score = (s) => (s === "" || s == null || Number.isNaN(Number(s)) ? null : Number(s));

export default async () => {
  const jobs = datesFor(new Date()).flatMap((d) => ["d1", "d2", "d3"].map((div) => [div, d]));
  const games = {};
  const failed = await readAll(jobs, async ([div, d]) => {
    const r = await fetch(`${API}/${div}/${d}/all-conf`, { signal: AbortSignal.timeout(3000) });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    for (const { game: g } of (await r.json()).games || []) {
      const state = ["live", "final"].includes(g.gameState) ? g.gameState : "pre";
      if (/cancel|postpon|ppd/i.test(g.finalMessage || "")) continue;
      games[g.gameID] = [state, score(g.away?.score), score(g.home?.score), label(g), ...timeLeft(g)];
    }
  }, { until: Date.now() + 5000 });
  const missing = failed.map(([[div, d]]) => `${div} ${d}`);
  const why = failed.map(([, e]) => e);
  if (failed.length) console.error(failed.map(([[div, d], e]) => `${div} ${d}: ${e}`).join("; "));
  const ok = missing.length < jobs.length;
  return new Response(JSON.stringify({ at: new Date().toISOString(), missing, why, games }), {
    status: ok ? 200 : 502,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "public, max-age=0, must-revalidate",
      "Netlify-CDN-Cache-Control": ok ? `public, durable, s-maxage=${missing.length ? 20 : 45}` : "public, s-maxage=10",
      "Netlify-Vary": "query=none",
    },
  });
};

export const config = { path: "/api/live" };
