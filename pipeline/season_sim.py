"""Full-season simulation: every remaining scheduled game, 10,000 times (DESIGN.md,
"Season simulation").

Each run draws a strength offset for every team and then plays out its division's schedule,
so one run's surprise team is a surprise in all its games. The offset is taken out of the
single-game noise: every game keeps exactly its pregame win probability, and only the spread
of season totals widens. TAU (points) was set on 2025-26 (reports/phase4/season-sim.md): with
exact ratings (TAU 0) the 80% range held 67-69% of real records from late December; with
TAU 3 it held 78-80%, in all three divisions.

Games against another division aren't on the rating scale; they use how often the higher
division has won such games in this database, by venue.
"""
from __future__ import annotations

import collections
import math
from statistics import NormalDist

import numpy as np

from . import conf_tourney
from .bids import Bids, cdf, open_for, swing
from .ratings import predict

SIMS = 10_000
TAU = 3.0
LEVEL = {"d1": 0, "d2": 1, "d3": 2}
_z = NormalDist().inv_cdf


def crossover_rates(conn) -> dict:
    """{(higher level, lower level, venue of the higher team): its win rate}."""
    n = collections.defaultdict(lambda: [0, 0])
    for g in conn.execute(
            """SELECT g.home_score hs, g.away_score s, COALESCE(g.neutral,0) n,
                      h.division hd, a.division ad FROM games g
               LEFT JOIN team_seasons h ON h.team_id=g.home_id AND h.season_id=g.season_id
               LEFT JOIN team_seasons a ON a.team_id=g.away_id AND a.season_id=g.season_id
               WHERE g.status='final' AND g.home_score<>g.away_score"""):
        hl, al = LEVEL.get(g["hd"], 3), LEVEL.get(g["ad"], 3)
        if hl == al:
            continue
        home_high = hl < al
        k = (min(hl, al), max(hl, al), "N" if g["n"] else "H" if home_high else "A")
        n[k][0] += (g["hs"] > g["s"]) == home_high
        n[k][1] += 1
    return {k: (w + 2) / (t + 3) for k, (w, t) in n.items()}


def home_prob(g, fit: dict, rates: dict) -> tuple[float, bool]:
    """(home win probability, whether it comes from the ratings)."""
    hl, al = LEVEL.get(g["hd"], 3), LEVEL.get(g["ad"], 3)
    if hl == al:
        p = predict(fit, g["home_id"], g["away_id"], bool(g["neutral"]), bool(g["is_conference"]))
        return (p["home_win_prob"], True) if p else (0.5, False)
    k = (min(hl, al), max(hl, al), "N" if g["neutral"] else "H" if hl < al else "A")
    r = rates.get(k, 0.75)
    return (r if hl < al else 1 - r), False


def simulate(conn, sid: int, div: str, fit: dict, today: str, rates: dict, rng,
             sims: int = SIMS, regions: dict | None = None, horizon: set[int] | None = None,
             stakes: dict | None = None) -> dict[int, dict]:
    """{team_id: projection} for a division, from the standings and schedule as they are now.

    proj_w / proj_l: mean final regular-season record; lo / hi: 80% range of final wins;
    dist: [[wins, share], ...]; c*: conference record; title: share of the regular-season
    title (ties split it); top4: chance of a top-4 finish (ties broken at random).
    With `regions` ({conf_id: D2 region}), bid: NCAA tournament odds (bids.py). `stakes` is filled
    with {game_id: {"title", "bid", "top"}} for the games in `horizon`, each bids.swing for (home,
    away): the conference regular-season title, the NCAA bid and a top seed; in conference tournament
    games, "ct" too: winning that tournament."""
    teams, conf = {}, {}
    for r in conn.execute("SELECT team_id, conf_id FROM team_seasons WHERE season_id=? AND "
                          "division=?", (sid, div)):
        teams[r["team_id"]] = len(teams)
        if r["conf_id"] and "independent" not in r["conf_id"]:
            conf[r["team_id"]] = r["conf_id"]
    n = len(teams)
    W, L, CW, CL, left, cleft = (np.zeros(n, dtype=int) for _ in range(6))
    watch: dict = {}                        # games in `horizon`: (home, away, home won, its chance in each run, conference)
    todo, done, real = [], [], []           # real: conference tournament games
    coming = {}
    for g in conn.execute(
            """SELECT g.game_id, g.date, g.home_id, g.away_id, g.status, g.home_score, g.away_score,
                      COALESCE(g.neutral,0) neutral, g.is_conference, g.game_type,
                      h.division hd, a.division ad FROM games g
               LEFT JOIN team_seasons h ON h.team_id=g.home_id AND h.season_id=g.season_id
               LEFT JOIN team_seasons a ON a.team_id=g.away_id AND a.season_id=g.season_id
               WHERE g.season_id=? AND (h.division=? OR a.division=?)
                 AND g.status IN ('final','scheduled','live')""", (sid, div, div)):
        h, a = teams.get(g["home_id"]), teams.get(g["away_id"])
        is_conf = bool(g["is_conference"]) and conf.get(g["home_id"]) is not None \
            and conf.get(g["home_id"]) == conf.get(g["away_id"])
        if g["game_type"] == "conf_tourney":
            hs, s = g["home_score"], g["away_score"]
            real.append((g["date"], h, a, hs > s if g["status"] == "final" and hs != s
                         and None not in (hs, s) else None))
            if g["status"] != "final":
                if horizon and g["game_id"] in horizon and None not in (h, a):
                    coming[h, a] = g["game_id"]
                continue
        if g["status"] == "final":
            if g["home_score"] is None or g["away_score"] is None or g["home_score"] == g["away_score"]:
                continue
            won = g["home_score"] > g["away_score"]
            if h is not None and a is not None:
                done.append((h, a, won, bool(g["neutral"])))
            if g["game_type"] == "conf_tourney":
                continue
            for t, w in ((h, won), (a, not won)):
                if t is not None:
                    (W if w else L)[t] += 1
                    if is_conf:
                        (CW if w else CL)[t] += 1
        elif g["date"] >= today and g["game_type"] != "ncaa":
            todo.append((g, h, a, is_conf))
            for t in (h, a):
                if t is not None:
                    left[t] += 1
                    cleft[t] += is_conf
    sigma = fit["sigma"]
    noise = math.sqrt(max(sigma ** 2 - 2 * TAU ** 2, 1.0))
    offset = rng.normal(0, TAU, (n, sims)).astype(np.float32)
    w = np.repeat(W[:, None], sims, axis=1).astype(np.int16)
    cw = np.repeat(CW[:, None], sims, axis=1).astype(np.int16)
    bid = Bids(conn, sid, div, teams, conf, fit, offset, regions) \
        if regions is not None and fit["teams"] and open_for(div, today, last_day=stakes is not None) else None
    if bid:
        bid.real = conf_tourney.settle(real)
        bid.coming = coming
        for h, a, won, neutral in done:
            bid.game(h, a, np.full(sims, won), neutral)
    for g, h, a, is_conf in todo:
        p, rated = home_prob(g, fit, rates)
        if rated and h is not None and a is not None:
            m = sigma * _z(min(max(p, 1e-6), 1 - 1e-6))
            lean = m + offset[h] - offset[a]
            hw = lean + rng.normal(0, noise, sims) > 0
        else:
            lean = None
            hw = rng.random(sims) < p
        if bid and h is not None and a is not None:
            bid.game(h, a, hw, bool(g["neutral"]))
        if stakes is not None and horizon and g["game_id"] in horizon and h is not None and a is not None:
            watch[g["game_id"]] = (h, a, hw, None if lean is None else cdf(lean / noise), is_conf)
        for t, won in ((h, hw), (a, ~hw)):
            if t is not None:
                w[t] += won
                if is_conf:
                    cw[t] += won

    title, top4 = np.zeros(n), np.zeros(n)
    share = np.zeros((n, sims), np.float32)
    groups = collections.defaultdict(list)
    for t, c in conf.items():
        groups[c].append(teams[t])
    for ix in groups.values():
        ix = np.array(ix)
        pct = cw[ix] / np.maximum(CW + CL + cleft, 1)[ix][:, None]
        best = pct >= pct.max(axis=0) - 1e-9
        share[ix] = best / best.sum(axis=0)
        title[ix] = share[ix].mean(axis=1)
        order = np.argsort(-(pct + rng.random(pct.shape) * 1e-6), axis=0)
        place = np.empty_like(order)
        np.put_along_axis(place, order, np.arange(len(ix))[:, None], axis=0)
        top4[ix] = (place < 4).mean(axis=1)

    bids = bid.result(cw / np.maximum(CW + CL + cleft, 1)[:, None], noise, rng) if bid else {}
    if stakes is not None:
        # a title needs the whole conference schedule: until a round robin is listed, one game looks like everything
        full = {i for ix in groups.values() if len(ix) >= 3 and np.mean((CW + CL + cleft)[ix]) >= len(ix) - 1 for i in ix}
        seasons = [("bid", bid.inside), ("top", bid.top)] if bid else []
        for gid, (h, a, won, p, is_conf) in watch.items():
            goals = seasons + ([("title", share)] if is_conf and h in full else [])
            stakes[gid] = {k: (swing(x[h], won, p), swing(x[a], ~won, None if p is None else 1 - p)) for k, x in goals}
        for gid, (h, a, won, met) in (bid.watch if bid else {}).items():
            stakes[gid] = {k: (swing(x[h], won, None, met), swing(x[a], ~won, None, met)) for k, x in (*seasons, ("ct", bid.ct))}
    out = {}
    for t, i in teams.items():
        games, cgames = int(W[i] + L[i] + left[i]), int(CW[i] + CL[i] + cleft[i])
        pw, pc = float(w[i].mean()), float(cw[i].mean())
        lo, hi = np.percentile(w[i], [10, 90], method="nearest")
        vals, counts = np.unique(w[i], return_counts=True)
        out[t] = {"proj_w": round(pw, 1), "proj_l": round(games - pw, 1), "games": games,
                  "left": int(left[i]), "lo": int(lo), "hi": int(hi),
                  "dist": [[int(v), round(c / sims, 4)] for v, c in zip(vals, counts) if c / sims >= 0.002],
                  "cproj_w": round(pc, 1), "cproj_l": round(cgames - pc, 1), "cleft": int(cleft[i]),
                  "title": round(float(title[i]), 4) if t in conf else None,
                  "top4": round(float(top4[i]), 4) if t in conf else None,
                  "bid": bids.get(t)}
    return out
