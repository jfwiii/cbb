"""Rating adjustments for players known to be out, doubtful or returning.

data/availability.csv holds what a person or a news scan found, one row per player and spell:

    season   2027
    team     our team slug
    player   as in the box score
    status   out / doubtful / questionable / probable / back
    from     first date it applies; `until` is the last (blank: still open)
    source   official (a conference or NCAA report) or the outlet that reported it; note: a link or detail

A player is worth his box-score value per minute over a replacement, times his minutes. Half of
that counts: in three seasons of games teammates made up the rest (reports/phase5/absences.md).
The team's rating already includes the games he missed, so only the difference between
tonight and his season so far is added: an absence fades as the rating catches up, and a
player who missed most of the season is worth more when he returns.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import sqlite3
from pathlib import Path

from .bpm import DEF_VALUE as D, OFF_VALUE as O

FILE = Path(__file__).resolve().parent.parent / "data" / "availability.csv"
PLAYS = {"out": 0.0, "doubtful": 0.25, "questionable": 0.5, "probable": 0.85, "back": 1.0}
SHARE = 0.5             # of a player's estimated value that shows up in results
PRIOR_MIN = 150         # minutes of an average player added to each player's record
REPLACEMENT = 0.75      # of an average player's value per minute
FIELDS = ("fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf")


def load(sid: int, path: Path = FILE) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with open(path, newline="") as fh:
        for n, r in enumerate(csv.DictReader(fh), 2):
            if int(r["season"]) != sid:
                continue
            if r["status"] not in PLAYS:
                raise ValueError(f"{path.name} line {n}: status {r['status']!r}, expected one of {list(PLAYS)}")
            dt.date.fromisoformat(r["from"])
            if r["until"]:
                dt.date.fromisoformat(r["until"])
            out.append(r)
    return out


def _norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


def _value(b) -> float:
    b = {k: b[k] or 0 for k in FIELDS}
    return (O["p2m"] * (b["fgm"] - b["tpm"]) + O["p3m"] * b["tpm"] + O["ftm"] * b["ftm"]
            + O["fgx"] * (b["fga"] - b["fgm"]) + O["ftx"] * (b["fta"] - b["ftm"]) + O["oreb"] * b["oreb"]
            + O["ast"] * b["ast"] + O["tov"] * b["tov"] + D["dreb"] * b["dreb"] + D["stl"] * b["stl"]
            + D["blk"] * b["blk"] + D["pf"] * b["pf"])


def points(conn: sqlite3.Connection, sid: int, date: str, rows: list[dict]) -> dict[int, dict]:
    """{team_id: {"pts": points a game to add to the team, "players": [...]}} for games on `date`,
    from box scores before it. A name that matches nobody raises: a typo must not pass silently."""
    rows = [r for r in rows if r["from"] <= date and (not r["until"] or date <= r["until"])]
    if not rows:
        return {}
    sums = ", ".join(f"SUM(b.{k}) {k}" for k in FIELDS)
    lg = conn.execute(f"SELECT SUM(b.minutes) m, {sums} FROM player_game_box b JOIN games g USING (game_id) "
                      "WHERE g.season_id=? AND g.date<?", (sid, date)).fetchone()
    mean = _value(lg) / lg["m"]
    out = collections.defaultdict(lambda: {"pts": 0.0, "players": []})
    for r in rows:
        t = conn.execute("SELECT team_id FROM teams WHERE slug=?", (r["team"],)).fetchone()
        if not t:
            raise ValueError(f"availability.csv: no team {r['team']!r}")
        n = conn.execute("""SELECT COUNT(DISTINCT game_id) FROM player_game_box JOIN games g USING (game_id)
                            WHERE team_id=? AND g.season_id=? AND g.date<? AND minutes>0""", (t[0], sid, date)).fetchone()[0]
        who = [p for p in conn.execute(
            f"""SELECT p.name, COUNT(*) g, SUM(b.minutes) m, {sums} FROM player_game_box b
                JOIN games g USING (game_id) JOIN players p USING (player_id)
                WHERE b.team_id=? AND g.season_id=? AND g.date<? AND b.minutes>0 GROUP BY p.player_id""",
            (t[0], sid, date)) if _norm(p["name"]) == _norm(r["player"])]
        if not who:
            raise ValueError(f"availability.csv: {r['player']!r} has no box scores for {r['team']} before {date}")
        p = who[0]
        rate = (_value(p) + mean * PRIOR_MIN) / (p["m"] + PRIOR_MIN) - REPLACEMENT * mean
        pts = SHARE * rate * (PLAYS[r["status"]] * p["m"] / p["g"] - p["m"] / n)
        out[t[0]]["pts"] += pts
        out[t[0]]["players"].append({"name": p["name"], "status": r["status"], "min": round(p["m"] / p["g"], 1),
                                     "pts": round(pts, 1), "source": r["source"]})
    return dict(out)
