"""Opponent-adjusted player stats. reports/phase5/opponent-adjusted.md

`season` makes the Players page's "Adjust for opponents" values, for the five stats where the
offline test found the adjustment worthwhile. The test:

    python -m pipeline.opp_adjust test --db cbb.sqlite --out results.json

Opponent effects: each team-game rate = league + team + opponent + venue, weighted by attempts, with
teams and opponents shrunk as random effects (variances by EM, so a stat opponents don't really
control shrinks to nothing by itself). In-division games only.
Adjusted player rate = total / sum over his games of (attempts x expected multiplier), where the
multiplier is the league rate plus the opponent's and venue's effects, over the league rate.
"""
from __future__ import annotations

import argparse
import collections
import json
import sqlite3

import numpy as np

from .players import STATS, oliver

SPLIT = "01-01"           # first half: games before January 1
MIN_MINUTES = 100         # in each half

# stat: (team numerator, team denominator) from team t and opponent o; player numerator and
# denominator from player p, with s = his share of a lineup spot's minutes in the game
TEAM = {
    "2P%": lambda t, o: (t["fgm"] - t["tpm"], t["fga"] - t["tpa"]),
    "3P%": lambda t, o: (t["tpm"], t["tpa"]),
    "FT%": lambda t, o: (t["ftm"], t["fta"]),
    "eFG%": lambda t, o: (t["fgm"] + .5 * t["tpm"], t["fga"]),
    "TS%": lambda t, o: (t["pts"], 2 * (t["fga"] + .44 * t["fta"])),
    "Rim%": lambda t, o: (t["rim_m"], t["rim_a"]),
    "Mid%": lambda t, o: (t["jumper_m"], t["jumper_a"]),
    "3PA rate": lambda t, o: (t["tpa"], t["fga"]),
    "FT rate": lambda t, o: (t["ftm"], t["fga"]),
    "TOV%": lambda t, o: (t["tov"], t["fga"] + .44 * t["fta"] + t["tov"]),
    "ORB%": lambda t, o: (t["oreb"], t["oreb"] + o["dreb"]),
    "DRB%": lambda t, o: (t["dreb"], t["dreb"] + o["oreb"]),
    "AST%": lambda t, o: (t["ast"], t["fgm"]),
    "STL%": lambda t, o: (t["stl"], o["poss"]),
    "BLK%": lambda t, o: (t["blk"], o["fga"] - o["tpa"]),
    "Pts/100": lambda t, o: (t["pts"], (t["poss"] + o["poss"]) / 2),
}
ON_COURT = {"ORB%": "oreb", "DRB%": "dreb", "STL%": "stl", "BLK%": "blk", "Pts/100": "pts"}
ZONES = ("rim_m", "rim_a", "jumper_m", "jumper_a")


def player_rate(k, p, t, o, s):
    if k == "AST%":
        return p["ast"], np.maximum(s * t["fgm"] - p["fgm"], 0)
    n, d = TEAM[k](p if k not in ON_COURT else t, o)
    return (p[ON_COURT[k]], s * d) if k in ON_COURT else (n, d)


OUTSIDE = ("d1", "d2", "d3", "other")       # opponents from elsewhere: one shared "team" per level


def outside_games(conn, sid, div):
    """Validated games against other divisions and non-NCAA teams, as rows like factors.team_games;
    the opponent is its level: -1 for D1 to -4 for non-NCAA."""
    from .factors import STAT_KEYS
    rows = []
    for r in conn.execute(
            f"""SELECT g.game_id, g.date, g.home_id, COALESCE(g.neutral,0), b.team_id, ob.division,
                   {','.join('b.' + k for k in STAT_KEYS)}, {','.join('o.' + k for k in STAT_KEYS)}
                FROM team_game_box b JOIN team_game_box o ON o.game_id=b.game_id AND o.team_id=b.opp_id
                JOIN games g ON g.game_id=b.game_id
                JOIN game_quality q ON q.game_id=g.game_id AND q.ok_for_ratings=1
                JOIN team_seasons tb ON tb.team_id=b.team_id AND tb.season_id=g.season_id
                LEFT JOIN team_seasons ob ON ob.team_id=b.opp_id AND ob.season_id=g.season_id
                WHERE g.season_id=? AND tb.division=? AND COALESCE(ob.division,'')<>?""", (sid, div, div)):
        lvl, n = r[5] if r[5] in OUTSIDE else "other", len(STAT_KEYS)
        rows.append({"game_id": r[0], "date": r[1], "team": r[4], "opp": -1 - OUTSIDE.index(lvl),
                     "venue": 0 if r[3] else (1 if r[2] == r[4] else -1),
                     "o": dict(zip(STAT_KEYS, (x or 0 for x in tuple(r)[6:6 + n]))),
                     "d": dict(zip(STAT_KEYS, (x or 0 for x in tuple(r)[6 + n:])))})
    return rows


def load(conn, sid, div, outside=False):
    """Column arrays for a division-season: team-games (both sides) and player-games pointing at them."""
    from .factors import team_games
    conn.row_factory = sqlite3.Row
    rows = team_games(conn, sid, div) + (outside_games(conn, sid, div) if outside else [])
    mins = {(r[0], r[1]): r[2] or 40 for r in conn.execute(
        "SELECT b.game_id,b.team_id,b.minutes FROM team_game_box b JOIN games g USING(game_id) WHERE g.season_id=?", (sid,))}
    zt = {(r[0], r[1]): tuple(r)[2:] for r in conn.execute(
        f"SELECT z.game_id,z.team_id,{','.join('z.' + z for z in ZONES)} FROM pbp_team_game z JOIN games g USING(game_id) "
        "JOIN pbp_game q USING(game_id) WHERE g.season_id=? AND q.reconciled=1", (sid,))}
    T = {k: np.array([r["o"][k] for r in rows], float) for k in rows[0]["o"]}
    O = {k: np.array([r["d"][k] for r in rows], float) for k in rows[0]["o"]}
    for i, z in enumerate(ZONES):
        T[z] = np.array([(zt.get((r["game_id"], r["team"])) or (0,) * 4)[i] or 0 for r in rows], float)
    teams = sorted({r["team"] for r in rows}) + ([-1, -2, -3, -4] if outside else [])
    ix = {t: i for i, t in enumerate(teams)}
    G = {"team": np.array([ix[r["team"]] for r in rows]), "opp": np.array([ix[r["opp"]] for r in rows]),
         "free": 4 if outside else 0, "venue": np.array([r["venue"] for r in rows], float),
         "min": np.array([mins[(r["game_id"], r["team"])] for r in rows], float),
         "half": np.array([0 if f"{sid - 1}-08" <= r["date"] < f"{sid}-{SPLIT}" else 1 for r in rows])}
    at = {(r["game_id"], r["team"]): i for i, r in enumerate(rows)}
    zp = {(r[0], r[1]): tuple(r)[2:] for r in conn.execute(
        f"SELECT z.game_id,z.player_id,{','.join('z.' + z for z in ZONES)} FROM pbp_player_game z JOIN games g USING(game_id) "
        "JOIN pbp_game q USING(game_id) WHERE g.season_id=? AND q.reconciled=1", (sid,))}
    cols = [c for c in STATS]
    P = collections.defaultdict(list)
    pg, pid = [], []
    for r in conn.execute(f"SELECT b.game_id,b.team_id,b.player_id,b.minutes,{','.join('b.' + c for c in cols)} "
                          "FROM player_game_box b JOIN games g USING(game_id) WHERE g.season_id=? AND b.minutes>0", (sid,)):
        i = at.get((r[0], r[1]))
        if i is None:
            continue
        pg.append(i)
        pid.append((r[2], r[1]))
        P["min"].append(r[3])
        for j, c in enumerate(cols):
            P[c].append(r[4 + j] or 0)
        z = zp.get((r[0], r[2])) or (0,) * 4
        for c, v in zip(ZONES, z):
            P[c].append(v or 0)
    keys = sorted(set(pid))
    kx = {k: i for i, k in enumerate(keys)}
    P = {k: np.array(v, float) for k, v in P.items()}
    P["id"] = np.array([kx[k] for k in pid])
    P["tg"] = np.array(pg)
    pos = {(r[0], r[1]): (r[2] or " ")[:1].upper() for r in conn.execute(
        "SELECT player_id,team_id,position FROM player_seasons WHERE season_id=?", (sid,))}
    meta = {"keys": keys, "pteam": np.array([ix[k[1]] for k in keys]), "teams": teams,
            "guard": np.array([pos.get(k, "") == "G" for k in keys])}
    return G, T, O, P, meta


def effects(num, den, G, n, iters=40):
    """(mu, home, opponent effects, diagnostics): weighted mixed model, variances by EM."""
    ok = den > 0
    y, w = num[ok] / den[ok], den[ok]
    a, b, v = G["team"][ok], G["opp"][ok], G["venue"][ok]
    m, free = 2 + 2 * n, G.get("free", 0)         # the last `free` opponents aren't shrunk
    idx = np.stack([np.zeros(len(y), int), np.ones(len(y), int), 2 + a, 2 + n + b], 1)
    val = np.stack([np.ones(len(y)), v, np.ones(len(y)), np.ones(len(y))], 1)
    A, rhs = np.zeros((m, m)), np.zeros(m)
    for i in range(4):
        np.add.at(rhs, idx[:, i], w * val[:, i] * y)
        for j in range(4):
            np.add.at(A, (idx[:, i], idx[:, j]), w * val[:, i] * val[:, j])
    A[1, 1] += 1e-9 * A[0, 0]            # solvable even if every game is at a neutral site
    mu0 = np.average(y, weights=w)
    tot = np.sum(w * (y - mu0) ** 2) / len(y)
    tot = max(tot, 1e-9)
    low = 1e-5 * tot / w.mean()          # floors keep the matrix solvable when an effect is nil
    se, st, so = tot, tot / w.mean() / 5, tot / w.mean() / 10
    S = [slice(2, 2 + n - free), slice(2 + n, m - free)]
    pen = np.ones(n)
    pen[n - free:] = 1e-9
    for _ in range(iters):
        R = A / se
        R[np.arange(2, 2 + n), np.arange(2, 2 + n)] += 1 / st
        R[np.arange(2 + n, m), np.arange(2 + n, m)] += pen / so
        C = np.linalg.inv(R)
        x = C @ (rhs / se)
        st2 = (x[S[0]] @ x[S[0]] + np.trace(C[S[0], S[0]])) / (n - free)
        so2 = (x[S[1]] @ x[S[1]] + np.trace(C[S[1], S[1]])) / (n - free)
        res = y - (val * x[idx]).sum(1)
        se2 = (np.sum(w * res ** 2) + np.sum(A * C)) / len(y)
        done = abs(so2 - so) < 1e-3 * so and abs(st2 - st) < 1e-3 * st
        se, st, so = max(se2, 1e-4 * tot), max(st2, low), max(so2, low)
        if done:
            break
    rel = 1 - np.mean(np.diag(C)[S[1]]) / so
    return x[0], x[1], x[2 + n:m], {"opp_sd": float(so ** .5), "team_sd": float(st ** .5),
                                 "opp_rel": float(rel), "home": float(x[1]), "mu": float(x[0])}


def half_ortg(G, T, O, P, meta, h):
    """Oliver ORtg and possessions used per player in a half, with the site's formula."""
    n, np_ = len(meta["teams"]), len(meta["keys"])
    g = np.ones(len(G["half"]), bool) if h is None else G["half"] == h
    tt = {k: np.bincount(G["team"][g], T[k][g], n) for k in STATS if k in T}
    oo = {k: np.bincount(G["team"][g], O[k][g], n) for k in STATS if k in T}
    tt["min"] = np.bincount(G["team"][g], 5 * G["min"][g], n)
    pg = g[P["tg"]]
    pp = {k: np.bincount(P["id"][pg], P[k][pg], np_) for k in (*STATS, "min")}
    out = np.full(np_, np.nan)
    for i in range(np_):
        if pp["min"][i] >= MIN_MINUTES:
            t = meta["pteam"][i]
            r = oliver({k: float(v[i]) for k, v in pp.items()}, {k: float(v[t]) for k, v in tt.items()},
                       {k: float(v[t]) for k, v in oo.items()})[0]
            out[i] = np.nan if r is None else r / 100
    return out, pp["fga"] + .475 * pp["fta"] + pp["tov"]


def halves(data):
    """{stat: per-player arrays}: raw and adjusted rates in each half, attempts, diagnostics."""
    G, T, O, P, meta = data
    n, npl = len(meta["teams"]), len(meta["keys"])
    tg = P["tg"]
    s = P["min"] / G["min"][tg]
    t, o = {k: v[tg] for k, v in T.items()}, {k: v[tg] for k, v in O.items()}
    mins = [np.bincount(P["id"][G["half"][tg] == h], P["min"][G["half"][tg] == h], npl) for h in (0, 1)]
    keep = (mins[0] >= MIN_MINUTES) & (mins[1] >= MIN_MINUTES)
    out = {}
    for k in [*TEAM, "ORtg"]:
        tn, td = TEAM["Pts/100" if k == "ORtg" else k](T, O)
        if k == "ORtg":
            num, den = None, P["fga"] + .475 * P["fta"] + P["tov"]
        else:
            num, den = player_rate(k, P, t, o, s)
        r = {}
        for h in (0, 1):
            g = G["half"] == h
            if td[g].sum() == 0:
                break
            mu, hm, d, diag = effects(tn[g], td[g], {a: b if a == "free" else b[g] for a, b in G.items()}, n)
            r[h] = (1 + (d[G["opp"]] + hm * G["venue"]) / mu, 1 + d[G["opp"]] / mu, diag)
        if len(r) < 2:
            continue
        q = {"diag": r[0][2]}
        for h in (0, 1):
            g = G["half"][tg] == h
            i = P["id"][g]
            D = np.bincount(i, den[g], npl)
            M = np.bincount(i, (den * r[h][0][tg])[g], npl)       # opponents and venue, own-half effects
            if k == "ORtg":
                raw = half_ortg(G, T, O, P, meta, h)[0]
            else:
                raw = np.bincount(i, num[g], npl) / np.where(D > 0, D, np.nan)
            q[f"raw{h + 1}"], q[f"den{h + 1}"] = raw, D
            q[f"adj{h + 1}"] = raw * D / np.where(M > 0, M, np.nan)
        ok = keep & (q["den1"] > 0) & (q["den2"] > 0) & np.isfinite(q["raw1"] + q["raw2"] + q["adj1"] + q["adj2"])
        q.update({a: b[ok] for a, b in q.items() if a != "diag"})
        q["key"] = np.where(ok)[0]
        q["guard"], q["cl"] = meta["guard"][ok], meta["pteam"][ok]
        out[k] = q
    return out


def shrink(x, d, k, m):
    return m + d / (d + k) * (x - m)


def best_shrink(x, d, y, w, grp):
    """x pulled toward its position group's average, with the pull that predicts y best."""
    m = np.zeros(len(x))
    for g in np.unique(grp):
        i = grp == g
        m[i] = np.average(x[i], weights=d[i])
    c = np.zeros(len(x))                       # re-centred on the target's group average
    for g in np.unique(grp):
        i = grp == g
        c[i] = np.average(y[i], weights=w[i])
    best = None
    for k in np.median(d) * np.geomspace(.05, 60, 40):
        p = c + d / (d + k) * (x - m)
        e = np.average((y - p) ** 2, weights=w)
        if best is None or e < best[0]:
            best = (e, p, k)
    return best


def judge(parts, seed=1, boot=400):
    """Pooled over division-seasons: does the adjustment help predict the second half?"""
    grp = np.concatenate([2 * i + p["guard"] for i, p in enumerate(parts)])
    cl = np.concatenate([1000 * i + p["cl"] for i, p in enumerate(parts)])
    v = {a: np.concatenate([p[a] for p in parts]) for a in ("raw1", "adj1", "raw2", "adj2", "den1", "den2")}
    w = v["den2"]
    res = {"n": len(w), "shift": float(np.sqrt(np.average((v["adj1"] - v["raw1"]) ** 2, weights=v["den1"])))}
    rng = np.random.default_rng(seed)
    u, ci = np.unique(cl, return_inverse=True)
    W = rng.multinomial(len(u), np.ones(len(u)) / len(u), boot).astype(float)
    for tgt in ("raw2", "adj2"):
        y = v[tgt]
        _, pr, _ = best_shrink(v["raw1"], v["den1"], y, w, grp)
        _, pa, _ = best_shrink(v["adj1"], v["den1"], y, w, grp)
        base = np.average((y - best_shrink(np.zeros(len(y)), v["den1"], y, w, grp)[1]) ** 2, weights=w)
        # slope: how much of the adjustment shows up later (1 = exactly right, 0 = none of it)
        cr = np.bincount(ci, w * ((y - pr) ** 2 - (y - pa) ** 2))
        cw = np.bincount(ci, w)
        x = pa - pr
        cx, cy = np.bincount(ci, w * x * x), np.bincount(ci, w * x * (y - pr))
        sl = (W @ cy) / (W @ cx)
        gain = (W @ cr) / (W @ cw) / base
        res[tgt] = {"r2_raw": float(1 - np.average((y - pr) ** 2, weights=w) / base),
                    "r2_adj": float(1 - np.average((y - pa) ** 2, weights=w) / base),
                    "gain": float(cr.sum() / cw.sum() / base), "gain_lo": float(np.quantile(gain, .05)),
                    "gain_hi": float(np.quantile(gain, .95)),
                    "slope": float(cy.sum() / cx.sum()), "slope_se": float(sl.std())}
    return res


def season(conn, sid: int, div: str) -> dict[tuple[int, int], dict]:
    """{(player_id, team_id): {ppg, ortg, ts, efg, ftr: how easy his schedule made it}}. Divide the
    unadjusted stat by it to adjust. Games outside the division count at face value (1), which
    predicted better than dropping them or rating the outside levels."""
    from .factors import team_games
    conn.row_factory = sqlite3.Row
    if len(team_games(conn, sid, div)) < 200:      # the first few days: too little to go on
        return {}
    G, T, O, P, meta = load(conn, sid, div, outside=True)
    n, npl, tg = len(meta["teams"]), len(meta["keys"]), P["tg"]
    share = P["min"] / G["min"][tg] * ((T["poss"] + O["poss"]) / 2)[tg]
    weight = {"ppg": ("Pts/100", share), "ortg": ("Pts/100", P["fga"] + .475 * P["fta"] + P["tov"]),
              **{key: (k, TEAM[k](P, None)[1]) for key, k in (("ts", "TS%"), ("efg", "eFG%"), ("ftr", "FT rate"))}}
    fits, out = {}, {}
    for key, (k, w) in weight.items():
        if k not in fits:
            mu, home, d, _ = effects(*TEAM[k](T, O), G, n)
            fits[k] = np.where(G["opp"] >= n - G["free"], 1, 1 + (d[G["opp"]] + home * G["venue"]) / mu)
        tot = np.bincount(P["id"], w, npl)
        out[key] = np.bincount(P["id"], w * fits[k][tg], npl) / np.where(tot > 0, tot, np.nan)
    return {key: {k: float(v[i]) for k, v in out.items() if np.isfinite(v[i])}
            for i, key in enumerate(meta["keys"])}


def _one(a):
    db, sid, div = a
    return (sid, div), halves(load(sqlite3.connect(db), sid, div))


def cmd_test(args):
    import multiprocessing as mp
    jobs = [(args.db, s, d) for s in args.seasons for d in ("d1", "d2", "d3")]
    with mp.Pool(4) as pool:
        R = dict(pool.map(_one, jobs, chunksize=1))
    out = {}
    for k in [*TEAM, "ORtg"]:
        out[k] = {}
        for name, sel in (("all", lambda s, d: True), *((x, lambda s, d, x=x: d == x) for x in ("d1", "d2", "d3"))):
            ps = [r[k] for (s, d), r in R.items() if k in r and sel(s, d)]
            if ps:
                out[k][name] = judge(ps)
        ds = [r[k]["diag"] for r in R.values() if k in r]
        out[k]["diag"] = {a: float(np.mean([d[a] for d in ds])) for a in ds[0]}
        a, t = out[k]["all"], out[k]["diag"]
        print(f"{k:9s} n={a['n']:5d} mu={t['mu']:.3f} oppSD={t['opp_sd']:.4f} rel={t['opp_rel']:.2f} shift={a['shift']:.4f} | "
              + " | ".join(f"{g}: R2 {a[g]['r2_raw']:.4f}>{a[g]['r2_adj']:.4f} gain {100 * a[g]['gain']:+.2f} [{100 * a[g]['gain_lo']:+.2f},{100 * a[g]['gain_hi']:+.2f}] slope {a[g]['slope']:.2f}±{a[g]['slope_se']:.2f}"
                           for g in ("raw2", "adj2")), flush=True)
    if args.out:
        json.dump(out, open(args.out, "w"), indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("test")
    p.add_argument("--db", required=True)
    p.add_argument("--seasons", type=int, nargs="*", default=[2024, 2025, 2026])
    p.add_argument("--out")
    p.set_defaults(fn=cmd_test)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
