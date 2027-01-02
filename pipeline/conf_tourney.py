"""Conference tournaments: real formats, and playing them out in the season simulation.

Formats are in data/reference/conference-tournaments-<season>-<div>.csv, one row per conference:
teams in the field, the first day (`start`: any conference game from then on is a tournament
game), where each round is played and whether the bracket reseeds. Sites:

    high         each game at the better seed
    top          every game at the best seed among the semifinalists
    host:<slug>  every game at that team's court
    neutral      nobody's court

`first` covers every round before the semifinals; when they differ it lists them ("high/neutral").
`entry` is for byes of different lengths: how many teams enter in each round ("6/3/1/2": seeds
7-12 start in round one, 4-6 in round two, 3 in round three, and 1-2 in the semifinals). An
odd bracket can be written out instead, as nested pairs of seeds: [1,[8,9]] is the 1 seed
against the winner of 8 v 9.

ncaa.com lists these games as ordinary conference games, so tag() marks them, by date or (D1) by
the seeds ncaa.com gives only to tournament games; standings,
regular-season title odds and Stakes leave the marked games out.
"""
from __future__ import annotations

import collections
import csv
import json
import math
from pathlib import Path

import numpy as np

REFERENCE = Path(__file__).resolve().parent.parent / "data" / "reference"
TAG = "conf_tourney"


def load(sid: int, div: str, folder: Path = REFERENCE) -> dict[str, dict]:
    """{conf_id: format}; empty when the season's formats haven't been collected."""
    path = folder / f"conference-tournaments-{sid}-{div}.csv"
    if not path.exists():
        return {}
    with open(path, newline="") as fh:
        return {r["conf_id"]: {**r, "teams": int(r["teams"]), "reseed": r["reseed"] == "yes",
                               "start": f"{sid}-{r['start']}" if r["start"] else None}
                for r in csv.DictReader(fh)}


def describe(f: dict, host: str | None = None) -> str:
    """One line for the conference page: field, byes, sites, final date, and how sure we are."""
    if not f["teams"]:
        return "No conference tournament: the regular-season champion gets the automatic bid."
    o = slots(f["teams"], f.get("entry"))
    waits = collections.Counter()                   # {rounds sat out: teams}
    for i, s in enumerate(o):
        if s >= 0:
            k = 0
            while i % 2 ** (k + 1) == 0 and max(o[i + 1:i + 2 ** (k + 1)], default=0) < 0:
                k += 1
            waits[k] += 1
    sat = max(waits)
    left = len(o) >> sat                            # places in the round the top seeds enter
    byes = (f", top {waits[sat]} go straight to the {'semifinals' if left == 4 else 'quarterfinals'}" if sat > 1 and left in (4, 8)
            else f", top {f['teams'] - waits[0]} get byes" if sat else "")
    where = {"high": "at the higher seed", "top": "at the top seed" + (" left" if f["teams"] > 4 else ""), "neutral": "at a neutral site"}
    # rounds that share a site are described together
    first = f["first"].split("/")
    early = (["early rounds" if f["teams"] > 8 else "first round"] if len(first) == 1 else
             ["first round", "second round", "third round"][:len(first) - 1] + ["quarterfinals"])
    names = (early if f["teams"] > 4 else []) + ["semifinals", "final"]
    sites = (first if f["teams"] > 4 else []) + [f["semis"], f["final_site"]]
    groups = []
    for n, s in zip(names, sites):
        if groups and groups[-1][1] == s:
            groups[-1][0].append(n)
        else:
            groups.append([[n], s])
    at = [("every game" if len(groups) == 1 else ", ".join(n[:-1]) + " and " * (len(n) > 1) + n[-1]) + " "
          + (f"at {host or 'one school'}" if s.startswith("host:") else where[s]) for n, s in groups]
    out = f"Conference tournament: {f['teams']} teams{byes}; " + ", ".join(at)
    if f.get("final"):
        m, d = f["final"].split("-")
        out += f"; final {['January', 'February', 'March'][int(m) - 1]} {int(d)}"
    if f.get("status") == "2026":
        out += ". Based on last season's format"
    elif f.get("status") == "open":
        out += ". Format not confirmed yet"
    return out + "."


def tag(conn, sid: int) -> int:
    """Marks the season's conference tournament games. Run after is_conference is set. None come after
    selection day: conference rivals can meet again in the NIT and the like."""
    from .bids import SELECTION                     # bids imports this module
    n = 0
    for div in ("d1", "d2", "d3"):
        for c, f in load(sid, div).items():
            if f["teams"] and f["start"]:
                n += conn.execute(
                    """UPDATE games SET game_type=? WHERE season_id=? AND is_conference=1 AND date BETWEEN ? AND ?
                       AND game_type='regular' AND home_id IN (SELECT team_id FROM team_seasons
                         WHERE season_id=? AND division=? AND conf_id=?)""",
                    (TAG, sid, f["start"], f"{sid}-{SELECTION[div]}", sid, div, c)).rowcount
        end = f"{sid}-{SELECTION[div] if load(sid, div) else '12-31'}"
        n += conn.execute("""UPDATE games SET game_type=? WHERE season_id=? AND is_conference=1 AND game_type='regular'
                             AND home_seed IS NOT NULL AND away_seed IS NOT NULL AND date<=? AND home_id IN
                             (SELECT team_id FROM team_seasons WHERE season_id=? AND division=?)""",
                          (TAG, sid, end, sid, div)).rowcount
    return n


def settle(games: list[tuple]) -> list[tuple]:
    """(home, away, home won or None) from (date, home, away, home won or None). ncaa.com has a
    final score wrong or missing now and then; the team that plays on is the one that won."""
    games = sorted(games, key=lambda g: g[0])
    out = []
    for d, h, a, w in games:
        later = {t for g in games if g[0] > d for t in g[1:3]}
        if (h in later) != (a in later):
            w = h in later
        out.append((h, a, w))
    return out


def bracket(n: int) -> list[int]:
    """Seeds (from 0) in bracket order for a power of two."""
    o = [0]
    while len(o) < n:
        m = 2 * len(o)
        o = [x for s in o for x in (s, m - 1 - s)]
    return o


def _depth(t) -> int:
    return 0 if isinstance(t, int) else 1 + max(map(_depth, t))


def _flat(t, depth: int) -> list[int]:
    if isinstance(t, int):
        return [t - 1] + [-1] * (2 ** depth - 1)
    return _flat(t[0], depth - 1) + _flat(t[1], depth - 1)


def slots(teams: int, entry: str | None = "") -> list[int]:
    """The bracket's first-round slots: seeds (from 0), or -1 where there is a bye."""
    if (entry or "").startswith("["):
        tree = json.loads(entry)
        if len(leaves := _flat(tree, _depth(tree))) and max(leaves) == teams - 1:
            return leaves
        entry = ""
    e = [int(x) for x in (entry or "").split("/") if x]
    if sum(e) != teams:                             # the usual bracket: byes to the top seeds
        return [s if s < teams else -1 for s in bracket(2 ** math.ceil(math.log2(max(teams, 2))))]
    rounds, alive = [], teams                       # (teams alive, teams still waiting) by round
    for r in range(len(e) - 1):
        wait = sum(e[r + 1:])
        rounds.append((alive, wait))
        alive = wait + (alive - wait) // 2
    o = slots(alive)                                # reseeding fills in from here if it isn't 4 or 8
    for alive, wait in reversed(rounds):            # best against worst; the winner takes the better spot
        o = [x for s in o for x in ((s, -1) if s < wait else (s, alive - 1 - (s - wait)))]
    return o


def seed(pct: np.ndarray, m: np.ndarray, teams: int, real: list, rng, entry: str | None = "") -> np.ndarray:
    """Teams by (seed, run) from conference winning percentage, ties at random. `real` holds the
    tournament's (home, away, home won or None) so far: once it has started, runs whose random
    tiebreakers disagree with the actual first round are replaced by ones that agree, and every
    team that has appeared is in the field."""
    sims = pct.shape[1]
    key = pct[m] + rng.random((len(m), sims)) * 1e-4
    if real:
        first, seen = [], set()
        for h, a, _ in real:
            if h not in seen and a not in seen:
                first.append((h, a))
            seen |= {h, a}
        o = slots(teams, entry)
        foe = np.full(len(m) + 1, -9)               # each seed's first-round opponent
        for x, y in zip(o[::2], o[1::2]):
            foe[x], foe[y] = y, x
        foe[-1] = -9
        rest = np.flatnonzero(~np.isin(m, list(seen)))      # teams that haven't appeared share
        order = np.argsort(-key[rest], axis=0)              # the spots that are left
        np.put_along_axis(key, rest[order[max(teams - len(seen), 0):]],
                          np.take_along_axis(key, rest[order[max(teams - len(seen), 0):]], 0) - 10, 0)
        seeds = m[np.argsort(-key, axis=0)]
        slot = np.full((seeds.max() + 1, sims), -1)
        np.put_along_axis(slot, seeds, np.arange(len(m))[:, None], axis=0)
        fit = sum((foe[slot[h]] == slot[a]).astype(int) * 2 + (slot[h] < slot[a])
                  for h, a in first)
        good = np.flatnonzero(fit == fit.max())
        return seeds[:, rng.choice(good, sims)]
    return m[np.argsort(-key, axis=0)]


def play(fmt: dict, seeds: np.ndarray, strength: np.ndarray, edge: float, noise: float, rng,
         real: list = (), on_game=None) -> tuple[np.ndarray, np.ndarray]:
    """(champion, runner-up) in every run. strength: points, by (team, run). `fmt["host"]` is the
    team index behind a host: site. on_game(x, y, x_won, live) is called once per pairing; live
    marks the runs where it is a simulated game (not a bye, not already played)."""
    n, sims = strength.shape
    rows = np.arange(sims)
    out = np.zeros(n + 1, bool)                     # lost a real tournament game (last: nobody)
    won = np.full((n + 1, n + 1), -1, np.int64)     # real results: the winner of each pairing
    for h, a, w in real:
        if w is not None:
            won[h, a] = won[a, h] = h if w else a
            out[a if w else h] = True
    seen = [t for h, a, _ in real for t in (h, a)]
    over = [t for h, a, w in real if w is not None for t in (h, a)]
    e = fmt.get("entry") or "6/2"                   # the round the last teams enter
    last = _depth(json.loads(e)) - 2 if e[0] == "[" else len(e.split("/"))
    if over and max(map(over.count, set(over))) >= last:    # it has been played: no more byes
        out[:n] |= ~np.isin(np.arange(n), seen)
    q = min(len(seeds), fmt["teams"])
    order = slots(q, fmt.get("entry"))
    size = len(order)
    T = np.stack([seeds[s] if s >= 0 else np.full(sims, -1) for s in order])
    R = np.repeat(np.array([s if s >= 0 else 99 for s in order])[:, None], sims, axis=1)
    early = fmt["first"].split("/")
    host = None
    while True:
        k = len(T)
        site = fmt["final_site"] if k == 2 else fmt["semis"] if k == 4 else early[min(int(math.log2(size // k)), len(early) - 1)]
        if fmt["reseed"] and k < size and k <= 8:              # best seed left against the worst left
            o = np.argsort(R, axis=0)
            pair = np.array([i for j in range(k // 2) for i in (j, k - 1 - j)])
            T, R = np.take_along_axis(T, o, 0)[pair], np.take_along_axis(R, o, 0)[pair]
        if site == "top" and (host is None or k > 4):
            host = T[R.argmin(axis=0), rows]
        x, y, sx, sy = T[::2], T[1::2], R[::2], R[1::2]
        if site == "high":
            e = np.where(sx < sy, edge, -edge)
        elif site == "neutral":
            e = 0.0
        else:
            at = host if site == "top" else fmt.get("host", -2)
            e = edge * ((x == at).astype(float) - (y == at))
        xw = strength[x, rows] - strength[y, rows] + e + rng.normal(0, noise, x.shape) > 0
        xw = np.where(out[x] & ~out[y], False, np.where(out[y] & ~out[x], True, xw))
        known = won[x, y]
        xw = np.where(known >= 0, known == x, xw)
        xw = np.where(y < 0, True, np.where(x < 0, False, xw))
        if on_game:
            for i in range(k // 2):
                on_game(x[i], y[i], xw[i], (x[i] >= 0) & (y[i] >= 0) & (known[i] < 0))
        T, R, lose = np.where(xw, x, y), np.where(xw, sx, sy), np.where(xw, y, x)
        if k == 2:
            return T[0], lose[0]
