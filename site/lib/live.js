"use client";
import { useEffect, useState } from "react";
import { tipTBA } from "@/lib/data";

const URL_ = process.env.NEXT_PUBLIC_LIVE_URL || "/api/live";
const POLL = 30000, MAX_AGE = 5 * 60000, STUCK = 5 * 3600000;

/** Live scores (site/netlify/functions/live.mjs), refreshed every 30 seconds while the page is
 *  visible. null until loaded, or once the last good answer is over 5 minutes old, so callers
 *  can fall back to tip times. */
export function useLive(enabled, now) {
  const [d, setD] = useState(null);
  useEffect(() => {
    if (!enabled) return undefined;
    let on = true;
    const load = () => {
      if (document.hidden) return;
      fetch(URL_).then((r) => (r.ok ? r.json() : null))
        .then((x) => { if (on && x?.games) setD({ ...x, got: Date.now() }); }).catch(() => {});
    };
    load();
    const i = setInterval(load, POLL);
    document.addEventListener("visibilitychange", load);
    return () => { on = false; clearInterval(i); document.removeEventListener("visibilitychange", load); };
  }, [enabled]);
  return enabled && d && now - d.got < MAX_AGE ? d : null;
}

/** This game's live line, or null: {state, away, home, label}. Our own data wins once it has
 *  the final; a "live" game hours past its tip is a feed that never closed. */
export function liveLine(feed, g, date, now) {
  const x = feed?.games?.[g.nid];
  if (!x || ["final", "postponed", "canceled"].includes(g.status)) return null;
  const [state, away, home, label] = x;
  if (state === "live" && !tipTBA(g.tip, date) && now - Date.parse(g.tip) > STUCK) return null;
  return { state, away, home, label };
}
