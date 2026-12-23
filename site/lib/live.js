"use client";
import { useEffect, useMemo, useState } from "react";
import { addDays, pct0, tipTBA, todayET } from "@/lib/data";

const URL_ = process.env.NEXT_PUBLIC_LIVE_URL || "/api/live";
const MIN = 60000, POLL = MIN, IDLE = 15 * MIN, STUCK = 5 * 60 * MIN, EARLY = 10 * MIN;
const DONE = ["final", "postponed", "canceled"];

/** How long to wait between reads: a minute while a listed game is on or about to start, 15
 *  minutes while others are still to come (or have no tip time), null once all are over. */
export function pollEvery(games, feed, now) {
  let wait = null;
  for (const g of games || []) {
    const st = feed?.games?.[g.nid]?.[0];
    if (DONE.includes(g.status) || st === "final") continue;
    const tba = tipTBA(g.tip, g._date), t = Date.parse(g.tip);
    if (!tba && now - t > STUCK) continue;
    if (st === "live" || (!tba && now > t - EARLY)) return POLL;
    wait = IDLE;
  }
  return wait;
}

/** Live scores (site/netlify/functions/live.mjs) for these games, refreshed as pollEvery says
 *  while the page is visible. null until loaded, or once the last good answer is too old, so
 *  callers can fall back to tip times. */
export function useLive(games, now) {
  const [d, setD] = useState(null);
  const every = pollEvery(games, d, now);
  const [got, setGot] = useState(0);
  useEffect(() => {
    if (!every) return undefined;
    let on = true, last = 0;
    const load = () => {
      if (document.hidden || Date.now() - last < POLL / 2) return;
      last = Date.now();
      fetch(URL_).then((r) => (r.ok ? r.json() : null))
        .then((x) => { if (on && x?.games) { setD(x); setGot(Date.now()); } }).catch(() => {});
    };
    load();
    const i = setInterval(load, every);
    document.addEventListener("visibilitychange", load);
    return () => { on = false; clearInterval(i); document.removeEventListener("visibilitychange", load); };
  }, [every]);
  return d && (!every || now - got < every + 4 * MIN) ? d : null;
}

function erf(x) {      // Abramowitz-Stegun 7.1.26, within 2e-7
  const t = 1 / (1 + 0.3275911 * Math.abs(x));
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return x < 0 ? -y : y;
}

/** Home win probability from the margin, seconds left and pregame spread: the same model and
 *  constants as win_prob in pipeline/pbp.py (Drama). */
export function winProb(margin, left, spread) {
  if (left <= 0) return margin > 0 ? 1 : margin < 0 ? 0 : 0.5;
  const f = left / 2400;
  return 0.5 * (1 + erf((margin + (1.5 * spread - 1) * f) / (16 * Math.sqrt(f)) / Math.SQRT2));
}

// "Switch now": the last 8 minutes or overtime, and the trailing team still has a 20% chance.
// On 2024-26 games this flags 43% of them, and 60% of those finish within 5 points or in
// overtime (30% of all games do).
const LATE = 480, ALIVE = 0.2;

/** This game's live line, or null: {state, away, home, label, wp, close}. wp is the home win
 *  probability (null without a projection). Our own data wins once it has the final; a "live"
 *  game hours past its tip is a feed that never closed. */
export function liveLine(feed, g, date, now) {
  const x = feed?.games?.[g.nid];
  if (!x || DONE.includes(g.status)) return null;
  const [state, away, home, label, per, left] = x;
  if (state === "live" && !tipTBA(g.tip, date) && now - Date.parse(g.tip) > STUCK) return null;
  let wp = null, close = false;
  if (state === "live" && left != null && away != null && home != null) {
    const known = g.home.pred != null && g.away.pred != null;
    const p = winProb(home - away, left, known ? g.home.pred - g.away.pred : 0);
    close = per >= 2 && left <= LATE && Math.min(p, 1 - p) >= ALIVE;
    if (known) wp = p;
  }
  return { state, away, home, label, wp, close };
}

/** "Ohio 78% to win": the live favorite, or "" without a projection. */
export function liveOdds(g, L) {
  if (L?.wp == null) return "";
  const p = Math.max(L.wp, 1 - L.wp);
  return `${(L.wp >= 0.5 ? g.home : g.away).name} ${p > 0.99 ? ">99%" : pct0(p)} to win`;
}

/** Whether the feed can cover a game dated `date`: today, or last night until 6 AM ET. */
export function feedCovers(date, now = Date.now()) {
  const h = Number(new Date(now).toLocaleString("en-US", { timeZone: "America/New_York", hour: "numeric", hourCycle: "h23" })) % 24;
  return date === todayET() || (h < 6 && date === addDays(todayET(), -1));
}

/** {game id: live line} for a list of games, for pages about one game or team. Reads the feed
 *  only when one of them is today's. Each game: {id, nid, date, tip, status, home, away}. */
export function useLiveLines(games) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const i = setInterval(() => setNow(Date.now()), MIN); return () => clearInterval(i); }, []);
  const mine = useMemo(() => (games || []).filter((g) => feedCovers(g.date, now)).map((g) => ({ ...g, _date: g.date })), [games, now]);
  const feed = useLive(mine, now);
  return useMemo(() => Object.fromEntries(mine.map((g) => [g.id, liveLine(feed, g, g.date, now)])
    .filter(([, L]) => L && L.state !== "pre")), [mine, feed, now]);
}
