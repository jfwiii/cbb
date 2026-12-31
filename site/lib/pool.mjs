// Bracket optimizer for the D1 tournament: the bracket most likely to win a pool of a given size.
// 1. Play the tournament thousands of times from the ratings.
// 2. Fill in thousands of opponents' brackets the way the public picks (PUBLIC below).
// 3. Search for the bracket that finishes first most often, keeping to the user's overrides.
// Slots 0-63 run down the first round in bracket order; an opening-round pair shares a slot.
// Games: 0-31 first round, 32-47 second, 48-55, 56-59, 60-61, 62 the final.

export const START = [0, 32, 48, 56, 60, 62];
export const gameOf = (slot, r) => START[r] + (slot >> (r + 1));
const LEVEL = Array.from({ length: 63 }, (_, g) => START.findLastIndex((s) => s <= g));

/** How the public fills in brackets. Through the regional finals, a pick's log-odds follow the
 *  rating gap (points per 100 possessions) and the ratio of the seeds; from the Final Four on it's
 *  even, except that everyone leans to the top-rated team. Some people follow the favorites more
 *  closely than others: each bracket's log-odds are scaled by exp(normal(keen, spread)). Fitted to
 *  what ncaa.com published for its 2026 Bracket Challenge (reports/phase5/bracket-optimizer.md). */
export const PUBLIC = { em: 0.033, seed: 0.8, favorite: 0.56, keen: 0.15, spread: 0.5 };

export function rng(seed) {
  let a = seed >>> 0;
  const u = () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  let spare = null;
  u.normal = () => {
    if (spare != null) { const x = spare; spare = null; return x; }
    const r = Math.sqrt(-2 * Math.log(1 - u())), th = 2 * Math.PI * u();
    spare = r * Math.sin(th); return r * Math.cos(th);
  };
  return u;
}

/** The 64 slots from a tournament file: [{teams: [index, ...], seed, em}]. */
export function slotsOf(d) {
  const by = Object.fromEntries(d.games.map((g) => [g.pos, g])), em = d.stages[0].em;
  const walk = (g) => (g.round === 1
    ? g.slots.map(([k, x]) => (k === "t" ? [x] : by[x].slots.map(([, t]) => t)))
    : g.slots.flatMap(([, x]) => walk(by[x])));
  return walk(d.games.reduce((a, g) => (g.pos > a.pos ? g : a)))
    .map((teams) => ({ teams: [...teams].sort((a, b) => em[b] - em[a]), seed: d.teams[teams[0]].seed, em: Math.max(...teams.map((t) => em[t])) }));
}

/** Winners by slot in each of n tournaments: n rows of 63 games. */
export function simulate(slots, em, model, n, u) {
  const pts = model.mu_t / 100, tau = Math.hypot(model.tau, model.drift || 0), noise = Math.sqrt(Math.max(model.sigma ** 2 - 2 * model.tau ** 2, 1));
  const out = new Uint8Array(n * 63), st = new Float64Array(64), alive = new Uint8Array(64);
  for (let k = 0; k < n; k++) {
    for (let i = 0; i < 64; i++) {
      const t = slots[i].teams, a = em[t[0]] * pts + tau * u.normal();
      if (t.length === 1) st[i] = a;
      else { const b = em[t[1]] * pts + tau * u.normal(); st[i] = a - b + noise * u.normal() > 0 ? a : b; }
      alive[i] = i;
    }
    for (let g = 0, len = 64, o = k * 63; len > 1; len >>= 1)
      for (let i = 0; i < len; i += 2, g++) { const a = alive[i], b = alive[i + 1]; out[o + g] = alive[i >> 1] = st[a] - st[b] + noise * u.normal() > 0 ? a : b; }
  }
  return out;
}

/** The public's chance of picking slot i over slot j in round r (0 = round of 64). */
export function publicPick(slots) {
  const s = slots.map((x) => PUBLIC.em * x.em - PUBLIC.seed * Math.log(x.seed)), top = Math.max(...slots.map((x) => x.em));
  const late = slots.map((x) => (x.em === top ? PUBLIC.favorite : 0));
  return (i, j, r, scale = 1) => 1 / (1 + Math.exp(r < 4 ? scale * (s[j] - s[i]) : late[j] - late[i]));
}

/** n brackets filled in by the public, one Uint8Array of n picks per game. */
export function publicBrackets(slots, n, u) {
  const P = publicPick(slots), cols = Array.from({ length: 63 }, () => new Uint8Array(n)), alive = new Uint8Array(64);
  for (let k = 0; k < n; k++) {
    const keen = Math.exp(PUBLIC.keen + PUBLIC.spread * u.normal());
    for (let i = 0; i < 64; i++) alive[i] = i;
    for (let g = 0, len = 64, r = 0; len > 1; len >>= 1, r++)
      for (let i = 0; i < len; i += 2, g++) { const a = alive[i], b = alive[i + 1]; cols[g][k] = alive[i >> 1] = u() < P(a, b, r, keen) ? a : b; }
  }
  return cols;
}

/** Share of brackets that send each slot through each round: [64][6]. */
export function publicReach(slots) {
  const P = publicPick(slots), out = slots.map(() => new Array(6).fill(0));
  const z = [-1.6, -0.8, 0, 0.8, 1.6].map((x) => [x, Math.exp(-x * x / 2)]), all = z.reduce((a, [, w]) => a + w, 0);
  for (const [x, weight] of z) {                       // averaged over how closely people follow the favorites
    const keen = Math.exp(PUBLIC.keen + PUBLIC.spread * x);
    let cur = new Array(64).fill(1);
    for (let r = 0; r < 6; r++) {
      const w = 1 << r;
      cur = cur.map((c, i) => { const b = ((i >> r) ^ 1) << r; let s = 0; for (let j = b; j < b + w; j++) s += cur[j] * P(i, j, r, keen); return c * s; });
      cur.forEach((v, i) => { out[i][r] += v * weight / all; });
    }
  }
  return out;
}

export function reachOf(sims) {
  const n = sims.length / 63, out = Array.from({ length: 64 }, () => new Array(6).fill(0));
  for (let k = 0, o = 0; k < n; k++) for (let g = 0; g < 63; g++, o++) out[sims[o]][LEVEL[g]] += 1 / n;
  return out;
}

/** Overrides as rules for each game. locks: [{slot, kind: "must" | "cant", wins}] where wins is
 *  the number of wins it takes to reach the round. Returns {forced, cap} or {error: [slot, slot?]}. */
export function rules(locks) {
  const forced = new Int8Array(63).fill(-1), cap = new Int8Array(64).fill(6);
  for (const l of locks) if (l.kind === "cant") cap[l.slot] = Math.min(cap[l.slot], l.wins - 1);
  for (const l of locks) if (l.kind === "must") {
    if (cap[l.slot] < l.wins) return { error: [l.slot] };
    for (let r = 0; r < l.wins; r++) {
      const g = gameOf(l.slot, r);
      if (forced[g] >= 0 && forced[g] !== l.slot) return { error: [forced[g], l.slot] };
      forced[g] = l.slot;
    }
  }
  return { forced, cap };
}
const allowed = (R, slot, g, r) => (R.forced[g] < 0 || R.forced[g] === slot) && r < R.cap[slot];

/** The bracket with the most expected points that keeps to the rules, or null if none can. */
export function chalk(reach, value, R) {
  let V = Array.from({ length: 64 }, () => 0);
  const from = [];
  for (let r = 0; r < 6; r++) {
    const w = 1 << r, nx = [], pick = [];
    for (let i = 0; i < 64; i++) {
      const b = ((i >> r) ^ 1) << r;
      let best = b; for (let j = b; j < b + w; j++) if (V[j] > V[best]) best = j;
      pick.push(best);
      nx.push(allowed(R, i, gameOf(i, r), r) && V[best] > -Infinity ? V[i] + V[best] + reach[i][r] * value(r, i) : -Infinity);
    }
    from.push(pick); V = nx;
  }
  const top = V.indexOf(Math.max(...V));
  if (V[top] === -Infinity) return null;
  const out = new Uint8Array(63);
  const fill = (slot, r) => { if (r < 0) return; out[gameOf(slot, r)] = slot; fill(slot, r - 1); fill(from[r][slot], r - 1); };
  fill(top, 5);
  return out;
}

const gcd = (a, b) => (b ? gcd(b, a % b) : a);

/** In each simulated tournament, the chance of winning the pool with any score: a table of
 *  [score] for each tournament. Ties split the win. size counts our own entry. */
function payoff(sims, cols, W, max, size) {
  const n = sims.length / 63, M = cols[0].length, out = new Float32Array(n * (max + 1));
  const sc = new Uint16Array(M), hist = new Uint32Array(max + 1);
  for (let k = 0; k < n; k++) {
    sc.fill(0); hist.fill(0);
    for (let g = 0; g < 63; g++) {
      const win = sims[k * 63 + g], w = W[g * 64 + win], col = cols[g];
      for (let m = 0; m < M; m++) if (col[m] === win) sc[m] += w;
    }
    for (let m = 0; m < M; m++) hist[sc[m]]++;
    let below = 0;
    for (let s = 0, o = k * (max + 1); s <= max; s++, o++) {
      // half a bracket is held above every score, so no score is ever a certain win
      const f = below / (M + 0.5), e = hist[s] / (M + 0.5);
      out[o] = e ? ((f + e) ** size - f ** size) / (size * e) : f ** (size - 1);
      below += hist[s];
    }
  }
  return out;
}

const scores = (picks, sims, W) => {
  const n = sims.length / 63, sc = new Uint16Array(n);
  for (let k = 0, o = 0; k < n; k++) for (let g = 0; g < 63; g++, o++) if (sims[o] === picks[g]) sc[k] += W[g * 64 + picks[g]];
  return sc;
};
const worth = (sc, T, max) => { let s = 0; for (let k = 0, o = 0; k < sc.length; k++, o += max + 1) s += T[o + sc[k]]; return s / sc.length; };

/** Send `slot` through round r, and as far as the team it knocks out was going: the changed
 *  games as [game, pick], or null when it breaks a rule. */
function move(p, slot, r, R) {
  const ch = [];
  let old = -1;
  for (let q = 0; q < 6; q++) {
    const g = gameOf(slot, q);
    if (q <= r) { if (p[g] === slot) continue; old = p[g]; }
    else if (p[g] !== old && !ch.some(([h, , was]) => gameOf(was, q) === g && p[g] === was)) break;
    if (!allowed(R, slot, g, q)) return null;
    ch.push([g, slot, p[g]]);
  }
  return ch.length ? ch : null;
}

/**
 * opts: {size, points: [6], seedBonus, locks, seed, sims, onProgress}
 * Returns picks (slot by game), the estimated chance to win the pool on fresh simulations, the
 * same for the bracket of favorites, and each slot's real and public chances by round.
 */
export function optimize(d, opts) {
  const { size, points, seedBonus = false, locks = [], seed = 1, sims: n = 4000, onProgress = () => {} } = opts;
  const slots = slotsOf(d), em = d.stages[0].em, u = rng(seed), R = rules(locks);
  if (R.error) return { error: "conflict", slots: R.error };
  const value = (r, i) => points[r] + (seedBonus ? slots[i].seed : 0);
  // scores in the smallest whole units that keep them exact
  let unit = 0; for (let r = 0; r < 6; r++) for (let i = 0; i < 64; i++) unit = gcd(unit, value(r, i));
  if (!unit) return { error: "points" };
  const W = new Uint16Array(63 * 64); let max = 0;
  for (let g = 0; g < 63; g++) { let hi = 0; for (let i = 0; i < 64; i++) hi = Math.max(hi, W[g * 64 + i] = value(LEVEL[g], i) / unit); max += hi; }
  const train = simulate(slots, em, d.model, n, u), test = simulate(slots, em, d.model, n, u);
  const reach = reachOf(simulate(slots, em, d.model, 20000, u));
  const free = rules([]);
  const favorites = chalk(reach, value, free), base = chalk(reach, value, R);
  if (!base) return { error: "impossible" };
  onProgress(0.05);
  const cols = publicBrackets(slots, size > 100 ? 4000 : 2000, u);
  const T = payoff(train, cols, W, max, size); onProgress(0.35);
  // starts: the favorites' bracket, and one built around each leading contender
  const starts = [base];
  for (const c of slots.map((_, i) => i).sort((a, b) => reach[b][5] - reach[a][5]).slice(0, 8)) {
    const Q = rules([...locks, { slot: c, kind: "must", wins: 6 }]), b = Q.error ? null : chalk(reach, value, Q);
    if (b && b[62] !== base[62]) starts.push(b);
  }
  const all = []; for (let i = 0; i < 64; i++) for (let r = 0; r < 6; r++) if (reach[i][r] > 0.002) all.push([i, r]);
  let best = null;
  starts.forEach((s, at) => {
    const p = Uint8Array.from(s), sc = scores(p, train, W), nx = new Uint16Array(n);
    let val = worth(sc, T, max), since = 0;
    for (let i = all.length - 1; i > 0; i--) { const j = Math.floor(u() * (i + 1)); [all[i], all[j]] = [all[j], all[i]]; }
    for (let i = 0; since < all.length; i = (i + 1) % all.length) {
      since++;
      const ch = move(p, all[i][0], all[i][1], R);
      if (!ch) continue;
      nx.set(sc);
      for (const [g, now, was] of ch) { const a = W[g * 64 + now], b = W[g * 64 + was]; for (let k = 0, o = g; k < n; k++, o += 63) { const w = train[o]; if (w === now) nx[k] += a; else if (w === was) nx[k] -= b; } }
      const v = worth(nx, T, max);
      if (v > val + 1e-7) { val = v; sc.set(nx); for (const [g, now] of ch) p[g] = now; since = 0; }
    }
    if (!best || val > best.val) best = { val, p };
    onProgress(0.35 + 0.35 * (at + 1) / starts.length);
  });
  const T2 = payoff(test, cols, W, max, size);          // fresh tournaments: the search can't have fitted to these
  const mean = (x) => x.reduce((a, b) => a + b, 0) / x.length;
  const rate = (p) => { const s = scores(p, test, W); return { win: worth(s, T2, max), points: mean(s) * unit }; };
  onProgress(1);
  return { picks: [...best.p], ...rate(best.p), favorites: { picks: [...favorites], ...rate(favorites) }, reach, pub: publicReach(slots), size, sims: n };
}

/** The real winners by slot and game once the tournament is over, or null. */
export function actual(d) {
  if (!d.finished) return null;
  const slots = slotsOf(d), at = {}, by = Object.fromEntries(d.games.map((g) => [g.pos, g]));
  slots.forEach((s, i) => s.teams.forEach((t) => { at[t] = i; }));
  const out = new Uint8Array(63);
  const walk = (g) => { const s = at[g.won]; out[gameOf(s, g.round - 1)] = s; if (g.round > 1) g.slots.forEach(([, x]) => walk(by[x])); };
  walk(d.games.reduce((a, g) => (g.pos > a.pos ? g : a)));
  return out;
}

/** What a set of picks scored in a finished tournament, and the share of public brackets it beat. */
export function graded(d, picks, points, seedBonus, seed = 2) {
  const won = actual(d);
  if (!won) return null;
  const slots = slotsOf(d), v = (g) => points[LEVEL[g]] + (seedBonus ? slots[won[g]].seed : 0);
  const cols = publicBrackets(slots, 4000, rng(seed)), sc = new Float64Array(4000);
  let mine = 0, right = 0;
  for (let g = 0; g < 63; g++) { if (picks[g] === won[g]) { mine += v(g); right++; } for (let m = 0; m < 4000; m++) if (cols[g][m] === won[g]) sc[m] += v(g); }
  let b = 0; for (const s of sc) b += s < mine ? 1 : s === mine ? 0.5 : 0;
  return { points: mine, right, beat: b / 4000 };
}
