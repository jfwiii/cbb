"""Seeds, rounds and regions of tournament games, for the Scoreboard, game and team pages.

NCAA tournament: from the stored bracket (tournament.fetch). D1 has seeds and named regions. D2
has seeds, and its region is the one the teams share until the quarterfinals. D3's bracket has
neither, so its games show only the round.

Conference tournaments: ncaa.com's scoreboard gives seeds for D1 (games.home_seed, away_seed),
with about one typo a season: teams it gives two seeds, or a seed another team has, go by infer(). It gives none for D2 and D3: infer() works
them out from the conference standings and the games on the schedule, and leaves a team blank
unless one answer fits. Seeds published by the conference can be typed into
data/tournament/conf-seeds-<season>.csv (conf_id, slug, seed) and win over both. How often
infer() is right: reports/phase5/tournament-seeds.md.
"""
from __future__ import annotations

import collections
import csv
from pathlib import Path

from . import conf_tourney, tournament
from .names import conf_short, team_region

FOLDER = Path(__file__).resolve().parent.parent / "data" / "tournament"
TRIES = 200_000         # steps before giving up on a conference
REACH, LIMIT, MARGIN = 0.06, 0.1, 0.03      # in winning percentage; see infer()


def listed(games: list[tuple]) -> dict[int, int]:
    """{team: seed} from (home, away, home seed, away seed), leaving out teams listed with two
    seeds or with one that another team has."""
    seen = collections.defaultdict(set)
    for h, a, hs, as_ in games:
        for t, s in ((h, hs), (a, as_)):
            if s:
                seen[t].add(int(s))
    n = collections.Counter(s for v in seen.values() for s in v)
    return {t: min(v) for t, v in seen.items() if len(v) == 1 and n[min(v)] == 1}


def _fits(order: list, fmt: dict, slots: list[int], won: dict) -> bool:
    """Whether every game on the schedule is one this seeding would produce. won: {pair: winner,
    or None if not played}."""
    alive = [(s, order[s]) if s >= 0 else None for s in slots]
    left = dict(won)
    size = len(alive)
    while len(alive) > 1:
        k = len(alive)
        if fmt["reseed"] and k < size and k <= 8:
            if "?" in alive:
                return not left                     # can't say who meets whom yet
            o = sorted(alive, key=lambda x: x[0] if x else 99)
            alive = [o[i] for j in range(k // 2) for i in (j, k - 1 - j)]
        nxt = []
        for x, y in zip(alive[::2], alive[1::2]):
            if x is None or y is None:
                nxt.append(x or y)
            elif "?" in (x, y):
                nxt.append("?")
            else:
                w = left.pop(frozenset((x[1], y[1])), None)
                nxt.append("?" if w is None else x if w == x[1] else y)
        alive = nxt
    return not left


def infer(pct: dict[int, float], fmt: dict, games: list[tuple]) -> dict[int, int]:
    """{team: seed} for the teams whose seed is certain. games: the conference tournament's (date,
    home, away, home won or None). Tries every order close to the standings (ours can differ from the
    conference's by a game or so, and ties are broken by rules we don't have) and keeps those
    that produce exactly the games on the schedule. A seed counts if it is the same in all of
    them that disagree with the standings about as little as the best one does."""
    teams = min(fmt["teams"], len(pct))
    settled = conf_tourney.settle(games)
    field = {t for h, a, _ in settled for t in (h, a)}
    if teams < 2 or not field or len(field) > teams or not field <= set(pct):
        return {}
    won = {frozenset((h, a)): None if w is None else h if w else a for h, a, w in settled}
    if len(won) < len(settled):
        return {}
    slots = conf_tourney.slots(teams, fmt.get("entry"))
    foe = {}                                        # who meets in their first game, by seed
    for x, y in zip(slots[::2], slots[1::2]):
        if x >= 0 and y >= 0:
            foe[x], foe[y] = y, x
    firsts = {}                                     # teams that met in both teams' first game
    seen = set()
    for h, a, _ in settled:
        if h not in seen and a not in seen:
            firsts[h], firsts[a] = a, h
        seen |= {h, a}
    by = sorted(pct, key=lambda t: -pct[t])
    found, order, steps = [], [], [0]

    def place(cost: float) -> None:
        steps[0] += 1
        i = len(order)
        if steps[0] > TRIES or cost > LIMIT:
            return
        if i == teams:
            if field <= set(order) and _fits(order, fmt, slots, won):
                found.append((cost, tuple(order)))
            return
        rest = [t for t in by if t not in order]
        for t in rest:
            gap = sum(pct[r] - pct[t] for r in rest if pct[r] > pct[t])
            if pct[rest[0]] - pct[t] > REACH:
                break
            j = foe.get(i, -1)
            if 0 <= j < i and order[j] in firsts and firsts[order[j]] != t:
                continue
            order.append(t)
            place(cost + gap)
            order.pop()

    place(0.0)
    if not found or steps[0] > TRIES:
        return {}
    best = min(c for c, _ in found)
    can = collections.defaultdict(set)
    for c, o in found:
        if c <= best + MARGIN:
            for i, t in enumerate(o):
                can[t].add(i + 1)
    return {t: min(s) for t, s in can.items() if len(s) == 1 and t in field}


def _typed(sid: int, folder: Path) -> dict[str, dict[str, int]]:
    path = folder / f"conf-seeds-{sid}.csv"
    out = collections.defaultdict(dict)
    if path.exists():
        with open(path, newline="") as fh:
            for r in csv.DictReader(fh):
                out[r["conf_id"]][r["slug"]] = int(r["seed"])
    return out


def conference_games(conn, sid: int, folder: Path = FOLDER) -> dict[int, dict]:
    """{game_id: {"name", "home", "away"}} for the season's conference tournament games."""
    out = {}
    slug = dict(conn.execute("SELECT team_id, slug FROM teams").fetchall())
    typed = _typed(sid, folder)
    for div in ("d1", "d2", "d3"):
        conf = dict(conn.execute("SELECT team_id, conf_id FROM team_seasons WHERE season_id=? AND division=? "
                                 "AND conf_id IS NOT NULL", (sid, div)).fetchall())
        formats = conf_tourney.load(sid, div)
        wl = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
        real = collections.defaultdict(list)
        for gid, d, h, a, hp, ap, kind, hs, as_, status in conn.execute(
                "SELECT game_id, date, home_id, away_id, home_score, away_score, game_type, home_seed, away_seed, status "
                "FROM games WHERE season_id=? AND is_conference=1 AND status IN ('final','live','scheduled')", (sid,)).fetchall():
            c = conf.get(h)
            if not c or conf.get(a) != c:
                continue
            done = status == "final" and hp is not None and hp != ap
            if kind == conf_tourney.TAG:
                real[c].append((gid, d, h, a, hp > ap if done else None, hs, as_))
            elif done:
                wl[c][h][hp < ap] += 1
                wl[c][a][hp > ap] += 1
        for c, games in real.items():
            got = listed([(g[2], g[3], g[5], g[6]) for g in games])
            if len(got) < len({t for g in games for t in g[2:4]}) and formats.get(c, {}).get("teams"):
                worked = infer({t: w / (w + l) for t, (w, l) in wl[c].items()}, formats[c], [g[1:5] for g in games])
                used = set(got.values())
                got.update({t: s for t, s in worked.items() if t not in got and s not in used})
            got.update({t: typed[c][slug[t]] for g in games for t in g[2:4] if slug.get(t) in typed.get(c, {})})
            for g in games:
                out[g[0]] = {"name": f"{conf_short(c) or c} Tournament", "home": got.get(g[2]), "away": got.get(g[3])}
    return out


D3_ROUNDS = ["First Round", "Second Round", "Round of 16", "Quarterfinals", "Semifinals", "Championship"]


def ncaa_games(body: dict | None, div: str, region_of: dict[str, str | None]) -> dict[str, dict]:
    """{ncaa.com game id: {"name", "round", "region", "seeds": {slug: seed}}} from a stored bracket.
    region_of: {slug: NCAA region}, for D2's unnamed regions."""
    c = ((body or {}).get("championships") or [None])[0]
    if not c:
        return {}
    raw = {g["bracketPositionId"]: g for g in c["games"]}
    names = {s["sectionId"]: tournament._title(s["title"]) for s in c["regions"]}
    labels = D3_ROUNDS if div == "d3" else [r[1] for r in tournament.ROUNDS[div]]

    def top(p: int) -> int:                         # the region's last game on this game's way up
        while p // 100 < 3 and raw[p].get("victorBracketPositionId") in raw:
            p = raw[p]["victorBracketPositionId"]
        return p

    votes = collections.defaultdict(collections.Counter)
    if div == "d2":
        for p, g in raw.items():
            if p // 100 == 1:
                votes[top(p)].update(r for t in g["teams"] if (r := region_of.get(t.get("seoname"))))
    out = {}
    for p, g in raw.items():
        if not g.get("contestId"):
            continue
        region = names.get(g["sectionId"]) or None
        if div == "d1" and p // 100 == 1:           # an opening-round game belongs to the region it feeds
            region = names.get(raw.get(g.get("victorBracketPositionId"), {}).get("sectionId")) or None
        elif div == "d2":
            region = votes[top(p)].most_common(1)[0][0] if p // 100 <= 3 and votes[top(p)] else None
        out[str(g["contestId"])] = {
            "name": "NCAA Tournament", "round": labels[p // 100 - 1], "region": region,
            "seeds": {t["seoname"]: int(t["seed"]) for t in g["teams"] if t.get("seoname") and t.get("seed")}}
    return out


def season(conn, sid: int, folder: Path = FOLDER) -> dict[int, dict]:
    """{game_id: {"label", "home", "away"}}: what to call each tournament game ("NCAA Tournament · East
    Region · Round of 32") and its seeds, None where unknown."""
    out = {g: {"label": v["name"], "home": v["home"], "away": v["away"]} for g, v in conference_games(conn, sid, folder).items()}
    region_of = {s: team_region(s, c) for s, c in conn.execute(
        "SELECT t.slug, ts.conf_id FROM team_seasons ts JOIN teams t USING (team_id) WHERE ts.season_id=?", (sid,)).fetchall()}
    brackets = {}
    for div in ("d1", "d2", "d3"):
        brackets.update(ncaa_games(tournament.stored(conn, sid, div), div, region_of))
    for gid, nid, h, a, hs, as_ in conn.execute(
            """SELECT g.game_id, g.source_game_id, th.slug, ta.slug, g.home_seed, g.away_seed FROM games g
               JOIN teams th ON th.team_id=g.home_id JOIN teams ta ON ta.team_id=g.away_id
               WHERE g.season_id=? AND g.game_type='ncaa'""", (sid,)).fetchall():
        b = brackets.get(nid) or {"name": "NCAA Tournament", "round": None, "region": None, "seeds": {}}
        region = b["region"] and (b["region"] if b["region"].startswith("Region") else f"{b['region']} Region")
        out[gid] = {"label": " · ".join(x for x in (b["name"], region, b["round"]) if x),
                    "home": b["seeds"].get(h, hs), "away": b["seeds"].get(a, as_)}
    return out
