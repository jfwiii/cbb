// What the site shows by date, all in Eastern time.
// Tournament heading: January 1 to October 31. The offseason keeps the finished bracket up; it goes
// when the next season starts, until there's a projected field worth seeing.
// Bracket Optimizer: January 1 until brackets lock. The big contests lock at the first game of the
// Round of 64 (12:15 PM ET in 2026) or at noon that day, the third Thursday of March.
// (December 2026: open by direct link while the pages are under review.)

/** "2027-03-18T12:00" in Eastern time. */
const et = (now) => {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", hourCycle: "h23",
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).formatToParts(now).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
};

export function lockTime(year) {
  const first = new Date(Date.UTC(year, 2, 1)).getUTCDay();             // 4 is Thursday
  return `${year}-03-${String(15 + ((4 - first + 7) % 7)).padStart(2, "0")}T12:00`;
}
export const tournamentOpen = (now = new Date()) => Number(et(now).slice(5, 7)) <= 10;
export const optimizerOpen = (now = new Date()) => { const t = et(now); return t.startsWith("2026-12") || t < lockTime(Number(t.slice(0, 4))); };
