"""Conference tournaments: real formats, and playing them out in the season simulation.

Formats are in data/reference/conference-tournaments-<season>-<div>.csv, one row per conference:
teams in the field, the first day (`start`: any conference game from then on is a tournament
game), where each round is played and whether the bracket reseeds. Sites:

    high         each game at the better seed
    top          every game at the best seed among the semifinalists
    host:<slug>  every game at that team's court
    neutral      nobody's court

ncaa.com lists these games as ordinary conference games, so tag() marks them; standings,
regular-season title odds and Stakes leave the marked games out.
"""
from __future__ import annotations

import csv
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
    byes = 2 ** math.ceil(math.log2(f["teams"])) - f["teams"]
    where = {"high": "at the higher seed", "top": "at the top seed" + (" left" if f["teams"] > 4 else ""), "neutral": "at a neutral site"}
    # rounds that share a site are described together
    names = (["early rounds" if f["teams"] > 8 else "first round"] if f["teams"] > 4 else []) + ["semifinals", "final"]
    sites = ([f["first"]] if f["teams"] > 4 else []) + [f["semis"], f["final_site"]]
    groups = []
    for n, s in zip(names, sites):
        if groups and groups[-1][1] == s:
            groups[-1][0].append(n)
        else:
            groups.append([[n], s])
    at = [("every game" if len(groups) == 1 else " and ".join(n)) + " "
          + (f"at {host or 'one school'}" if s.startswith("host:") else where[s]) for n, s in groups]
    out = f"Conference tournament: {f['teams']} teams" + (f", top {byes} get byes" if byes else "") + "; " + ", ".join(at)
    if f.get("final"):
        m, d = f["final"].split("-")
        out += f"; final {['January', 'February', 'March'][int(m) - 1]} {int(d)}"
    if f.get("status") == "2026":
        out += ". Based on last season's format"
    elif f.get("status") == "open":
        out += ". Format not confirmed yet"
    return out + "."


def tag(conn, sid: int) -> int:
    """Marks the season's conference tournament games. Run after is_conference is set."""
    n = 0
    for div in ("d1", "d2", "d3"):
        for c, f in load(sid, div).items():
            if f["teams"] and f["start"]:
                n += conn.execute(
                    """UPDATE games SET game_type=? WHERE season_id=? AND is_conference=1 AND date>=?
                       AND game_type='regular' AND home_id IN (SELECT team_id FROM team_seasons
                         WHERE season_id=? AND division=? AND conf_id=?)""",
                    (TAG, sid, f["start"], sid, div, c)).rowcount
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


def seed(pct: np.ndarray, m: np.ndarray, teams: int, real: list, rng) -> np.ndarray:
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
        size = 2 ** math.ceil(math.log2(max(teams, 2)))
        rest = np.flatnonzero(~np.isin(m, list(seen)))      # teams that haven't appeared share
        order = np.argsort(-key[rest], axis=0)              # the spots that are left
        np.put_along_axis(key, rest[order[max(teams - len(seen), 0):]],
                          np.take_along_axis(key, rest[order[max(teams - len(seen), 0):]], 0) - 10, 0)
        seeds = m[np.argsort(-key, axis=0)]
        slot = np.full((seeds.max() + 1, sims), -1)
        np.put_along_axis(slot, seeds, np.arange(len(m))[:, None], axis=0)
        fit = sum((slot[h] + slot[a] == size - 1).astype(int) * 2 + (slot[h] < slot[a])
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
    if len(over) > len(set(over)):                  # round two has been played: no more byes
        out[:n] |= ~np.isin(np.arange(n), seen)
    q = min(len(seeds), fmt["teams"])
    size = 2 ** math.ceil(math.log2(max(q, 2)))
    slots = bracket(size)
    T = np.stack([seeds[s] if s < q else np.full(sims, -1) for s in slots])
    R = np.repeat(np.array(slots)[:, None], sims, axis=1)
    host = None
    while True:
        k = len(T)
        site = fmt["final_site"] if k == 2 else fmt["semis"] if k == 4 else fmt["first"]
        if fmt["reseed"] and k < size:              # best seed left against the worst left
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
