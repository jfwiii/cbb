"""Rotation players who missed their team's latest games, and ones just back.

From box scores only: we know who didn't play, not why. The cutoffs come from 2023-24 to 2025-26
games in all divisions (reports/phase5/absences.md): teams missing a player who averages 20+
minutes fall short of the predicted margin, those missing a lesser one don't, and after a dozen
missed games the rating has caught up.
"""
from __future__ import annotations

import collections
import sqlite3

MIN_MPG = 20        # minutes per game played
MIN_GAMES = 3       # games played, to be listed as missing
MAX_MISSED = 11     # longer absences are already in the team's rating
BACK_MISSED = 3     # straight games missed before a return counts
BACK_FOR = 2        # games a returning player stays listed


def find(played: list[bool]) -> tuple[str, int] | None:
    """("out", games missed in a row) or ("back", games missed before returning) from whether a
    player appeared in each of his team's games, oldest first."""
    runs = []                                       # [appeared, length], newest first
    for p in reversed(played):
        if runs and runs[-1][0] == p:
            runs[-1][1] += 1
        else:
            runs.append([p, 1])
    if not runs or not any(played):
        return None
    if not runs[0][0]:
        return ("out", runs[0][1]) if runs[0][1] <= MAX_MISSED and sum(played) >= MIN_GAMES else None
    if len(runs) > 1 and runs[0][1] <= BACK_FOR and runs[1][1] >= BACK_MISSED:
        return "back", runs[1][1]
    return None


def absences(conn: sqlite3.Connection, sid: int, players: dict[int, list[dict]]) -> dict[int, list[dict]]:
    """{team_id: notes}, missing players first, then by minutes. `players` carries BPM."""
    games = collections.defaultdict(list)           # games with player minutes, in order
    mins = collections.defaultdict(dict)
    for t, g, p, m in conn.execute(
            """SELECT b.team_id, b.game_id, b.player_id, b.minutes FROM player_game_box b
               JOIN games g USING (game_id) WHERE g.season_id=? AND g.status='final' AND b.minutes>0
               ORDER BY g.date, g.game_id""", (sid,)):
        if not games[t] or games[t][-1] != g:
            games[t].append(g)
        mins[t, p][g] = m
    out = {}
    for t, gs in games.items():
        notes = []
        for p in players.get(t, []):
            x = mins.get((t, p["player_id"]))
            if not x or sum(x.values()) / len(x) < MIN_MPG:
                continue
            hit = find([g in x for g in gs])
            if hit:
                bpm = p.get("bpm")
                notes.append({"name": p["name"], "kind": hit[0], "missed": hit[1],
                              "min": round(sum(x.values()) / len(x), 1),
                              "bpm": None if bpm is None else round(bpm, 1)})
        if notes:
            out[t] = sorted(notes, key=lambda n: (n["kind"] == "back", -n["min"]))
    return out
