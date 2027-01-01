// Dates, tip times and which day's games the Scoreboard opens on.

/** The date in ET, YYYY-MM-DD. */
export function todayET(now = Date.now()) {
  return new Date(now).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
}
/** The hour in ET, 0-23. */
export function hourET(now = Date.now()) {
  return Number(new Date(now).toLocaleString("en-US", { timeZone: "America/New_York", hour: "numeric", hourCycle: "h23" })) % 24;
}
export function addDays(iso, n) {
  const d = new Date(iso + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** ncaa.com lists a tip it doesn't know yet as midnight in the home team's zone (12-5 AM ET) at
 *  the start of the game's date. The pipeline dates real late-night games, like Hawaii's 7 PM
 *  home tips, to the evening before, so their ET tip falls on the day after the game's date. */
export function tipTBA(utc, date) {
  if (!utc) return true;
  if (!date) return false;
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York",
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
    .formatToParts(new Date(utc)).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}` === date && Number(p.hour) < 6;
}

/** Whether a game is probably being played right now, from its tip time alone (no live
 *  feed): tipped, and less than a typical game length plus a margin for a late tip or
 *  overtime has passed. */
export const GAME_MINUTES = { d1: 135, d2: 120, d3: 120 };
export function onNow(g, date, now = Date.now()) {
  if (g.status === "final" || g.status === "postponed" || g.status === "canceled") return false;
  if (tipTBA(g.tip, date)) return false;
  const t = Date.parse(g.tip);
  const div = [g.home?.div, g.away?.div].includes("d1") ? "d1" : "d2";
  return now >= t && now < t + GAME_MINUTES[div] * 60000;
}

export const LONGEST = 5 * 60 * 60000;       // past this, a game still "live" is a feed that never closed
const NIGHT_END = 5;                         // 5 AM ET: the day changes whatever the feed says
const DONE = ["final", "postponed", "canceled"];

/** Last night's date from midnight to 5 AM ET, otherwise null. */
export const lastNight = (now) => (hourET(now) < NIGHT_END ? addDays(todayET(now), -1) : null);

/** Whether any of a day's games is still going or about to start: true, false, or null if that
 *  takes the live feed and there is none yet. `waited`: stop waiting and go by tip times. A game
 *  the feed never picks up goes by its tip time too. */
export function stillOn(slate, feed, now, waited = false) {
  const open = slate.games.filter((g) => !DONE.includes(g.status) &&
    (tipTBA(g.tip, slate.date) || now - Date.parse(g.tip) < LONGEST));
  if (!open.length) return false;
  if (!feed && !waited) return null;
  return open.some((g) => {
    const state = feed?.games?.[g.nid]?.[0];
    if (state === "live" || state === "final") return state === "live";
    return !tipTBA(g.tip, slate.date) && (now < Date.parse(g.tip) || onNow(g, slate.date, now));
  });
}
