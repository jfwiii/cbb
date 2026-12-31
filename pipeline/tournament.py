"""NCAA tournament pages: the bracket, its simulation, and every team's odds and path.

The bracket is ncaa.com's once the field is set. Before that it is a projection: the most likely
automatic qualifiers, the best at-large candidates, and seeds from projected wins above bubble.

One simulation serves both divisions and any bracket shape: games in round order, each slot a
team, the winner of an earlier game, or (D2's quarterfinals) a place in the reseeded last eight.
Ratings are the composite from Selection Sunday (pipeline/composite.py) moved by however much
the site's own rating has changed since; without a composite they are the site's.

Every completed round keeps its own stage: the odds as they stood before the next round.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import itertools
import json
import math
import sqlite3
import statistics
import sys
from pathlib import Path

import numpy as np

from . import availability, profiles
from .names import conf_region, conf_short
from .ratings import load_fit, phi
from .season_sim import TAU

SIMS = 50_000
ROOT = Path(__file__).resolve().parent.parent / "data"
DRIFT = 0.03            # points a day that ratings wander before the field is set: 2.5 from Christmas
                        # to Selection Sunday, 1.7 from Jan 20, 0.8 from Feb 25 (2024-2026, D1 and D2)
ORDER = (1, 8, 5, 4, 6, 3, 7, 2)                    # top seeds of a region's first-round games, in order
SEED_WEIGHT = {"d1": 0.25 * 0.7, "d2": 0.0}         # rating's part of the seeding score, next to WAB
ROUNDS = {"d1": [("open", "Opening Round", ""), ("r64", "Round of 64", "R64"), ("r32", "Round of 32", "R32"),
                 ("s16", "Sweet 16", "S16"), ("e8", "Elite Eight", "E8"), ("f4", "Final Four", "FF"),
                 ("final", "Championship", "Final")],
          "d2": [("r64", "First Round", "R64"), ("r32", "Second Round", "R32"), ("s16", "Regional Final", "S16"),
                 ("e8", "Quarterfinals", "E8"), ("f4", "Semifinals", "F4"), ("final", "Championship", "Final")]}


# --------------------------------------------------------------------------- #
# ncaa.com's bracket
# --------------------------------------------------------------------------- #
def _title(s: str) -> str:
    return html.unescape(s or "").replace("®", "").replace("™", "").strip().title()


def parse_feed(body: dict | None, div: str) -> dict | None:
    """{"games": {pos: game}, "seeds": {slug: seed}} once the whole first round is known."""
    c = ((body or {}).get("championships") or [None])[0]
    if not c:
        return None
    raw = {g["bracketPositionId"]: g for g in c["games"]}
    names = {s["sectionId"]: _title(s["title"]) for s in c["regions"]}
    first = 2 if div == "d1" else 1                 # ncaa.com's number for the round of 64
    keys = [k for k, *_ in ROUNDS[div]]
    feeds = {}
    for p, g in raw.items():
        if g.get("victorBracketPositionId"):
            feeds[g["victorBracketPositionId"], 0 if g["victorGamePosition"] == "Top" else 1] = p
    games, seeds = {}, {}
    for p, g in sorted(raw.items()):
        teams = sorted(g["teams"], key=lambda t: not t["isTop"])
        r = keys.index("r64") + p // 100 - first
        if r < 0:
            continue
        for t in teams:
            if t.get("seoname") and t.get("seed") and p // 100 <= first:
                seeds.setdefault(t["seoname"], int(t["seed"]))
        slots = []
        for i in (0, 1):
            if (p, i) in feeds:
                slots.append(("w", feeds[p, i]))
            elif keys[r] == "e8" and div == "d2":
                slots.append(("r", (0, 7, 3, 4, 1, 6, 2, 5)[2 * (p % 100 - 1) + i]))
            elif i < len(teams) and teams[i].get("seoname"):
                slots.append(("t", teams[i]["seoname"]))
            else:
                return None                         # the field isn't set yet
        final = g.get("gameState") == "F" and len(teams) == 2
        try:
            day = dt.datetime.strptime(g.get("startDate") or "", "%m/%d/%Y").date().isoformat()
        except ValueError:
            day = None
        games[p] = {"pos": p, "round": r, "region": names.get(g["sectionId"]) or None, "slots": slots, "date": day,
                    "time": g.get("startTime") if g.get("hasStartTime") else None,
                    "tv": (g.get("broadcaster") or {}).get("name"), "nid": str(g.get("contestId") or ""),
                    "teams": [t["seoname"] for t in teams] if len(teams) == 2 and all(t.get("seoname") for t in teams) else None,
                    "score": [t.get("score") for t in teams] if final else None,
                    "won": next((t["seoname"] for t in teams if t.get("isWinner")), None) if final else None}
    return {"games": games, "seeds": seeds, "when": when(body, div)} if len(games) >= 63 else None


def when(body: dict | None, div: str) -> list[str]:
    """Each round's dates as ncaa.com lists them ("3/18-3/19"), known before the field is."""
    c = ((body or {}).get("championships") or [{}])[0]
    out = [_title(r.get("subtitle")) for r in c.get("rounds", [])]
    return out if len(out) == len(ROUNDS[div]) else []


def fetch(client, conn: sqlite3.Connection, sid: int, log=print) -> None:
    """Stores this season's brackets and marks their games as NCAA tournament games. ncaa.com's
    scoreboard stopped marking them in 2026, so without this they would count as regular ones."""
    conn.execute("CREATE TABLE IF NOT EXISTS brackets (season_id INTEGER, division TEXT, body TEXT, "
                 "PRIMARY KEY (season_id, division))")
    for div in ("d1", "d2", "d3"):
        status, body, _ = client._get(f"/brackets/basketball-men/{div}/{sid}")
        if status == 200 and body and body.get("championships"):
            conn.execute("INSERT OR REPLACE INTO brackets VALUES (?,?,?)", (sid, div, json.dumps(body)))
    n = tag(conn, sid)
    conn.commit()
    log(f"NCAA tournament games marked: {n}")


def stored(conn: sqlite3.Connection, sid: int, div: str) -> dict | None:
    try:
        r = conn.execute("SELECT body FROM brackets WHERE season_id=? AND division=?", (sid, div)).fetchone()
    except sqlite3.OperationalError:
        return None
    return json.loads(r[0]) if r else None


def tag(conn: sqlite3.Connection, sid: int) -> int:
    """NCAA tournament games: their own type, never conference games, and neutral except for a
    host. D2's regional host is taken to be the top seed (true of all eight in 2026)."""
    n = 0
    for div in ("d1", "d2", "d3"):
        body = stored(conn, sid, div)
        for g in ((body or {}).get("championships") or [{}])[0].get("games", []):
            if len(g["teams"]) < 2 or not g.get("contestId"):
                continue
            seeds = {t.get("seoname"): t.get("seed") for t in g["teams"]}
            host = None
            if div == "d2" and g["bracketPositionId"] < 400:
                host = next((s for s, v in seeds.items() if v == 1), None)
            for gid, h in conn.execute("""SELECT game_id, t.slug FROM games JOIN teams t ON t.team_id=home_id
                                          WHERE source='ncaa' AND source_game_id=?""", (str(g["contestId"]),)).fetchall():
                neutral = None if div == "d3" else 0 if host and h == host else 1
                n += conn.execute("""UPDATE games SET game_type='ncaa', is_conference=0,
                                     neutral=COALESCE(?, neutral) WHERE game_id=?""", (neutral, gid)).rowcount
    return n


# --------------------------------------------------------------------------- #
# A projected field
# --------------------------------------------------------------------------- #
def project(div: str, bids: dict[str, dict], conf: dict[str, str], em: dict[str, float],
            regions: dict[str, str], n_field: int) -> dict | None:
    """The bracket if the season went as projected. bids: {slug: {"auto", "al", "in", "wab"}}."""
    ok = {s: b for s, b in bids.items() if b and b.get("wab") is not None and s in em}
    score = {s: b["wab"] + SEED_WEIGHT[div] * em[s] for s, b in ok.items()}
    best = {}
    for s, b in ok.items():                         # the likeliest champion of each conference
        c = conf.get(s)
        if c and b.get("auto") and (c not in best or b["auto"] > ok[best[c]]["auto"]):
            best[c] = s
    autos = set(best.values())
    rest = sorted((s for s in ok if s not in autos), key=lambda s: (-ok[s]["al"], -score[s]))
    if div == "d2":
        return _project_d2(autos, rest, score, conf, regions, n_field)
    k = n_field - len(autos)
    if k < 0 or len(rest) < k:
        return None
    large = rest[:k]
    order = lambda x: sorted(x, key=lambda s: -score[s])
    n_open = n_field - 64                           # opening games: half for each kind of bid
    low_auto, low_large = order(autos)[len(autos) - n_open:], order(large)[len(large) - n_open:]
    direct = [x for x in autos | set(large) if x not in low_auto and x not in low_large]
    pair = lambda x: [tuple(x[i:i + 2]) for i in range(0, len(x), 2)]
    entries = sorted([(s,) for s in direct] + pair(low_large), key=lambda e: -score[e[0]]) + pair(low_auto)
    lines = [entries[i:i + 4] for i in range(0, 64, 4)]
    placed: list[dict[int, tuple]] = [{} for _ in range(4)]     # region: {seed: entry}
    # S-curve, moved within a seed line to keep conference rivals apart
    foes = {1: 1, 16: 1, 8: 1, 9: 1, 5: 2, 12: 2, 4: 2, 13: 2, 6: 3, 11: 3, 3: 3, 14: 3, 7: 4, 10: 4, 2: 4, 15: 4}
    for seed, line in enumerate(lines, 1):
        want = [0, 1, 2, 3] if seed % 2 else [3, 2, 1, 0]
        def cost(perm):
            c = 0.0
            for i, r in enumerate(perm):
                c += 0.5 * abs(want.index(r) - i)
                for s, other in placed[r].items():
                    if {conf.get(x) for x in line[i]} & {conf.get(x) for x in other}:
                        c += 100 if s + seed == 17 else 20 if foes[s] == foes[seed] else 8 if max(s, seed) <= 4 else 2
            return c
        perm = min(itertools.permutations(range(4)), key=cost)
        for i, r in enumerate(perm):
            placed[r][seed] = line[i]
    games, seeds = {}, {}
    n = 100
    for r, sect in enumerate((0, 2, 3, 1)):         # overall 1 and 4 meet in one semifinal, 2 and 3 in the other
        name = f"Region {r + 1}"
        for j, top in enumerate(ORDER):
            pos, slots = 201 + 8 * sect + j, []
            for s in (top, 17 - top):
                e = placed[r][s]
                seeds.update({x: s for x in e})
                if len(e) == 1:
                    slots.append(("t", e[0]))
                else:
                    n += 1
                    games[n] = _game(n, 0, name, [("t", e[0]), ("t", e[1])])
                    slots.append(("w", n))
            games[pos] = _game(pos, 1, name, slots)
        for a, b, start in ((300, 200, 4), (400, 300, 2), (500, 400, 1)):
            for j in range(start):
                p = a + 1 + start * sect + j
                q = b + 1 + 2 * (start * sect + j)
                games[p] = _game(p, a // 100 - 1, name, [("w", q), ("w", q + 1)])
    for p, a, b in ((601, 501, 502), (602, 503, 504), (701, 601, 602)):
        games[p] = _game(p, p // 100 - 1, None, [("w", a), ("w", b)])
    names = {f"Region {r + 1}": placed[r][1][0] for r in range(4)}
    return {"games": dict(sorted(games.items())), "seeds": seeds, "autos": autos, "top": names,
            "last_in": [s for s in order(large)[-8:]], "first_out": rest[k:k + 8]}


def _project_d2(autos, rest, score, conf, regions, n_field):
    names = sorted({regions[c] for c in conf.values() if regions.get(c)})
    size = n_field // max(len(names), 1)
    if len(names) != 8:
        return None
    games, seeds, out = {}, {}, []
    for r, name in enumerate(names):
        mine = lambda s: regions.get(conf.get(s)) == name
        field = [s for s in autos if mine(s)]
        others = [s for s in rest if mine(s)]
        field += others[:size - len(field)]
        out += others[size - len([s for s in autos if mine(s)]):][:2]
        field = sorted(field, key=lambda s: -score[s])
        if len(field) != size:
            return None
        seeds.update({s: i + 1 for i, s in enumerate(field)})
        for j, (a, b) in enumerate(((1, 8), (4, 5), (2, 7), (3, 6))):
            p = 101 + 4 * r + j
            games[p] = _game(p, 0, name, [("t", field[a - 1]), ("t", field[b - 1])])
        for j in (0, 1):
            p = 201 + 2 * r + j
            games[p] = _game(p, 1, name, [("w", 101 + 4 * r + 2 * j), ("w", 102 + 4 * r + 2 * j)])
        games[301 + r] = _game(301 + r, 2, name, [("w", 201 + 2 * r), ("w", 202 + 2 * r)])
    for j, (a, b) in enumerate(((0, 7), (3, 4), (1, 6), (2, 5))):
        games[401 + j] = _game(401 + j, 3, None, [("r", a), ("r", b)])
    for p, a, b in ((501, 401, 402), (502, 403, 404), (601, 501, 502)):
        games[p] = _game(p, p // 100 - 1, None, [("w", a), ("w", b)])
    return {"games": dict(sorted(games.items())), "seeds": seeds, "autos": autos, "top": {}, "last_in": [],
            "first_out": sorted(out, key=lambda s: -score[s])[:8]}


def _game(pos, rnd, region, slots):
    return {"pos": pos, "round": rnd, "region": region, "slots": slots, "date": None, "time": None, "tv": None,
            "nid": "", "teams": None, "score": None, "won": None}


# --------------------------------------------------------------------------- #
# Simulation
# --------------------------------------------------------------------------- #
def simulate(games: dict, idx: dict[str, int], strength: np.ndarray, sigma: float, before: int, rng,
             sims: int = SIMS, edge: float = 0.0, hosts: set | None = None, rank: np.ndarray | None = None,
             now: bool = False, tau: float = TAU, drift: float = 0.0) -> dict:
    """strength: points by team. Results of rounds before `before` count (`now`: every result so
    far). edge: a host's advantage, in games with a region. rank: order for reseeding the last
    eight. Returns {"reach": (team, round) chances of playing in that round, with the champion
    last, "meet": {pos: (team, team) counts}, "win": {pos: {slug: chance}}}."""
    n, rows = len(idx), np.arange(sims)
    R = max(g["round"] for g in games.values()) + 1
    S = strength[:, None] + rng.normal(0, math.hypot(tau, drift), (n, sims))
    noise = math.sqrt(max(sigma ** 2 - 2 * tau ** 2, 1.0))
    host = np.zeros(n)
    for h in hosts or ():
        host[idx[h]] = edge
    reach, meet, side = np.zeros((n, R + 1)), {}, {}
    won: dict[int, np.ndarray] = {}
    rank = strength if rank is None else rank
    eight = None
    for p, g in sorted(games.items(), key=lambda kv: (kv[1]["round"], kv[0])):
        known = g["won"] and (g["round"] < before or now)
        paired = g["teams"] and all(k != "w" or v in won and (won[v] == won[v][0]).all() for k, v in g["slots"]) \
            and (g["round"] <= before or now)
        xy = []
        for i, (kind, v) in enumerate(g["slots"]):
            if kind == "t":
                xy.append(np.full(sims, idx[v]))
            elif paired and kind == "r":            # the real quarterfinal, once the last eight are known
                xy.append(np.full(sims, idx[g["teams"][i]]))
            elif kind == "w":
                xy.append(won[v])
            else:
                if eight is None:
                    e = np.stack([won[q] for q, x in games.items() if x["round"] == g["round"] - 1])
                    eight = np.take_along_axis(e, np.argsort(-rank[e], axis=0), 0)
                xy.append(eight[v])
        x, y = xy
        for z in (x, y):
            reach[:, g["round"]] += np.bincount(z, minlength=n)
        if known:
            w = np.full(sims, idx[g["won"]])
        else:
            m = S[x, rows] - S[y, rows] + rng.normal(0, noise, sims)
            if g["region"]:
                m += host[x] - host[y]
            w = np.where(m > 0, x, y)
        won[p] = w
        meet[p] = np.bincount(x * n + y, minlength=n * n).reshape(n, n)
        side[p] = (np.bincount(x, minlength=n) / sims, np.bincount(y, minlength=n) / sims)
    last = won[max(games, key=lambda p: (games[p]["round"], p))]
    reach[:, R] = np.bincount(last, minlength=n)
    return {"reach": reach / sims, "meet": meet, "side": side}


def _paths(games, res, n, strength, sigma, edge, host) -> list[list]:
    """For each team and round: [round, most likely opponent, chance of meeting him if both get
    that far, win chance, second opponent, its chance]."""
    out = [[] for _ in range(n)]
    for p, g in sorted(games.items(), key=lambda kv: (kv[1]["round"], kv[0])):
        a, b = res["side"][p]
        both = res["meet"][p] + res["meet"][p].T
        for t in range(n):
            mine = max(a[t], b[t])
            if mine <= 0 or any(x[0] == g["round"] for x in out[t]):
                continue
            opp = both[t].astype(float)
            if g["slots"][0][0] != "r":             # which half he is in settles who he can meet
                opp = (b if a[t] > 0 else a).copy()
            elif opp.sum() < 200:
                continue
            opp[t] = 0
            if opp.sum() <= 0:
                continue
            opp /= opp.sum()
            top = np.argsort(-opp)[:2]
            e = (host[t] - host[top[0]]) if g["region"] else 0
            out[t].append([g["round"], int(top[0]), round(float(opp[top[0]]), 3),
                           round(phi((strength[t] - strength[top[0]] + e) / sigma), 3),
                           int(top[1]) if opp[top[1]] > 0.02 else None, round(float(opp[top[1]]), 3),
                           round(float((opp * strength).sum()), 2)])
    return out


# --------------------------------------------------------------------------- #
# The page's data
# --------------------------------------------------------------------------- #
def composite(sid: int, div: str, sunday: str, folder: Path = ROOT / "composite") -> dict | None:
    """The blend saved for this field: the latest dated within three days of Selection Sunday."""
    best = None
    d = dt.date.fromisoformat(sunday)
    for f in sorted(folder.glob(f"{div}-{sid}-*.json")):
        c = json.loads(f.read_text())
        if abs((dt.date.fromisoformat(c["date"]) - d).days) <= 3:
            best = c
    return best


def model(fit: dict, drift: float = 0.0) -> dict:
    """What the site needs to play games itself (any matchup, and the bracket optimizer): averages,
    and in points how far results stray (sigma), how unsure a rating is (tau) and may still move (drift)."""
    return {"mu": round(fit["mu"], 2), "mu_t": round(fit["mu_t"], 2), "sigma": round(fit["sigma"], 2), "tau": TAU, "drift": round(drift, 2)}


def build(conn: sqlite3.Connection, sid: int, div: str, teams: dict[int, dict], bracket: dict | None,
          today: str, factors: dict[int, dict] | None = None, avg: dict | None = None,
          blend: dict | None = None, rows: list[dict] | None = None, seed: int = 1) -> dict | None:
    """Everything a division's tournament page shows. teams: {team_id: {slug, name, w, l, ...}}."""
    if not bracket:
        return None
    games, seeds = bracket["games"], bracket["seeds"]
    projected = "autos" in bracket
    ids = {v["slug"]: t for t, v in teams.items()}
    field = sorted(seeds, key=lambda s: (seeds[s], s))
    missing = [s for s in field if s not in ids]
    if missing:
        raise ValueError(f"{div} bracket: no team for {missing}")
    if div == "d2" and not any(g["region"] for g in games.values()):    # ncaa.com leaves D2's regions unnamed
        for r in range(8):
            mine = [v for p in range(101 + 4 * r, 105 + 4 * r) for _, v in games[p]["slots"]]
            name = statistics.mode([teams[ids[s]].get("region") or f"Region {r + 1}" for s in mine])
            for p in (*range(101 + 4 * r, 105 + 4 * r), 201 + 2 * r, 202 + 2 * r, 301 + r):
                games[p]["region"] = name
    idx = {s: i for i, s in enumerate(field)}
    dates = [r[0] for r in conn.execute("SELECT date FROM model_meta WHERE season_id=? AND division=? AND date<=? "
                                        "ORDER BY date", (sid, div, today))]
    asof = lambda day: max((d for d in dates if d < day), default=dates[0])
    starts = {}
    for g in games.values():
        if g["date"]:
            starts[g["round"]] = min(g["date"], starts.get(g["round"], "9999"))
    lo = min(g["round"] for g in games.values())
    sel = asof(starts[lo]) if starts.get(lo) else dates[-1]
    base = load_fit(conn, sid, div, sel)
    blend = blend if blend is not None else (None if projected else composite(sid, div, sel))
    gone = availability.load(sid) if rows is None else rows
    drift = 0.0
    if projected:                                   # who will be out in March, and how far ratings may move by then
        opens = f"{sid}-03-{16 if div == 'd1' else 13}"
        gone = [r for r in gone if not r["until"] or r["until"] >= opens]
        drift = DRIFT * max((dt.date.fromisoformat(opens) - dt.date.fromisoformat(today)).days, 0)

    def ratings(day, cut):
        """(fit, rating per 100, the same with lineup news, the news) for games on `day`, from
        results through `cut`."""
        fit = load_fit(conn, sid, div, cut)
        pts = fit["mu_t"] / 100
        adj = availability.points(conn, sid, day, gone)
        em = np.zeros(len(field))
        for s, i in idx.items():
            t = ids[s]
            now, then = fit["teams"][t]["adj_em"], base["teams"][t]["adj_em"]
            em[i] = (blend["ratings"].get(s, then) + now - then) if blend else now
        news = em + np.array([adj.get(ids[s], {}).get("pts", 0) / pts for s in field])
        return fit, em, news, adj

    hosts = {s for s in field if seeds[s] == 1} if div == "d2" else set()
    done = {r: all(g["won"] for g in games.values() if g["round"] == r) for r in range(max(g["round"] for g in games.values()) + 1)}
    stages = [r for r in sorted(done) if r == lo or all(done[q] for q in done if q < r)]
    finished = all(done.values())
    keys = ROUNDS[div]
    stage_out, by_round, first_em = [], {}, None
    partial = not finished and any(g["won"] for g in games.values() if g["round"] == stages[-1])
    for r, now in [(r, False) for r in stages] + ([(stages[-1], True)] if partial else []):
        day = today if now or not starts.get(r) else starts[r]
        cut = dates[-1] if now or not starts.get(r) else asof(starts[r])
        fit, em, news, adj = ratings(day, cut)
        first_em = em if first_em is None else first_em
        pts, edge = fit["mu_t"] / 100, 2 * fit["h"] * fit["mu_t"] / 100
        host = np.array([edge if s in hosts else 0.0 for s in field])
        sigma = math.hypot(fit["sigma"], math.sqrt(2) * drift)
        adjust = {idx[teams[t]["slug"]]: {"pts": round(a["pts"], 1), "players": a["players"]}
                  for t, a in adj.items() if t in teams and teams[t]["slug"] in idx}
        by_round["now" if now else r] = (fit, em, news, host, sigma)

        def odds(em):
            st = em * pts
            res = simulate(games, idx, st, fit["sigma"], r, np.random.default_rng(seed + r), edge=edge, hosts=hosts,
                           rank=first_em, now=now, drift=drift)
            paths = _paths(games, res, len(field), st, sigma, edge, host)
            # path strength: average rating of the likely opponents through the national semifinal (D1) or the region (D2)
            want = [i for i, (k, *_) in enumerate(keys) if k in (("r64", "r32", "s16", "e8", "f4") if div == "d1" else ("r64", "r32", "s16"))]
            hard = [None if not all(any(x[0] == w for x in p) for w in want)
                    else round(float(np.mean([x[6] for x in p if x[0] in want]) / pts), 1) for p in paths]
            return {"em": [round(float(x), 1) for x in em], "odds": [[round(float(x), 4) for x in row[1:]] for row in res["reach"]],
                    "paths": [[x[:6] for x in p] for p in paths], "path_em": hard}

        lost = [idx[s] for s in field if any(g["won"] and (g["round"] < r or now) and s in (g["teams"] or ()) and g["won"] != s
                                             for g in games.values())]
        stage_out.append({"round": r, "short": "Pre-tournament" if r == lo and not now else "Now" if now else keys[r][1],
                          "ratings_through": cut, **odds(em), "out": lost, "adjust": adjust,
                          "news": odds(news) if adjust else None})
    glist = []
    for p, g in games.items():
        pair = g["teams"] or ([v for _, v in g["slots"]] if all(k == "t" for k, _ in g["slots"]) else None)
        o = {"pos": p, "round": g["round"], "region": g["region"], "date": g["date"], "time": g["time"], "tv": g["tv"],
             "slots": [[k, idx[v] if k == "t" else v] for k, v in g["slots"]], "score": g["score"],
             "won": idx.get(g["won"]) if g["won"] else None, "teams": [idx[s] for s in pair] if pair else None}
        if pair:
            use = "now" if "now" in by_round and not g["won"] else g["round"] if g["round"] in by_round else stages[-1]
            fit, em, news, host, sigma = by_round[use]
            i, j = o["teams"]
            a, b = fit["teams"][ids[pair[0]]], fit["teams"][ids[pair[1]]]
            poss = a["adj_t"] * b["adj_t"] / fit["mu_t"]
            total = (a["adj_o"] + b["adj_d"] + b["adj_o"] + a["adj_d"] - 2 * fit["mu"]) * poss / 100
            o["poss"] = round(poss, 1)
            for tail, e in (("", em), ("_news", news)):
                if tail and e[i] == em[i] and e[j] == em[j]:
                    continue
                m = (e[i] - e[j]) * fit["mu_t"] / 100 + (host[i] - host[j] if g["region"] else 0)
                o.update({"p" + tail: round(phi(m / sigma), 4), "pred" + tail: [round((total + m) / 2, 1), round((total - m) / 2, 1)]})
            r = conn.execute("SELECT game_id, venue FROM games WHERE source='ncaa' AND source_game_id=?", (g["nid"],)).fetchone() if g["nid"] else None
            if r:
                o.update(id=r[0], venue=r[1])
        glist.append(o)
    tl = []
    fc = factors or {}
    for s in field:
        t, v = ids[s], teams[ids[s]]
        f = fc.get(t)
        tl.append({"slug": s, "name": v["name"], "seed": seeds[s], "rec": f"{v['w']}-{v['l']}", "conf": v["conf_short"],
                   "site": round(base["teams"][t]["adj_em"], 1), "rk": base["teams"][t]["rank_em"],
                   "auto": s in bracket["autos"] if projected else None,
                   "region": next(g["region"] for g in games.values() if ("t", s) in g["slots"]),
                   "f": {k: {x: f["adjusted"][k].get(x) for x in ("efg", "tov", "orb", "ftr")} for k in ("off", "def")} if f else None})
    who = lambda s: {"slug": s, "name": teams[ids[s]]["name"], "rec": f"{teams[ids[s]]['w']}-{teams[ids[s]]['l']}"}
    regions = list(dict.fromkeys(t["region"] for t in sorted(tl, key=lambda t: next(p for p, g in games.items() if ("t", t["slug"]) in g["slots"] and g["round"] >= 0)) if t["region"]))
    return {"season": sid, "div": div, "projected": projected, "asof": today if projected else dates[-1], "sims": SIMS,
            "finished": finished, "weights": (blend or {}).get("weights"), "rounds": [{"key": k, "name": a, "short": b, "when": w} for (k, a, b), w in
                       itertools.zip_longest(keys, (bracket.get("when") or [])[:len(keys)])],
            "first_round": lo, "regions": sorted(regions) if projected or div == "d2" else regions,
            "tops": {k: teams[ids[v]]["name"] for k, v in (bracket.get("top") or {}).items()},
            "last_in": [who(s) for s in bracket.get("last_in", [])], "first_out": [who(s) for s in bracket.get("first_out", [])],
            "avg": {k: round(avg[k], 1) for k in ("efg", "tov", "orb", "ftr") if avg and avg.get(k) is not None},
            "model": model(base, drift),
            "teams": tl, "games": glist, "stages": stage_out}


def publish(conn: sqlite3.Connection, site: Path, sid: int, teams: dict, rec: dict, sims: dict,
            factor_result: dict, today: dt.date, players: dict | None = None, shooting: dict | None = None) -> list[str]:
    """tournament/{div}-{season}.json for this season, plus the saved past ones and an index. A
    failure here must not stop the nightly site, so it is reported and skipped."""
    out, seasons = [], {"d1": [], "d2": []}
    folder = site / "tournament"
    (folder / "teams").mkdir(parents=True, exist_ok=True)
    for f in sorted((ROOT / "tournament" / "teams").glob("d[12]-*.json")):
        (folder / "teams" / f.name).write_text(f.read_text())
        out.append(f"tournament/teams/{f.name}")
    for f in sorted((ROOT / "tournament").glob("d[12]-*.json")):
        (folder / f.name).write_text(f.read_text())
        seasons[f.name[:2]].append(int(f.stem[3:]))
        out.append(f"tournament/{f.name}")
    for div in ("d1", "d2"):
        if sid in seasons[div] or div not in sims:
            continue
        try:
            body = stored(conn, sid, div)
            info = {t: {"slug": v["slug"], "name": v["name"], "conf_short": v["conf_short"], "region": v["region"],
                        "w": rec.get(t, (0, 0))[0], "l": rec.get(t, (0, 0))[1]} for t, v in teams.items()}
            bracket = parse_feed(body, div)
            if not bracket:
                ds = conn.execute("SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=?", (sid, div)).fetchone()[0]
                fit = load_fit(conn, sid, div, ds)["teams"]
                mine = {t: v for t, v in teams.items() if t in fit}
                bids = {v["slug"]: (sims[div].get(t) or {}).get("bid") for t, v in mine.items()}
                bracket = project(div, bids, {v["slug"]: v["conf_id"] for v in mine.values()},
                                  {v["slug"]: fit[t]["adj_em"] for t, v in mine.items()},
                                  {v["conf_id"]: v["region"] for v in mine.values()}, 76 if div == "d1" else 64)
                if bracket:
                    bracket["when"] = when(body, div)
            fr = factor_result.get(div) or {}
            data = build(conn, sid, div, info, bracket, today.isoformat(), fr.get("teams"), fr.get("avg"))
            about = None
            if data and fr.get("teams"):
                ds = conn.execute("SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=?", (sid, div)).fetchone()[0]
                ids = {v["slug"]: t for t, v in teams.items()}
                about = profiles.build(load_fit(conn, sid, div, ds), {t: x["adjusted"] for t, x in fr["teams"].items()}, fr["avg"],
                                       fr["weights"], players or {}, shooting or {}, {t["slug"]: ids[t["slug"]] for t in data["teams"]}, ds)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"tournament {div} {sid} skipped: {type(e).__name__}: {e}")
            continue
        if data:
            (folder / f"{div}-{sid}.json").write_text(json.dumps(data, separators=(",", ":")))
            seasons[div].append(sid)
            out.append(f"tournament/{div}-{sid}.json")
            if about:
                (folder / "teams" / f"{div}-{sid}.json").write_text(json.dumps(about, separators=(",", ":")))
                out.append(f"tournament/teams/{div}-{sid}.json")
    (folder / "index.json").write_text(json.dumps({d: sorted(s, reverse=True) for d, s in seasons.items()}))
    return out + ["tournament/index.json"]


# --------------------------------------------------------------------------- #
# Saving a finished tournament
# --------------------------------------------------------------------------- #
def blend_2026(conn, day: str, weights: dict) -> dict:
    """The 2026 field's composite at today's weights, from the ratings saved for last year's page
    (data/reference/tournament-2026-composite.csv). Massey was saved as a rank, so it takes the
    rating the site gave the team at that rank. Each source is matched to the site's scale."""
    from .composite import key
    fit = load_fit(conn, 2026, "d1", day)["teams"]
    by_rank = {r["rank_em"]: r["adj_em"] for r in fit.values()}
    names = {}
    for t, slug, name in conn.execute("SELECT team_id, slug, name FROM teams"):
        if t in fit:
            names[key(name)] = names[key(slug)] = t
    with open(ROOT / "rating_aliases.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            v = list(r.values())
            for a in v:
                for b in v:
                    if a and b and key(a) not in names and key(b) in names:
                        names[key(a)] = names[key(b)]
    with open(ROOT / "reference" / "tournament-2026-composite.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    lost = [r["team"] for r in rows if key(r["team"]) not in names]
    if lost:
        raise ValueError(f"no match for {lost}")
    ids = [names[key(r["team"])] for r in rows]
    src = {"site": [fit[t]["adj_em"] for t in ids], "kenpom": [float(r["kenpom_net"]) for r in rows],
           "torvik": [float(r["torvik_net"]) for r in rows], "massey": [by_rank[int(r["massey_rank"])] for r in rows]}
    m, s = statistics.mean(src["site"]), statistics.pstdev(src["site"])
    z = {k: [(x - statistics.mean(v)) / statistics.pstdev(v) * s + m for x in v] for k, v in src.items()}
    slug = dict(conn.execute("SELECT team_id, slug FROM teams"))
    return {"weights": weights, "ratings": {slug[t]: sum(w * z[k][i] for k, w in weights.items()) for i, t in enumerate(ids)}}


def save_profiles(conn, sid: int, div: str, field: list[str], first: str, rows: list[dict], tab: dict, day: str) -> None:
    """The field's team profiles for a finished tournament, from games before it began."""
    from . import bpm, factors
    from .pbp_season import team_shooting
    from .players import season_players
    fit = load_fit(conn, sid, div, day)
    conn.execute(f"CREATE TEMP VIEW games AS SELECT * FROM main.games WHERE date < '{dt.date.fromisoformat(first)}'")
    try:                                            # everything below reads games through the view
        players = season_players(conn, sid)
        lost, shots = conn.execute("SELECT SUM(t.unknown_a), SUM(t.rim_a + t.jumper_a + t.three_a) FROM pbp_team_game t "
                                   "JOIN pbp_game p USING (game_id) JOIN games g USING (game_id) WHERE p.reconciled=1 AND g.season_id=?", (sid,)).fetchone()
        # 2025-26 play-by-play gives no location for 9% of shots, nearly all misses: no shot mix then
        shooting = team_shooting(conn, sid) if (lost or 0) < 0.01 * (shots or 0) else {}
        bpm.compute(conn, sid, {t: players.get(t, []) for t in fit["teams"]},
                    {t: (v["adj_em"], v["adj_o"], v["adj_d"], div) for t, v in fit["teams"].items()}, {div: fit["mu"]})
    finally:
        conn.execute("DROP VIEW temp.games")
    ids = {s: t for t, s in conn.execute("SELECT team_id, slug FROM teams")}
    data = profiles.build(fit, {t: x["adjusted"] for t, x in tab.items()}, factors.aggregate(rows)["off"], factors.weights(rows),
                          players, shooting, {s: ids[s] for s in field}, day)
    out = ROOT / "tournament" / "teams" / f"{div}-{sid}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, separators=(",", ":")))
    print(f"wrote {out}")


def main(argv=None) -> int:
    """python -m pipeline.tournament --db cbb.sqlite --season 2026 --div d1 --feed bracket.json"""
    from . import factors
    from .composite import WEIGHTS
    ap = argparse.ArgumentParser(description="Save a finished tournament's page data to data/tournament/")
    ap.add_argument("--db", required=True)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--div", choices=("d1", "d2"), required=True)
    ap.add_argument("--feed", help="a saved ncaa.com bracket; default: the one stored in the database")
    a = ap.parse_args(argv)
    conn = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    bracket = parse_feed(json.loads(Path(a.feed).read_text()) if a.feed else stored(conn, a.season, a.div), a.div)
    first = min(g["date"] for g in bracket["games"].values())
    day = conn.execute("SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=? AND date<?",
                       (a.season, a.div, first)).fetchone()[0]
    teams = {}
    for t, slug, name, conf in conn.execute("SELECT team_id, slug, name, conf_id FROM teams JOIN team_seasons USING (team_id) WHERE season_id=?", (a.season,)):
        teams[t] = {"slug": slug, "name": name, "conf_short": conf_short(conf), "region": conf_region(conf), "w": 0, "l": 0}
    for h, v, hs, vs in conn.execute("SELECT home_id, away_id, home_score, away_score FROM games WHERE season_id=? "
                                     "AND status='final' AND date<? AND home_score IS NOT NULL AND away_score IS NOT NULL", (a.season, first)):
        for t, won in ((h, hs > vs), (v, vs > hs)):
            if t in teams:
                teams[t]["w" if won else "l"] += 1
    rows = [r for r in factors.team_games(conn, a.season, a.div) if r["date"] < first]
    tab = {t: {"adjusted": x} for t, x in factors.adjusted(rows, sorted({r["team"] for r in rows})).items()}
    blend = blend_2026(conn, day, WEIGHTS["d1"]) if (a.season, a.div) == (2026, "d1") else None
    data = build(conn, a.season, a.div, teams, bracket, "9999-12-31", tab, factors.aggregate(rows)["off"], blend=blend)
    if not data["finished"]:
        print("The tournament isn't finished; nothing saved.")
        return 1
    out = ROOT / "tournament" / f"{a.div}-{a.season}.json"
    out.write_text(json.dumps(data, separators=(",", ":")))
    print(f"wrote {out}")
    save_profiles(conn, a.season, a.div, [t["slug"] for t in data["teams"]], first, rows, tab, day)
    return 0


if __name__ == "__main__":
    sys.exit(main())
