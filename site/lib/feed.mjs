// Shared by the live-score function and the pages that read it.

/** Runs fn over jobs a few at a time, trying failures again in later rounds. The feed turns
 *  away part of a burst from Netlify (Dec 29, 2026: 2 of every 6 scoreboards), so an error
 *  usually clears on the next try. Returns [[job, message], ...] for those that never worked. */
export async function readAll(jobs, fn, { width = 2, waits = [300, 900], until = Infinity } = {}) {
  let left = jobs.map((j) => [j, ""]);
  for (let round = 0; left.length; round++) {
    const queue = left, failed = [];
    let i = 0;
    await Promise.all(Array.from({ length: Math.min(width, queue.length) }, async () => {
      while (i < queue.length) {
        const [job] = queue[i++];
        try { await fn(job); } catch (e) { failed.push([job, e.message || String(e)]); }
      }
    }));
    left = failed;
    if (round >= waits.length || Date.now() + waits[round] > until) break;
    if (left.length) await new Promise((r) => setTimeout(r, waits[round]));
  }
  return left;
}

/** A new answer, filled in from the last one when some scoreboards are missing from it: a game
 *  keeps its last known score for up to `keep` ms rather than vanishing until the next read. */
export function mergeFeed(old, x, now, keep) {
  const seen = Object.fromEntries(Object.keys(x.games).map((id) => [id, now]));
  const games = { ...x.games };
  if (x.missing?.length && old) {
    for (const [id, g] of Object.entries(old.games)) {
      const t = old.seen[id];
      if (!(id in games) && now - t < keep) { games[id] = g; seen[id] = t; }
    }
  }
  return { ...x, games, seen };
}
