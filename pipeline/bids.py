"""NCAA tournament odds from the season simulation (DESIGN.md, "Tournament odds").

Every simulated season (season_sim.py) is carried through to a field: each conference plays a
tournament, its champion takes the automatic bid, and the rest go to the best results. The
committee's side is one number, wins above bubble (WAB): a team's wins minus what a bubble team
would have won against the same schedule. It called 103-105 of 110 D1 at-large bids in 2024-26
and beat rating margin in all three divisions. D2 bids are filled region by region.

The label comes from `al`, the chance of getting in when the team doesn't win its conference
tournament; `in` is the overall chance, with the automatic bid.

Conference tournaments use the real formats where they have been collected (conf_tourney.py), and
real results once they start; those odds run until selection day. The other divisions use a
generic bracket and stop the day before the first real tournaments start (UNTIL).
"""
from __future__ import annotations

import collections
from statistics import NormalDist

import numpy as np

from . import conf_tourney

# The 2027 D1 field is 76: 32 automatic bids and 44 at-large (68 teams before that).
FIELD = {"d1": 76, "d2": 64, "d3": 64}
FIELD_BEFORE_2027 = {"d1": 68, "d2": 64, "d3": 64}
BUBBLE_RANK = {"d1": 46, "d2": 61, "d3": 61}      # the bubble team, by rating
SLOPE = {"d1": 1.6, "d2": 1.0, "d3": 1.35}        # how sharply the committee follows WAB (logistic)
# Stand-in tournaments: D2 and D3 mostly play at the better seed, D1 mostly at neutral sites.
GENERIC = {d: {"teams": n, "first": s, "semis": s, "final_site": s, "reseed": False, "edge": 0.6}
           for d, n, s in (("d1", 16, "neutral"), ("d2", 10, "high"), ("d3", 8, "high"))}
UNTIL = {"d1": "03-01", "d2": "02-22", "d3": "02-12"}       # with generic tournaments
SELECTION = {"d1": "03-14", "d2": "03-07", "d3": "03-01"}   # with real ones: selection day, 2027
REGULAR_SEASON_BID = {"uaa"}                      # no conference tournament
PTS = 0.7                                         # rating margin (per 100) to points per game
GAME_SD = 11.0
TOP = {"d1": 16, "d2": 1, "d3": 16}               # a top seed: No. 4 or better in D1 (stays closest to home),
                                                  # No. 1 in the region in D2 and the top 16 in D3 (both host)
LABELS = (("lock", 0.99), ("near", 0.90), ("solid", 0.70), ("bubble", 0.30), ("outside", 0.10),
          ("mustwin", 0.0))

# Not eligible for the NCAA tournament while changing divisions or joining. Source: NCAA
# 2026-27 membership report, September 14, 2026. Update every season.
INELIGIBLE = {2027: {"mercyhurst", "west-ga", "new-haven", "west-florida",                # to D1
                     "ferrum", "middle-georgia-st", "shawnee-state",                      # to D2
                     "st-francis-pa", "azusa-pacific", "carlow", "penn-st-brandywine",    # to D3
                     "regent", "johnson-wales-charlotte"}}

# Conferences without an automatic bid. C2C: five active members, one short, and the NCAA's D3
# championships committee did not support a waiver (March 2026 report). Check the official list.
NO_AUTO = {2027: {"c2c"}}

_x = np.linspace(-5, 5, 2001)
_y = np.array([NormalDist().cdf(v) for v in _x])


def cdf(v):
    return np.interp(v, _x, _y)


def swing(good: np.ndarray, won: np.ndarray, chance: np.ndarray | None = None,
          met: np.ndarray | None = None) -> tuple[float, float, float]:
    """(how far a game moves the chance of `good`, the chance with a win, with a loss), over the runs
    where the team won and lost. `chance` is its chance of winning in each run, given how good it and
    its opponent are in that run: weighting by it leaves only what the result does. Without it, a win
    also picks out the runs where the team is better than we think, which doubled the swings
    (reports/phase5/stakes.md). Moves no bigger than the simulation's own noise shrink to 0."""
    out, var = [], 0.0
    for side, p in ((won, chance), (~won, None if chance is None else 1 - chance)):
        w = side.astype(float) if p is None else side / np.clip(p, 0.02, 1)
        if met is not None:
            w = w * met
        total = w.sum()
        if not total or total ** 2 / (w ** 2).sum() < 50:            # too few runs to say
            return 0.0, 0.0, 0.0
        x = float((w * good).sum() / total)
        out.append(x)
        var += float((w ** 2 * (good - x) ** 2).sum()) / total ** 2
    d = out[0] - out[1]
    return (d * max(0.0, 1 - 2 * var / d ** 2) if d > 0 else 0.0), *out


def label(p: float) -> str:
    return next(k for k, lo in LABELS if p >= lo)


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
        ids = {v: k for k, v in slug.items()}
        self.formats = conf_tourney.load(sid, div)
        for f in self.formats.values():
            site = next((s for s in (*f["first"].split("/"), f["semis"], f["final_site"]) if s.startswith("host:")), "")
            f["host"] = teams.get(ids.get(site[5:]), -2)
        self.no_auto = NO_AUTO.get(sid, set())
        self.watch: dict = {}                           # conference tournament games: {game_id: (home, away, home won, runs where it happens)}
        self.coming: dict[tuple, int] = {}              # conference tournament games to come: {(home, away): game_id}
        self.ct = np.zeros((n, self.sims), bool)        # won its conference tournament
        self.real = []                                  # conference tournament games: (home, away, home won)
        self.field = (FIELD if sid >= 2027 else FIELD_BEFORE_2027)[div]

    def game(self, h: int, a: int, home_won, neutral: bool) -> None:
        """A game inside the division, played or simulated."""
        e = 0.0 if neutral else self.edge
        self.wab[h] += home_won - cdf((self.bubble - self.strength[a] + e) / GAME_SD)
        self.wab[a] += ~home_won - cdf((self.bubble - self.strength[h] - e) / GAME_SD)
        self.played[h] += 1
        self.played[a] += 1

    def _tournament(self, c: str, m: np.ndarray, pct: np.ndarray, noise: float, rng):
        """Seeds one conference's field and plays it; returns (seeds, champion, runner-up)."""
        rows = np.arange(self.sims)
        fmt = self.formats.get(c) or GENERIC[self.div]
        real = [g for g in self.real if g[0] in set(m) and g[1] in set(m)]
        # The real field wins over the file if it turns out bigger
        fmt = {**fmt, "teams": max(fmt["teams"], len({t for h, a, _ in real for t in (h, a)}))}
        seeds = conf_tourney.seed(pct, m, min(fmt["teams"], len(m)), real, rng, fmt.get("entry"))

        def on_game(x, y, xw, live):
            for (h, a), gid in self.coming.items():
                hx, ax = (x == h) & (y == a), (x == a) & (y == h)
                met = (hx | ax) & live
                if met.any():
                    self.watch[gid] = (h, a, np.where(hx, xw, ~xw), met)
            for z, opp, won in ((x, y, xw), (y, x, ~xw)):
                self.wab[z[live], rows[live]] += (
                    won - cdf((self.bubble - self.strength[opp, rows]) / GAME_SD))[live]
        return seeds[:fmt["teams"]], *conf_tourney.play(fmt, seeds, self.strength, self.edge * fmt.get("edge", 1),
                                         noise, rng, real, on_game)

    def result(self, pct: np.ndarray, noise: float, rng) -> dict[int, dict]:
        """{team_id: {"in", "auto", "al", "label"}}. pct: conference winning percentage. With real
        formats, ct: {"in": chance of making the conference tournament, "win": of winning it}."""
        n, rows = len(self.teams), np.arange(self.sims)
        ok = self.eligible & self.rated & (self.played >= 5)
        auto = np.zeros((n, self.sims), bool)
        groups = collections.defaultdict(list)
        for t, c in self.conf.items():
            i = self.teams[t]
            # Teams still joining D3 play in their conference tournaments but can't take the bid.
            if ok[i] or (c in self.formats and self.rated[i] and self.played[i] >= 5):
                groups[c].append(i)
        ct = {}
        for c, m in groups.items():
            m = np.array(m)
            if ok[m].sum() < 4:
                continue
            if c in REGULAR_SEASON_BID:
                auto[m[np.argmax(pct[m] + rng.random((len(m), self.sims)) * 1e-4, axis=0)], rows] = True
                continue
            seeds, champ, second = self._tournament(c, m, pct, noise, rng)
            self.ct[champ, rows] = True
            if c in self.formats:
                ct.update({i: {"in": round(float((seeds == i).any(axis=0).mean()), 4),
                               "win": round(float((champ == i).mean()), 4)} for i in m})
            if c not in self.no_auto:       # an ineligible champion's bid: the runner-up, then the top seed
                top = seeds[np.argmax(ok[seeds], axis=0), rows]
                auto[np.where(ok[champ], champ, np.where(ok[second], second, top)), rows] = True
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
        inside = auto | good
        self.top = np.zeros((n, self.sims), bool)
        for ix, _ in pools:
            x = np.where(inside[ix], score[ix], -np.inf)
            self.top[ix] = np.isfinite(x) & (x >= np.sort(x, axis=0)[::-1][min(TOP[self.div], len(ix)) - 1])
        self.inside = inside
        inn, au = inside.mean(axis=1), auto.mean(axis=1)
        lost = (~auto).sum(axis=1)                     # at-large chance: the runs it didn't win
        al = np.where(lost >= 50, (good & ~auto).sum(axis=1) / np.maximum(lost, 1), good.mean(axis=1))
        out = {}
        for t, i in self.teams.items():
            if not self.eligible[i]:
                b = {"label": "ineligible"}
            elif not ok[i]:
                b = None
            else:
                b = {"in": round(float(inn[i]), 4), "auto": round(float(au[i]), 4),
                     "al": round(float(al[i]), 4), "label": label(float(al[i])),
                     "wab": round(float(self.wab[i].mean()), 2)}
                if self.conf.get(t) in self.no_auto:    # winning the tournament wouldn't get it in
                    b.update(auto=None, label="longshot" if b["label"] == "mustwin" else b["label"])
            out[t] = {**(b or {}), **({"ct": ct[i]} if i in ct else {})} or None
        return out


def open_for(div: str, today: str, last_day: bool = False) -> bool:
    """Whether the odds are published: from the season's start until selection day, or until
    conference tournaments start when the season's real formats haven't been collected. last_day:
    through selection day itself, whose finals still decide bids and seeds (Stakes)."""
    if today[5:] >= "10-15":
        return True
    real = bool(conf_tourney.load(int(today[:4]), div))
    until = (SELECTION if real else UNTIL)[div]
    return today[5:] < until or (last_day and real and today[5:] == until)
