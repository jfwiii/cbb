// One or two plain sentences on why a game's Quality, Style or Stakes is what it is, for the
// notes behind the numbers. g: a game from tonight/DATE.json or game/ID.json; c: its pregame
// components; e: its Excitement (postgame or live).

const poss = (n) => (/s$/i.test(n) ? `${n}'` : `${n}'s`);
const ord = (n) => `${n}${n % 100 > 10 && n % 100 < 14 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th"}`;
const n100 = (v) => Math.round(100 * v);
const pc = (v) => (v > 0 && v < 0.01 ? "under 1%" : v < 1 && v > 0.99 ? "over 99%" : `${n100(v)}%`);
const rank = (s) => s.rk ?? s.ratings?.rk ?? null;
const FULL = 35;                                    // S_FULL_SWING in pipeline/watch.py, in points
const TOP = { d1: "a top-four seed", d2: "the region's No. 1 seed", d3: "a top-16 spot, which hosts early rounds" };

/** Pregame Quality: closeness, then the teams. */
export function qualityWhy(g, c) {
  if (c?.c == null) return [];
  const p = g.home_win_prob, out = [];
  if (p != null) {
    const [f, w] = p >= 0.5 ? [g.home, p] : [g.away, 1 - p];
    out.push(`${n100(w) <= 52 ? `It's nearly a coin flip, with ${f.name} at ${pc(w)}` : `${f.name} ${w >= 0.9 ? "is a heavy favorite" : "is favored"} at ${pc(w)}`}, which scores ${n100(c.c)} for closeness.`);
  }
  const [a, b] = [g.away, g.home], ranks = g.status !== "final" && rank(a) && rank(b) ? `${a.name} ranks ${ord(rank(a))} and ${b.name} ${ord(rank(b))}, so team quality scores ${n100(c.q)}` : `Team quality scores ${n100(c.q)}`;
  out.push(`${ranks}. A quarter of the closeness counts whoever is playing; the rest depends on team quality.`);
  return out;
}

/** Quality as played or so far. */
export function playedWhy(e, live = false) {
  if (e?.drama == null || e.q == null) return [];
  const bits = [e.lead_changes != null ? `${e.lead_changes} lead change${e.lead_changes === 1 ? "" : "s"}` : null, e.max_run ? `a longest run of ${e.max_run}-0` : null].filter(Boolean);
  return [`The win chances ${live ? "are on pace to swing" : "swung"} more than in ${e.drama}% of games${bits.length ? `, with ${bits.join(" and ")}` : ""}.`,
    `A quarter of that counts whoever is playing; the rest depends on the teams' pregame quality, ${e.q} of 100.`];
}

export function styleWhy(g, c) {
  if (c?.style == null) return [];
  const pts = g.home.pred != null && g.away.pred != null ? Math.round(g.home.pred + g.away.pred) : null;
  const out = [];
  if (c.style_exp != null) out.push(`${g.poss && pts ? `We expect about ${Math.round(g.poss)} possessions and ${pts} points. ` : ""}With how both teams have played so far, that's livelier than ${n100(c.style_exp)}% of games.`);
  const tag = (g.tags || [])[0];
  if (c.style_contrast != null) out.push(`A fifth of the score is for unusual styles (${n100(c.style_contrast)})${tag?.detail && c.style_contrast >= 0.5 ? `: ${tag.detail[0].toLowerCase()}${tag.detail.slice(1)}` : ""}.`);
  return out;
}

export function stylePlayedWhy(e, b, live = false) {
  if (e?.style == null) return [];
  return [`${live ? "On pace to be livelier" : "Livelier"} than ${e.style}% of games, counting pace, both teams' scoring, threes, dunks and transition points.`,
    ...(b?.poss && b.poss_pct != null ? [`It had ${Math.round(b.poss)} possessions, a faster pace than ${b.poss_pct}% of games.`] : [])];
}

/** Stakes: whose chances of what, with a win and with a loss. */
export function stakesWhy(g, c) {
  if (c?.stakes == null) return [];
  if (c.ncaa) return ["The loser's season is over, so every NCAA tournament game gets a full 100."];
  const sum = n100((c.title_swing || 0) + Math.max(c.bid_swing || 0, c.ct_swing || 0) + (c.top_swing || 0));
  const why = c.why || {}, side = (k) => (why[k][0] ? g.away : g.home);
  const what = { title: (s) => `the ${s.conf_short ? `${s.conf_short} ` : "conference "}regular-season title`, bid: () => "an NCAA tournament bid", ct: (s) => `the ${s.conf_short ? `${s.conf_short} ` : "conference "}tournament title`, top: (s) => TOP[s.div] || "a top seed" };
  const out = ["title", "bid", "ct", "top"].filter((k) => why[k]).map((k) =>
    `${poss(side(k).name)} chance at ${what[k](side(k))}: ${pc(why[k][1])} with a win, ${pc(why[k][2])} with a loss.`);
  if (!out.length) return [sum >= 1 ? `The result could move title, bid and top-seed chances by ${sum} points in all.` : "The result would barely move either team's title, NCAA bid or top-seed chances."];
  return [...out, `${out.length > 1 ? "Together that's" : "That's"} about ${sum} point${sum === 1 ? "" : "s"}. ${sum >= FULL ? `${FULL} or more is a full 100.` : `It takes ${FULL} for a full 100.`}`];
}
