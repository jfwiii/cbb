"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { LONGEST, addDays, hourET, pct0, tipTBA, todayET, useData } from "@/lib/data";
import { project, winProb } from "@/lib/excite.mjs";
import { mergeFeed } from "@/lib/feed.mjs";

const URL_ = process.env.NEXT_PUBLIC_LIVE_URL || "/api/live";
const MIN = 60000, POLL = MIN, IDLE = 15 * MIN, STUCK = LONGEST, EARLY = 10 * MIN;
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
        .then((x) => { if (on && x?.games) { const t = Date.now(); setD((old) => mergeFeed(old, x, t, 5 * MIN)); setGot(t); } }).catch(() => {});
    };
    load();
    const i = setInterval(load, every);
    document.addEventListener("visibilitychange", load);
    return () => { on = false; clearInterval(i); document.removeEventListener("visibilitychange", load); };
  }, [every]);
  return d && (!every || now - got < every + 4 * MIN) ? d : null;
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
  return date === todayET(now) || (hourET(now) < 6 && date === addDays(todayET(now), -1));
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

const PBP = process.env.NEXT_PUBLIC_PBP_URL || "/api/pbp";

// Play-by-play reads, three at a time: On now asks for every game being played at once, and the
// service behind them allows only a few requests a second.
let busy = 0;
const queue = [];
function next() {
  while (busy < 3 && queue.length) {
    const [id, done] = queue.shift();
    busy += 1;
    fetch(`${PBP}?id=${id}`).then((x) => (x.ok ? x.json() : null)).catch(() => null)
      .then((x) => { busy -= 1; done(x); next(); });
  }
}
const readPbp = (id, done) => { queue.push([id, done]); next(); };

const SOON = 300;       // seconds of play before a projection is shown

/** Live Excitement for a game page or card: [ref for the element it belongs to, rating or null].
 *  Reads play-by-play every two minutes while the game is on and that element is on screen, and
 *  once more at the final; with `always`, off screen too, half as often. See project() in excite.mjs. */
export function useLiveExcitement(g, L, always = false) {
  const el = useRef(null);
  const [seen, setSeen] = useState(false);
  const [r, setR] = useState(null);
  const read = useRef(0), alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const spread = g.home.pred != null && g.away.pred != null ? g.home.pred - g.away.pred : null;
  const on = L?.state === "live" || L?.state === "final", over = L?.state === "final";
  const want = on && spread != null && g.components?.q != null && !g.excitement;
  const ref = useData(want ? "excitement/live.json" : null).data;
  useEffect(() => {
    if (!want || !el.current) return undefined;
    const o = new IntersectionObserver((es) => setSeen(es[es.length - 1].isIntersecting));
    o.observe(el.current);
    return () => o.disconnect();
  }, [want]);
  useEffect(() => {
    if (!want || !(seen || always)) return undefined;
    const load = () => {
      if (document.hidden || (!over && Date.now() - read.current < MIN)) return;     // or just read: scrolled out and back
      read.current = Date.now();
      readPbp(g.nid, (x) => {
        if (!alive.current) return;
        if (x?.el) setR(x);
        else if (!x) read.current = 0;
      });
    };
    load();
    if (over) return undefined;
    const i = setInterval(load, (seen ? 2 : 4) * MIN);
    const again = setInterval(() => { if (!read.current) load(); }, 40000);      // the last read failed
    return () => { clearInterval(i); clearInterval(again); };
  }, [want, seen, always, over, g.nid]);
  const e = useMemo(() => (want && r && r.el >= SOON && L.away != null && L.home != null ? project(r, ref, g.components, spread, [L.away, L.home], over) : null),
    [want, r, ref, g.components, spread, L?.away, L?.home, over]);
  return [el, e];
}
