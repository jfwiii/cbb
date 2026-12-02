"""BPM-style player rating: box plus-minus calibrated to team results (DESIGN.md, Phase 5).

A single college season of on/off data is almost pure noise (split-half correlation 0.08), so
player-level coefficients can't be fitted to it the way NBA BPM is fitted to multi-year RAPM.
Instead, per-event values come from team seasons, where the signal is strong: team offensive and
defensive ratings (adjusted, vs. the division average) regressed on team box-score rates per 100
possessions, 2023-24 and 2024-25, all divisions (offense R2 0.82; defense R2 0.57 with opponents'
misses and non-steal turnovers as uncredited controls).

A player's raw rating applies those values to his per-100 rates on the floor, relative to the
average for his position (guards vs. forwards/centers) in his division. Rebounds are largely
shared with teammates, so individual credit is a share of the team value (defensive 25%,
offensive 60%, chosen by the next-season test). Then each team's ratings get a constant so the
minutes-weighted sum equals the team's adjusted rating, as BPM does: that carries defense the box
score can't see and the strength of opponents.

Test (reports/phase5/bpm.md): returning players' BPM, weighted by next-season minutes, lifts the
out-of-sample R2 of next-season team rating from 0.678 (last season's rating and returning
minutes) to 0.699; an ORtg + Usg value lowers it to 0.458.
"""
from __future__ import annotations

import collections
import sqlite3

# Points per 100 possessions per event (team-level fit; see module docstring).
OFF_VALUE = {"p2m": 0.858, "p3m": 1.727, "ftm": 0.695, "fgx": -0.818, "ftx": -0.552,
             "oreb": 0.883 * 0.6, "ast": 0.172, "tov": -0.952}
DEF_VALUE = {"dreb": 1.500 * 0.25, "stl": 1.648, "blk": 0.610, "pf": 0.137}
STATS = list(OFF_VALUE) + list(DEF_VALUE)


def _counts(p: dict) -> dict:
    return {"p2m": p["fgm"] - p["tpm"], "p3m": p["tpm"], "ftm": p["ftm"], "fgx": p["fga"] - p["fgm"],
            "ftx": p["fta"] - p["ftm"], "oreb": p["oreb"], "ast": p["ast"], "tov": p["tov"],
            "dreb": p["dreb"], "stl": p["stl"], "blk": p["blk"], "pf": p["pf"]}


def _pclass(position: str | None) -> str | None:
    c = (position or "").strip()[:1].upper()
    return "G" if c == "G" else "F" if c in ("F", "C") else None


def compute(conn: sqlite3.Connection, sid: int, players: dict[int, list[dict]],
            ratings: dict[int, tuple[float, float, float, str]], mu: dict[str, float]) -> None:
    """Add "bpm", "obpm", "dbpm" to each player row in `players` ({team_id: [rows]}).

    ratings: {team_id: (adj_em, adj_o, adj_d, division)}; mu: {division: average efficiency}."""
    poss = {r[0]: r[1] for r in conn.execute(
        "SELECT b.team_id, SUM(b.poss) FROM team_game_box b JOIN games g ON g.game_id=b.game_id "
        "WHERE g.season_id=? GROUP BY b.team_id", (sid,))}
    rates = {}
    acc = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0]))
    for tid, plist in players.items():
        if tid not in ratings or not poss.get(tid):
            continue
        div = ratings[tid][3]
        for p in plist:
            w = (p.get("min_pct") or 0) / 100           # share of the game on the floor; team sum 5
            if w <= 0:
                continue
            on_poss = poss[tid] * w
            c = _counts(p)
            rate = {n: 100 * c[n] / on_poss for n in STATS}
            rates[(tid, p["player_id"])] = (w, rate)
            if w >= 0.1:
                for key in ((div, _pclass(p.get("position"))), (div, None)):
                    for n in STATS:
                        acc[key][n][0] += rate[n] * w
                        acc[key][n][1] += w
    avg = {k: {n: v[0] / v[1] for n, v in d.items() if v[1]} for k, d in acc.items()}
    for tid, plist in players.items():
        if tid not in ratings:
            continue
        em, o, d, div = ratings[tid]
        m = mu.get(div)
        raw = {}
        for p in plist:
            x = rates.get((tid, p["player_id"]))
            if not x or m is None:
                continue
            w, rate = x
            pa = avg.get((div, _pclass(p.get("position")))) or avg.get((div, None))
            if not pa:
                continue
            raw[p["player_id"]] = (w, sum(v * (rate[n] - pa[n]) for n, v in OFF_VALUE.items()),
                                   sum(v * (rate[n] - pa[n]) for n, v in DEF_VALUE.items()))
        W = sum(v[0] for v in raw.values())
        if not W:
            continue
        o_adj = ((o - m) - sum(v[0] * v[1] for v in raw.values())) / W
        d_adj = ((m - d) - sum(v[0] * v[2] for v in raw.values())) / W
        for p in plist:
            v = raw.get(p["player_id"])
            if v:
                p["obpm"], p["dbpm"] = v[1] + o_adj, v[2] + d_adj
                p["bpm"] = p["obpm"] + p["dbpm"]
