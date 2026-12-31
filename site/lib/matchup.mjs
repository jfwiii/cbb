// Matchup notes for the NCAA tournament pages, from team profiles (pipeline/profiles.py).
// Every note is a fact with a score for how much it stands out; the pages show the top ones.
// `used` counts what a page has already said, so a list of games doesn't repeat itself.

export const KEYS = ["efg", "tov", "orb", "ftr"];
const LABEL = { efg: "Shooting", tov: "Turnovers", orb: "Offensive rebounding", ftr: "Free throws" };
export const factorLabel = (k) => LABEL[k];
export const ord = (n) => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
const f1 = (x) => Number(x).toFixed(1), pc = (x) => `${Math.round(x)}%`;
const poss = (n) => (/s$/i.test(n) ? `${n}'` : `${n}'s`);

export function phi(z) {
  const t = 1 / (1 + 0.2316419 * Math.abs(z));
  const q = Math.exp(-z * z / 2) * 0.3989422804 * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return z >= 0 ? 1 - q : q;
}

/** A game the bracket doesn't have: ratings a and b per 100 possessions, on a neutral floor. */
export function predict(m, A, B, emA, emB) {
  const ps = (A.t[0] * B.t[0]) / m.mu_t, gap = (emA - emB) * m.mu_t / 100;
  const total = (A.o[0] + B.d[0] + B.o[0] + A.d[0] - 2 * m.mu) * ps / 100;
  return { p: phi(gap / Math.hypot(m.sigma, Math.SQRT2 * (m.drift || 0))), pred: [(total + gap) / 2, (total - gap) / 2], poss: ps };
}

/** One offense against one defense, factor by factor: values, ranks, what to expect, and the
 *  effect in points per 100 possessions against an average matchup (positive helps the offense). */
export function factorRows(prof, X, Y) {
  const N = prof.n, q = (r) => 1 - (r - 1) / (N - 1);
  return KEYS.map((k) => {
    const o = X.f.off[k], d = Y.f.def[k], avg = prof.avg[k];
    if (!o || !d || avg == null) return null;
    const exp = o[0] + d[0] - avg, pts = (exp - avg) * (prof.weights[k] ?? 0), qo = q(o[1]), qd = q(d[1]);
    const kind = qo >= 0.85 && qd >= 0.85 ? "clash" : qo >= 0.7 && qo - qd >= 0.3 ? "exploit" : qd >= 0.7 && qd - qo >= 0.3 ? "stifle"
      : qo <= 0.35 && qd <= 0.35 ? "weak" : "even";
    return { k, off: o, def: d, exp, avg, pts, qo, qd, kind };
  }).filter(Boolean);
}

/** The one- or two-word verdict beside a factor. */
export function verdict(r, x, y) {
  if (r.kind === "clash") return "Strength on strength";
  if (r.kind === "exploit") return `Edge: ${x}`;
  if (r.kind === "stifle") return `Edge: ${y}`;
  if (r.kind === "weak") return "Weak on both sides";
  return Math.abs(r.pts) < 1.5 ? "About even" : r.pts > 0 ? `Leans ${x}` : `Leans ${y}`;
}

// Sentences by factor and situation. x: the offense, y: the defense, r: the factor row, D: "D1".
const S = {
  efg: {
    clash: [(x, y, r, D) => `${x} shoots it very well (${ord(r.off[1])} in ${D}), and ${y} defends shots very well (${ord(r.def[1])}). That's the matchup inside the matchup.`,
      (x, y, r, D) => `The marquee battle is ${poss(x)} shooting, ${ord(r.off[1])} in ${D}, against a ${y} defense that ranks ${ord(r.def[1])} at making teams miss.`,
      (x, y, r) => `Something has to give: ${x} has the No. ${r.off[1]} shooting offense and ${y} the No. ${r.def[1]} shooting defense.`],
    exploit: [(x, y, r) => `${x} should get good looks. It ranks ${ord(r.off[1])} in shooting, and ${y} is only ${ord(r.def[1])} at defending shots.`,
      (x, y, r, D) => `${y} has had trouble contesting shots (${ord(r.def[1])} in ${D}), which is a bad trait to bring against the No. ${r.off[1]} shooting team.`,
      (x, y, r) => `Shot-making favors ${x}: expect an effective field goal rate near ${pc(r.exp)}, against a typical ${pc(r.avg)}.`],
    stifle: [(x, y, r) => `Points could be hard to find for ${x}, ${ord(r.off[1])} in shooting, against the No. ${r.def[1]} shot defense.`,
      (x, y, r) => `${y} makes everyone shoot worse (${ord(r.def[1])} in shot defense), and ${x} didn't shoot that well to begin with (${ord(r.off[1])}).`,
      (x, y, r) => `${x} needs a better shooting night than usual. ${y} ranks ${ord(r.def[1])} at holding teams down.`] },
  tov: {
    clash: [(x, y, r) => `${y} lives on takeaways (${ord(r.def[1])}), but ${x} rarely gives the ball up (${ord(r.off[1])}).`,
      (x, y, r) => `Watch the ball pressure: ${poss(y)} defense ranks ${ord(r.def[1])} at forcing turnovers, and ${x} is ${ord(r.off[1])} at avoiding them.`],
    exploit: [(x, y, r) => `${x} takes care of the ball (${ord(r.off[1])}), and ${y} doesn't pressure many into mistakes, so nearly every trip should end in a shot.`,
      (x, y, r) => `Don't expect many free possessions for ${y}: ${x} turns it over on about ${pc(r.off[0])} of its trips${r.off[1] === 1 ? ", the lowest rate anywhere" : `, ${ord(r.off[1])} lowest`}.`],
    stifle: [(x, y, r) => `Ball security is the worry for ${x} (${ord(r.off[1])}), because ${y} is good at forcing turnovers (${ord(r.def[1])}).`,
      (x, y, r) => `${y} could feast on takeaways: about ${pc(r.exp)} of ${poss(x)} possessions figure to end in a turnover, against a typical ${pc(r.avg)}.`,
      (x, y, r) => `Can ${x} handle the pressure? It ranks ${ord(r.off[1])} at avoiding turnovers, and ${y} is ${ord(r.def[1])} at forcing them.`] },
  orb: {
    clash: [(x, y, r) => `The glass will be crowded: ${x} is ${ord(r.off[1])} in offensive rebounding and ${y} is ${ord(r.def[1])} at preventing it.`,
      (x, y, r) => `${x} makes a living on second chances (${ord(r.off[1])}), but ${y} is ${ord(r.def[1])} at taking those away.`],
    exploit: [(x, y, r) => `Second chances could swing this. ${x} rebounds ${pc(r.off[0])} of its own misses (${ord(r.off[1])}), and ${y} struggles to finish possessions (${ord(r.def[1])}).`,
      (x, y, r) => `Even ${poss(x)} misses are dangerous: it ranks ${ord(r.off[1])} on the offensive glass, where ${y} is a soft ${ord(r.def[1])}.`,
      (x, y, r) => `Keep an eye on the boards, where ${x} (${ord(r.off[1])} in offensive rebounding) meets a ${y} team that ranks ${ord(r.def[1])} at keeping teams off them.`],
    stifle: [(x, y, r) => `Expect one shot and done for ${x}: ${y} is ${ord(r.def[1])} at ending possessions with a rebound.`,
      (x, y, r) => `${x} won't get many second chances against ${y}, which ranks ${ord(r.def[1])} on the defensive glass.`] },
  ftr: {
    clash: [(x, y, r) => `${x} is ${ord(r.off[1])} at getting to the line, and ${y} is ${ord(r.def[1])} at keeping teams off it. How it's called matters.`],
    exploit: [(x, y, r) => `Free throws are a quiet edge for ${x}, which ranks ${ord(r.off[1])} at earning them, while ${y} is ${ord(r.def[1])} at avoiding fouls.`,
      (x, y, r) => `Foul trouble is a risk for ${y}: it ranks ${ord(r.def[1])} in keeping teams off the line, and ${x} attacks (${ord(r.off[1])}).`],
    stifle: [(x, y, r) => `${x} won't get much help at the line, since ${y} defends without fouling (${ord(r.def[1])}).`] },
};
const EVEN = {
  efg: [(x, y, r) => `${x} is ${ord(r.off[1])} in shooting, and ${y} is ${ord(r.def[1])} at defending it.`,
    (x, y, r) => `${poss(x)} shooting ranks ${ord(r.off[1])}. ${poss(y)} shot defense ranks ${ord(r.def[1])}.`,
    (x, y, r) => `We'd expect ${x} to shoot about ${Math.round(r.exp)}% effective here, where average is ${Math.round(r.avg)}%.`],
  tov: [(x, y, r) => `${x} is ${ord(r.off[1])} at protecting the ball, and ${y} is ${ord(r.def[1])} at taking it away.`,
    (x, y, r) => `Expect about ${Math.round(r.exp)} ${x} turnovers per 100 possessions. The average is ${Math.round(r.avg)}.`],
  orb: [(x, y, r) => `${x} is ${ord(r.off[1])} on the offensive glass, and ${y} is ${ord(r.def[1])} at keeping teams off it.`,
    (x, y, r) => `${x} figures to rebound about ${Math.round(r.exp)}% of its misses, with ${Math.round(r.avg)}% the average.`],
  ftr: [(x, y, r) => `${x} is ${ord(r.off[1])} at earning free throws, and ${y} is ${ord(r.def[1])} at not giving them up.`,
    (x, y, r) => `${x} figures to make about ${Math.round(r.exp)} free throws per 100 shots here. The average is ${Math.round(r.avg)}.`],
};

/** "Utah St.." and "ranks 1st" read badly. */
const tidy = (t) => t.replace(/\.\.(?=\s|$)/g, ".").replace(/\branks 1st\b/g, "ranks first");
/** Names for sentences: "Miami (FL)" is just Miami, unless it's playing Miami (OH). */
export function spoken(teams) {
  const s = teams.map((t) => t.name.replace(/ \([^)]*\)$/, ""));
  return s[0] === s[1] ? teams : teams.map((t, i) => ({ ...t, name: s[i] }));
}

const hash = (s) => { let h = 7; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };
/** One wording of a note, preferring those this page hasn't used. */
function say(list, key, seed, used) {
  const at = hash(seed + key) % list.length;
  let best = at, n = Infinity;
  for (let i = 0; i < list.length; i++) { const j = (at + i) % list.length, c = used?.[`${key}#${j}`] || 0; if (c < n) { n = c; best = j; } }
  if (used) used[`${key}#${best}`] = n + 1;
  return list[best];
}

/** The sentence for one factor of the matchup table. */
export function factorNote(r, x, y, D, used) {
  const list = S[r.k][r.kind] || EVEN[r.k];
  return tidy(say(list, r.k + r.kind, x + y, used)(x, y, r, D));
}

const posName = (p) => ({ G: "guard", F: "forward", C: "center" }[(p || "")[0]] || "player");

const UNSURE = new Set(["out", "doubtful", "questionable"]);
const names = (l) => (l.length > 1 ? `${l.slice(0, -1).join(", ")} and ${l.at(-1)}` : l[0]);
/** A team's lineup news in sentences: who is out, in doubt or back. x: the team, l: its listed
 *  players, all: its profile's players, for their scoring. */
function lineup(x, l, all) {
  const big = l.filter((p) => p.min >= 10).sort((a, b) => b.min - a.min), of = (...s) => big.filter((p) => s.includes(p.status));
  const avg = (p) => { const q = all.find((o) => o.name === p.name); return q ? `${f1(q.pts)} points` : `${Math.round(p.min)} minutes`; };
  const gone = of("out"), iffy = of("doubtful", "questionable"), back = of("back"), out = [];
  const why = (ps) => 58 + Math.min(34, ps.reduce((a, p) => a + p.min, 0));
  if (gone.length === 1) { const p = gone[0]; out.push(["out", why(gone), [() => `${x} is without ${p.name}, who averages ${avg(p)}.`,
    () => `${p.name} is out for ${x}, which has to replace his ${avg(p)} a game.`]]); }
  else if (gone.length) out.push(["out", why(gone), [() => `${x} is shorthanded, with ${names(gone.map((p) => p.name))} out.`]]);
  if (iffy.length === 1) { const p = iffy[0]; out.push(["iffy", why(iffy) - 6, [() => `Check on ${p.name} before tipoff. He averages ${avg(p)} for ${x} and is ${p.status}.`,
    () => `${p.name} (${avg(p)} a game) is ${p.status} for ${x}.`]]); }
  else if (iffy.length) out.push(["iffy", why(iffy) - 6, [() => `${x} has lineup questions: ${names(iffy.map((p) => `${p.name} is ${p.status}`))}.`]]);
  if (back.length) out.push(["back", why(back) - 10, [() => `${x} gets ${names(back.map((p) => p.name))} back.`]]);
  return out;
}

/** Every note worth making about A against B. teams: [{name, seed}], P: profiles, g: {p, pred, poss},
 *  news: each team's entry in a stage's `adjust`, when the odds shown count lineup news. Players
 *  who may not play are named only in the lineup notes. */
export function facts(prof, named, P, g, D = "D1", news = []) {
  const teams = spoken(named);
  const N = prof.n, q = (r) => 1 - (r - 1) / (N - 1), out = [], [a, b] = teams.map((t) => t.name);
  const add = (group, key, score, list, side = null) => out.push({ group, key, score, list, side });
  const fav = g.p >= 0.5 ? 0 : 1, dog = 1 - fav, pf = Math.max(g.p, 1 - g.p), F = teams[fav], U = teams[dog];
  const margin = Math.abs(g.pred[0] - g.pred[1]);
  // the shape of the game
  if (pf < 0.56) add("frame", "tossup", 62 + (0.56 - pf) * 200, [
    () => `This is close to a coin flip, with ${F.name} at ${pc(100 * pf)}.`,
    () => `${F.name} and ${U.name} are nearly even: we have it decided by ${margin < 1 ? "less than a point" : `about ${Math.max(1, Math.round(margin))}`}.`,
    () => `Either team could win this. ${F.name} gets the slightest of nods.`]);
  if (F.seed > U.seed) add("frame", "wrongseed", 70 + (pf - 0.5) * 120 + Math.min(12, 3 * (F.seed - U.seed)), [
    () => `The seeds have this backwards by our numbers: No. ${F.seed} ${F.name} is the favorite.`,
    () => `Don't call it an upset if No. ${F.seed} ${F.name} wins. We make it a ${pc(100 * pf)} favorite over the No. ${U.seed} seed.`]);
  else if (U.seed - F.seed >= 4 && pf >= 0.56 && pf < 0.74) add("frame", "upset", 60 + (0.74 - pf) * 150, [
    () => `Upset watch: No. ${U.seed} ${U.name} wins this ${pc(100 * (1 - pf))} of the time.`,
    () => `${F.name} should be nervous. No. ${U.seed} ${U.name} has a real chance at ${pc(100 * (1 - pf))}.`,
    () => `Looking for an upset pick? ${U.name} has a ${pc(100 * (1 - pf))} chance here.`]);
  if (pf >= 0.93) add("frame", "rout", 30 + (pf - 0.93) * 100, [
    () => `${U.name} would need something historic: we have ${F.name} by ${Math.round(margin)}.`,
    () => `On paper this isn't close, with ${F.name} favored by ${Math.round(margin)}.`,
    () => `${F.name} is a heavy favorite, by ${Math.round(margin)}, so watch whether ${U.name} can keep it interesting into the second half.`,
    () => `The question here is the margin. We project ${F.name} by ${Math.round(margin)}.`]);
  // pace
  const [ta, tb] = [P[0].t, P[1].t];
  if (ta && tb) {
    const gap = Math.abs(q(ta[1]) - q(tb[1])), fast = ta[1] < tb[1] ? 0 : 1, sl = 1 - fast;
    if (gap > 0.55) add("pace", "tempo", 38 + gap * 34, [
      () => `The fight over pace matters. ${teams[fast].name} wants to run (${ord(P[fast].t[1])} in tempo) and ${teams[sl].name} would rather walk it up (${ord(P[sl].t[1])}).`,
      () => `Opposite styles: ${teams[fast].name} plays at ${Math.round(P[fast].t[0])} possessions a game, ${teams[sl].name} at ${Math.round(P[sl].t[0])}.`,
      () => `If this gets up and down, that suits ${teams[fast].name}. ${teams[sl].name} ranks ${ord(P[sl].t[1])} in tempo and wants a half-court game.`]);
    else if (q(ta[1]) > 0.8 && q(tb[1]) > 0.8) add("pace", "fast", 62, [
      () => `Both teams push the ball, so expect a track meet: about ${Math.round(g.poss)} possessions.`,
      () => `Neither team walks it up. We project ${Math.round(g.poss)} possessions and ${Math.round(g.pred[0] + g.pred[1])} points.`]);
    else if (q(ta[1]) < 0.2 && q(tb[1]) < 0.2) add("pace", "slow", 60, [
      () => `This one could crawl. Both teams play slowly, so every one of the ${Math.round(g.poss)} or so possessions counts.`,
      () => `Two slow teams means about ${Math.round(g.poss)} possessions, and fewer chances to come back from a bad stretch.`]);
  }
  // offense against defense as a whole
  for (const [i, j] of [[0, 1], [1, 0]]) {
    const o = P[i].o, d = P[j].d, x = teams[i].name, y = teams[j].name;
    if (!o || !d) continue;
    const top = N / 14;
    if (o[1] <= top && d[1] <= top) add("whole", "elite", 88 - (o[1] + d[1]) * 0.6, [
      () => `It's the No. ${o[1]} offense against the No. ${d[1]} defense when ${x} has the ball.`,
      () => `${poss(x)} offense (${ord(o[1])}) meets its match in ${poss(y)} defense (${ord(d[1])}).`], i);
    const od = P[i].d;
    if (o[1] <= N / 9 && od && q(od[1]) < 0.7) add("whole", "lopsided", 40 + 20 * (0.7 - q(od[1])) + (N / 9 - o[1]) * 0.4, [
      () => `${x} wins with offense: ${ord(o[1])} in ${D} on that end, and just ${ord(od[1])} on defense.`,
      () => `${x} would rather outscore you than stop you (${ord(o[1])} on offense, ${ord(od[1])} on defense).`], i);
    if (od && od[1] <= N / 9 && q(o[1]) < 0.7) add("whole", "grinder", 40 + 20 * (0.7 - q(o[1])) + (N / 9 - od[1]) * 0.4, [
      () => `${x} gets here on defense, ${ord(od[1])} in ${D}, with an offense that ranks only ${ord(o[1])}.`,
      () => `Defense carries ${x} (${ord(od[1])}). Scoring is the question, at ${ord(o[1])}.`], i);
    // factors
    for (const r of factorRows(prof, P[i], P[j])) {
      const lists = S[r.k][r.kind];
      if (!lists) { add(r.k, r.k + "plain", 8 + 3 * Math.min(8, Math.abs(r.pts)), EVEN[r.k].map((f) => () => f(x, y, r)), i); continue; }
      const base = r.kind === "clash" ? 34 + 130 * (Math.min(r.qo, r.qd) - 0.85) + 8 : 22 + 34 * Math.abs(r.qo - r.qd);
      add(r.k, r.k + r.kind, base + 3.5 * Math.min(8, Math.abs(r.pts)) + (r.k === "ftr" ? -8 : 0), lists.map((fn) => () => fn(x, y, r, D)), i);
    }
    // shot mix
    const tp = P[i].f.off.tpar, dp = P[j].f.def.tpar, sh = P[i].shots, sd = P[j].shots;
    if (tp && q(tp[1]) > 0.93) add("threes", "threes", 44 + 200 * (q(tp[1]) - 0.93), [
      () => `${x} takes ${pc(tp[0])} of its shots from three (${ord(tp[1])} most), so its night can swing on whether they fall.`,
      () => `Threes decide a lot for ${x}, which takes them on ${pc(tp[0])} of its shots.`,
      ...(dp && q(dp[1]) < 0.25 ? [() => `${x} loves the three (${pc(tp[0])} of its shots), and few defenses give up fewer tries than ${poss(y)}.`] : [])], i);
    if (sh?.off.rim_share && sd?.def.rim_pct && q(sh.off.rim_share[1]) > 0.85) {
      const rs = sh.off.rim_share, rp = sd.def.rim_pct, strong = q(rp[1]) > 0.8, soft = q(rp[1]) < 0.4;
      if (strong || soft) add("rim", strong ? "rimwall" : "rimopen", 50 + 60 * (q(rs[1]) - 0.85) + 12 * Math.abs(q(rp[1]) - 0.5), strong ? [
        () => `${x} gets ${pc(rs[0])} of its shots at the rim, right where ${y} is toughest (${ord(rp[1])} in field goal defense there).`,
        () => `Driving on ${y} is hard work: it ranks ${ord(rp[1])} at defending the rim, where ${x} takes ${pc(rs[0])} of its shots.`] : [
        () => `Look for ${x} to attack the basket. It takes ${pc(rs[0])} of its shots there, and ${y} allows ${pc(rp[0])} shooting at the rim (${ord(rp[1])}).`,
        () => `The lane should be open for ${x}: ${y} ranks ${ord(rp[1])} at protecting the rim.`], i);
    }
  }
  if (P[0].ft && P[1].ft && pf < 0.72) {
    const hi = P[0].ft[0] >= P[1].ft[0] ? 0 : 1, gap = Math.abs(P[0].ft[0] - P[1].ft[0]);
    if (gap >= 6) add("ft", "ftshoot", 30 + 2.4 * gap, [
      () => `If it's close late, ${teams[hi].name} has the edge at the line: ${pc(P[hi].ft[0])} to ${pc(P[1 - hi].ft[0])}.`,
      () => `Late free throws would favor ${teams[hi].name}, a ${pc(P[hi].ft[0])} team against ${poss(teams[1 - hi].name)} ${pc(P[1 - hi].ft[0])}.`]);
  }
  // players
  const listed = P.map((_, i) => news[i]?.players || []);
  listed.forEach((l, i) => lineup(teams[i].name, l, P[i].players).forEach(([k, score, list]) => add(`news${i}${k}`, `news${k}`, score, list, i)));
  const doubt = listed.map((l) => new Set(l.filter((p) => UNSURE.has(p.status)).map((p) => p.name)));
  const main = P.map((t, i) => t.players.filter((p) => p.min_pct >= 45 && !doubt[i].has(p.name)));
  const stars = main.map((l) => [...l].filter((p) => p.bpm != null && p.usg >= 18).sort((x, y) => y.bpm - x.bpm)[0]);
  const line = (p) => {
    const v = [`${f1(p.pts)} points`, p.reb >= 7 ? `${f1(p.reb)} rebounds` : null, p.ast >= 4.5 ? `${f1(p.ast)} assists` : null].filter(Boolean);
    return `${v.length > 1 ? `${v.slice(0, -1).join(", ")} and ${v.at(-1)}` : v[0]} a game`;
  };
  if (stars[0] && stars[1]) {
    const [s0, s1] = stars, rk = [s0, s1].map((s) => s.rk?.bpm ?? 999);
    if (Math.max(...rk) <= 45) add("star", "duel", 78 - Math.max(...rk) * 0.4, [
      () => `Two stars worth the ticket: ${poss(a)} ${s0.name} (${line(s0)}) and ${poss(b)} ${s1.name} (${line(s1)}).`,
      () => `${s0.name} against ${s1.name} is the draw. Both rank among the top ${Math.ceil(Math.max(...rk) / 5) * 5} players in ${D} by our box plus/minus.`]);
    else if (Math.min(...rk) <= 100) {
      const i = s0.bpm >= s1.bpm ? 0 : 1, s = stars[i], t = teams[i].name;
      add("star", "best", 46 + Math.max(0, 40 - rk[i]) * 0.7 + Math.min(12, 1.5 * Math.abs(s0.bpm - s1.bpm)), [
        () => `By our numbers the best player on the floor is ${poss(t)} ${s.name}, at ${line(s)}.`,
        () => `${s.name} is the one to watch: ${line(s)} for ${t}${rk[i] <= 25 ? `, and No. ${rk[i]} in ${D} by our box plus/minus` : ""}.`,
        () => `${teams[1 - i].name} needs an answer for ${s.name}, who gives ${t} ${line(s)}.`], i);
    }
  }
  for (const [i, j] of [[0, 1], [1, 0]]) {
    const x = teams[i].name, y = teams[j].name, od = P[j].f.def, dofs = P[j].f.off;
    for (const p of main[i]) {
      const rk = p.rk || {};
      if (rk.orb_pct <= 50 && od.orb && q(od.orb[1]) < 0.6) add("pglass", "pglass", 56 + (50 - rk.orb_pct) * 0.3 + 14 * (0.6 - q(od.orb[1])), [
        () => `${p.name} is a problem on the glass. The ${x} ${posName(p.pos)} grabs ${pc(p.orb_pct)} of the team's misses while on the floor, and ${y} ranks ${ord(od.orb[1])} at preventing second chances.`,
        () => `Box out ${p.name}: the ${x} ${posName(p.pos)} ranks ${ord(rk.orb_pct)} in ${D} in offensive rebounding, a weak spot for ${y}.`], i);
      if (rk.blk_pct <= 35 && P[j].f.off.efg) add("pblock", "pblock", 54 + (35 - rk.blk_pct) * 0.45 + (P[j].shots?.off.rim_share && q(P[j].shots.off.rim_share[1]) > 0.7 ? 8 : 0), [
        () => `${p.name} changes shots inside for ${x}, blocking ${f1(p.blk)} a game (${ord(rk.blk_pct)} in block rate).`,
        () => `Scoring inside means dealing with ${p.name}, ${ord(rk.blk_pct)} in ${D} in block rate for ${x}.`], i);
      if (rk.stl_pct <= 40 && dofs.tov && q(dofs.tov[1]) < 0.6) add("psteal", "psteal", 52 + (40 - rk.stl_pct) * 0.35 + 14 * (0.6 - q(dofs.tov[1])), [
        () => `Protect the ball from ${p.name}. The ${x} ${posName(p.pos)} ranks ${ord(rk.stl_pct)} in steal rate, and ${y} is ${ord(dofs.tov[1])} in turnovers.`,
        () => `${p.name} picks pockets for ${x} (${f1(p.stl)} steals a game), and ${y} can be careless.`], i);
      if (rk.tpm_g <= 60 && p.tp_pct >= 37) add("pthree", "pthree", 48 + (60 - rk.tpm_g) * 0.25 + (p.tp_pct - 37), [
        () => `Don't lose ${p.name}, who makes ${f1(p.tpm)} threes a game for ${x} at ${pc(p.tp_pct)}.`,
        () => `${x} has a sniper in ${p.name}: ${f1(p.tpm)} threes a game, on ${pc(p.tp_pct)} shooting.`], i);
      if (rk.ast_pct <= 30) add("ppass", "ppass", 48 + (30 - rk.ast_pct) * 0.4, [
        () => `${x} runs through ${p.name}, who assists on ${pc(p.ast_pct)} of teammates' baskets while on the floor.`,
        () => `Slowing ${p.name} is the way to slow ${x}: ${f1(p.ast)} assists a game, ${ord(rk.ast_pct)} in assist rate.`], i);
      if (rk.usg <= 25) add("puse", "puse", 46 + (25 - rk.usg) * 0.4, [
        () => `${p.name} carries a huge load for ${x}, using ${pc(p.usg)} of its possessions while on the floor.`,
        () => `Expect a lot of ${p.name}. Few players in ${D} use more of a team's possessions (${pc(p.usg)}).`], i);
    }
  }
  return out.sort((x, y) => y.score - x.score);
}

const GLASS = new Set(["orb", "pglass"]), STAR = new Set(["star", "ppass", "puse"]), THREE = new Set(["threes", "pthree"]), TOV = new Set(["tov", "psteal"]);
const family = (g) => (GLASS.has(g) ? "glass" : STAR.has(g) ? "star" : THREE.has(g) ? "threes" : TOV.has(g) ? "tov" : g);

/** The n notes that stand out most, one per subject, going easy on what the page already said. */
export function pick(list, n, used = null, seed = "", keep = () => true) {
  const out = [], seen = new Set();
  const cost = (f) => f.key.startsWith("news") ? 0 : (used?.[f.key] || 0) * 7 + (used?.[family(f.group)] || 0) * 2;
  while (out.length < n) {
    let best = null;
    for (const f of list) {
      if (seen.has(family(f.group)) || !keep(f)) continue;
      const s = f.score - cost(f);
      if (!best || s > best.s) best = { f, s };
    }
    if (!best) break;
    seen.add(family(best.f.group));
    const text = tidy(say(best.f.list, best.f.key, seed, used)());
    if (used) { used[best.f.key] = (used[best.f.key] || 0) + 1; const fam = family(best.f.group); used[fam] = (used[fam] || 0) + 1; }
    out.push({ ...best.f, text });
  }
  return out;
}

/** One or two sentences for a compact card: the shape of the game when that's the story, then
 *  what to watch. */
export function blurb(list, used, seed) {
  const frame = list.filter((f) => f.group === "frame" || f.group === "pace").sort((a, b) => b.score - a.score)[0];
  const first = frame && frame.score >= 55 ? pick([frame], 1, used, seed) : [];
  const rest = pick(list, first.length ? 1 : 2, used, seed, (f) => f.group !== "frame" && f.group !== frame?.group);
  return [...first, ...rest].map((f) => f.text).join(" ");
}
