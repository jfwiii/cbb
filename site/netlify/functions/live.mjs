// Live scores for the Scoreboard: GET /api/live
//   {"at": ISO time, "missing": ["d2 2026/12/23", ...],
//    "games": {"<ncaa game id>": [state, away score, home score, period label]}}
// state is "pre", "live" or "final".
//
// ncaa.com's scoreboards can't be read from a browser on another site, so this reads them for
// D1, D2 and D3 (through the same henrygd API as the pipeline). The CDN keeps each answer for
// 30 seconds, so the upstream load stays the same however many people have the page open.

const API = "https://ncaa-api.henrygd.me/scoreboard/basketball-men";

/** Scoreboard dates to read: today in ET; also yesterday's until 6 AM (games running past
 *  midnight), and tomorrow's from 8 PM (ncaa.com files a midnight ET tip under the next day). */
export function datesFor(now) {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York",
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23" })
    .formatToParts(now).map((x) => [x.type, x.value]));
  const day = (n) => new Date(Date.UTC(+p.year, +p.month - 1, +p.day + n)).toISOString().slice(0, 10).replaceAll("-", "/");
  const h = Number(p.hour);
  return [day(0), ...(h < 6 ? [day(-1)] : []), ...(h >= 20 ? [day(1)] : [])];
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

const score = (s) => (s === "" || s == null || Number.isNaN(Number(s)) ? null : Number(s));

export default async () => {
  const jobs = datesFor(new Date()).flatMap((d) => ["d1", "d2", "d3"].map((div) => [div, d]));
  const games = {}, missing = [];
  await Promise.all(jobs.map(async ([div, d]) => {
    try {
      const r = await fetch(`${API}/${div}/${d}/all-conf`, { signal: AbortSignal.timeout(7000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      for (const { game: g } of (await r.json()).games || []) {
        const state = ["live", "final"].includes(g.gameState) ? g.gameState : "pre";
        if (/cancel|postpon|ppd/i.test(g.finalMessage || "")) continue;
        games[g.gameID] = [state, score(g.away?.score), score(g.home?.score), label(g)];
      }
    } catch (e) {
      console.error(`${div} ${d}: ${e.message}`);
      missing.push(`${div} ${d}`);
    }
  }));
  const ok = missing.length < jobs.length;
  return new Response(JSON.stringify({ at: new Date().toISOString(), missing, games }), {
    status: ok ? 200 : 502,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "public, max-age=0, must-revalidate",
      "Netlify-CDN-Cache-Control": ok ? "public, durable, s-maxage=30, stale-while-revalidate=30" : "public, s-maxage=10",
      "Netlify-Vary": "query=none",
    },
  });
};

export const config = { path: "/api/live" };
