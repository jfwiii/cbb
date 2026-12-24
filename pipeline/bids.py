"""NCAA tournament odds from the season simulation (DESIGN.md, "Tournament odds").

Every simulated season (season_sim.py) is carried through to a field: each conference plays a
tournament, its champion takes the automatic bid, and the rest go to the best results. The
committee's side is one number, wins above bubble (WAB): a team's wins minus what a bubble team
would have won against the same schedule. It called 103-105 of 110 D1 at-large bids in 2024-26
and beat rating margin in all three divisions. D2 bids are filled region by region.

The label comes from `al`, the chance of getting in when the team doesn't win its conference
tournament; `in` is the overall chance, with the automatic bid.

Conference tournaments use a generic bracket until tournament mode has the real formats, so the
odds stop the day before the first real ones start (UNTIL).
"""
from __future__ import annotations

import collections
import math
from statistics import NormalDist

import numpy as np

# The 2027 D1 field is 76: 32 automatic bids and 44 at-large (68 teams before that).
FIELD = {"d1": 76, "d2": 64, "d3": 64}
FIELD_BEFORE_2027 = {"d1": 68, "d2": 64, "d3": 64}
BUBBLE_RANK = {"d1": 46, "d2": 61, "d3": 61}      # the bubble team, by rating
SLOPE = {"d1": 1.6, "d2": 1.0, "d3": 1.35}        # how sharply the committee follows WAB (logistic)
CONF_TEAMS = {"d1": 16, "d2": 10, "d3": 8}        # most teams in a conference tournament
UNTIL = {"d1": "03-01", "d2": "02-22", "d3": "02-12"}
REGULAR_SEASON_BID = {"uaa"}                      # no conference tournament
PTS = 0.7                                         # rating margin (per 100) to points per game
GAME_SD = 11.0
LABELS = (("lock", 0.99), ("near", 0.90), ("solid", 0.70), ("bubble", 0.30), ("outside", 0.10),
          ("mustwin", 0.0))

# Not eligible for the NCAA tournament while changing divisions or joining. Source: NCAA
# 2026-27 membership report, September 14, 2026. Update every season.
INELIGIBLE = {2027: {"mercyhurst", "west-ga", "new-haven", "west-florida",                # to D1
                     "ferrum", "middle-georgia-st", "shawnee-state",                      # to D2
                     "st-francis-pa", "azusa-pacific", "carlow", "penn-st-brandywine",    # to D3
                     "regent", "johnson-wales-charlotte"}}

_x = np.linspace(-5, 5, 2001)
_y = np.array([NormalDist().cdf(v) for v in _x])


def cdf(v):
    return np.interp(v, _x, _y)


def label(p: float) -> str:
    return next(k for k, lo in LABELS if p >= lo)


def bracket(n: int) -> list[int]:
    """Seeds (from 0) in bracket order for a power of two."""
    o = [0]
    while len(o) < n:
        m = 2 * len(o)
        o = [x for s in o for x in (s, m - 1 - s)]
    return o


class Bids:
    """Collects one division's simulated results. Teams are rows, runs are columns; strengths
    and margins are in points."""

    def __init__(self, conn, sid: int, div: str, teams: dict, conf: dict, fit: dict,
                 offset: np.ndarray, regions: dict):
        self.div, self.teams, self.conf, self.regions = div, teams, conf, regions
        n, self.sims = offset.shape
        em = np.full(n, np.nan)
        for t, i in teams.items():
            r = fit["teams"].get(t)
            if r:
                em[i] = r["adj_o"] - r["adj_d"]
        self.rated = ~np.isnan(em)
        ranked = np.sort(em[self.rated])[::-1]
        self.bubble = PTS * float(ranked[min(BUBBLE_RANK[div], len(ranked)) - 1])
        em[~self.rated] = ranked[-1]
        self.strength = (PTS * em[:, None] + offset).astype(np.float32)
        self.edge = 2 * fit["h"] * fit["mu_t"] / 100
        self.wab = np.zeros((n, self.sims), np.float32)
        self.played = np.zeros(n, int)
        slug = {r["team_id"]: r["slug"] for r in conn.execute("SELECT team_id, slug FROM teams")}
        out = INELIGIBLE.get(sid, set())
        self.eligible = np.zeros(n, bool)
        for t, i in teams.items():
            self.eligible[i] = slug.get(t) not in out
        self.field = (FIELD if sid >= 2027 else FIELD_BEFORE_2027)[div]

    def game(self, h: int, a: int, home_won, neutral: bool) -> None:
        """A game inside the division, played or simulated."""
        e = 0.0 if neutral else self.edge
        self.wab[h] += home_won - cdf((self.bubble - self.strength[a] + e) / GAME_SD)
        self.wab[a] += ~home_won - cdf((self.bubble - self.strength[h] - e) / GAME_SD)
        self.played[h] += 1
        self.played[a] += 1

    def _tournament(self, seeds: np.ndarray, noise: float, rng) -> np.ndarray:
        """The champion in every run. seeds: team by (seed, run)."""
        rows = np.arange(self.sims)
        q = min(len(seeds), CONF_TEAMS[self.div])
        none = np.full(self.sims, -1)
        cur = [(seeds[s] if s < q else none, np.full(self.sims, s))
               for s in bracket(2 ** math.ceil(math.log2(max(q, 2))))]
        while len(cur) > 1:
            nxt = []
            for (x, sx), (y, sy) in zip(cur[::2], cur[1::2]):
                bx, by = y < 0, x < 0
                rx, ry = self.strength[x, rows], self.strength[y, rows]
                # D2 and D3 mostly play at the better seed, D1 mostly at neutral sites
                e = 0.0 if self.div == "d1" else np.where(sx < sy, 0.6, -0.6) * self.edge
                xw = ((rx - ry + e + rng.normal(0, noise, self.sims) > 0) | bx) & ~by
                real = ~(bx | by)
                for z, opp, won in ((x, ry, xw), (y, rx, ~xw)):
                    self.wab[z[real], rows[real]] += (won - cdf((self.bubble - opp) / GAME_SD))[real]
                nxt.append((np.where(xw, x, y), np.where(xw, sx, sy)))
            cur = nxt
        return cur[0][0]

    def result(self, pct: np.ndarray, noise: float, rng) -> dict[int, dict]:
        """{team_id: {"in", "auto", "al", "label"}}. pct: conference winning percentage."""
        n, rows = len(self.teams), np.arange(self.sims)
        ok = self.eligible & self.rated & (self.played >= 5)
        auto = np.zeros((n, self.sims), bool)
        groups = collections.defaultdict(list)
        for t, c in self.conf.items():
            if ok[self.teams[t]]:
                groups[c].append(self.teams[t])
        groups = {c: np.array(m) for c, m in groups.items() if len(m) >= 4}
        for c, m in groups.items():
            seeds = m[np.argsort(-(pct[m] + rng.random((len(m), self.sims)) * 1e-4), axis=0)]
            champ = seeds[0] if c in REGULAR_SEASON_BID else self._tournament(seeds, noise, rng)
            auto[champ, rows] = True
        score = self.wab + rng.logistic(0, 1 / SLOPE[self.div], (n, self.sims)).astype(np.float32)
        score[~ok] = -np.inf
        if self.div == "d2":
            of = np.array([""] * n, dtype=object)
            for t, i in self.teams.items():
                of[i] = self.regions.get(self.conf.get(t)) or ""
            pools = [(np.where(of == r)[0], self.field // 8) for r in sorted(set(of) - {""})]
        else:
            pools = [(np.arange(n), self.field)]
        good = np.zeros((n, self.sims), bool)          # results worth an at-large bid
        for ix, size in pools:
            left = np.sort(np.where(auto[ix], -np.inf, score[ix]), axis=0)[::-1]
            k = size - auto[ix].sum(axis=0)
            line = left[np.clip(k, 1, len(ix)) - 1, rows]
            good[ix] = (score[ix] >= line) & (k > 0) & np.isfinite(score[ix])
        inn, au = (auto | good).mean(axis=1), auto.mean(axis=1)
        lost = (~auto).sum(axis=1)                     # at-large chance: the runs it didn't win
        al = np.where(lost >= 50, (good & ~auto).sum(axis=1) / np.maximum(lost, 1), good.mean(axis=1))
        return {t: {"in": round(float(inn[i]), 4), "auto": round(float(au[i]), 4),
                    "al": round(float(al[i]), 4), "label": label(float(al[i]))} if ok[i]
                else {"label": "ineligible"} if not self.eligible[i] else None
                for t, i in self.teams.items()}


def open_for(div: str, today: str) -> bool:
    """Whether the odds are published: from the season's start until conference tournaments."""
    return today[5:] >= "10-15" or today[5:] < UNTIL[div]
