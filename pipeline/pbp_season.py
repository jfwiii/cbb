"""Season stats from the play-by-play summaries (DESIGN.md, Phase 5): shot mix and FG% by
zone, transition share, fouls drawn per 40, and on/off ratings.

Only games whose play-by-play reconciles to the box score are used; on/off also needs the
lineups to replay cleanly (pbp.LINEUP_OK). On/off possessions are time-proportional (the team's
box-score possessions times the share of minutes on the floor): points while on the floor are
exact, but the current feed doesn't list made free throws, so possessions can't be counted play
by play. Every on/off figure carries its possession count so small samples are visible.
"""
from __future__ import annotations

import collections
import sqlite3

ZONES = ("rim", "jumper", "three")
ONOFF_MIN_POSS = 40


def _pct(m, a):
    return 100 * m / a if a else None


def player_stats(conn: sqlite3.Connection, sid: int) -> dict[tuple[int, int], dict]:
    """{(team_id, player_id): stats} for a season."""
    out = {}
    rows = conn.execute(
        """SELECT pp.team_id, pp.player_id,
                  SUM(pp.rim_a) rim_a, SUM(pp.rim_m) rim_m, SUM(pp.jumper_a) jumper_a,
                  SUM(pp.jumper_m) jumper_m, SUM(pp.three_a) three_a, SUM(pp.three_m) three_m,
                  SUM(pp.unknown_a) unknown_a,
                  SUM(CASE WHEN pg.fd_known=1 THEN pp.fd END) fd,
                  SUM(CASE WHEN pg.fd_known=1 THEN COALESCE(b.minutes, 0) END) fd_min,
                  COUNT(*) g_pbp
           FROM pbp_player_game pp JOIN pbp_game pg USING (game_id)
           JOIN games gm ON gm.game_id=pp.game_id
           LEFT JOIN player_game_box b ON b.game_id=pp.game_id AND b.player_id=pp.player_id
           WHERE gm.season_id=? AND pg.reconciled=1
           GROUP BY pp.team_id, pp.player_id""", (sid,))
    for r in rows:
        known = (r["rim_a"] or 0) + (r["jumper_a"] or 0) + (r["three_a"] or 0)
        out[(r["team_id"], r["player_id"])] = {
            "g_pbp": r["g_pbp"],
            "rim_a": r["rim_a"], "rim_m": r["rim_m"], "jumper_a": r["jumper_a"],
            "jumper_m": r["jumper_m"], "three_a": r["three_a"], "three_m": r["three_m"],
            "rim_pct": _pct(r["rim_m"], r["rim_a"]), "mid_pct": _pct(r["jumper_m"], r["jumper_a"]),
            "rim_share": _pct(r["rim_a"], known), "mid_share": _pct(r["jumper_a"], known),
            "fd40": 40 * r["fd"] / r["fd_min"] if r["fd"] is not None and r["fd_min"] else None,
        }
    # on/off: team totals over the same clean-lineup games
    games = collections.defaultdict(dict)
    for r in conn.execute(
            """SELECT pp.game_id, pp.team_id, pp.player_id, pp.sec_on, pp.on_pf, pp.on_pa,
                      pg.total_sec, tb.poss, tb.pts, ob.pts opp_pts
               FROM pbp_player_game pp JOIN pbp_game pg USING (game_id)
               JOIN games gm ON gm.game_id=pp.game_id
               JOIN team_game_box tb ON tb.game_id=pp.game_id AND tb.team_id=pp.team_id
               JOIN team_game_box ob ON ob.game_id=pp.game_id AND ob.team_id=tb.opp_id
               WHERE gm.season_id=? AND pg.reconciled=1 AND pp.sec_on IS NOT NULL""", (sid,)):
        games[(r["team_id"], r["player_id"])][r["game_id"]] = r
    for key, gs in games.items():
        on = collections.Counter()
        off = collections.Counter()
        for r in gs.values():
            share = r["sec_on"] / r["total_sec"] if r["total_sec"] else 0
            poss = r["poss"] or 0
            on["poss"] += poss * share
            on["pf"] += r["on_pf"]
            on["pa"] += r["on_pa"]
            off["poss"] += poss * (1 - share)
            off["pf"] += r["pts"] - r["on_pf"]
            off["pa"] += r["opp_pts"] - r["on_pa"]
        d = out.setdefault(key, {})

        def rtg(c, k):       # too few possessions on (or off) the floor to say anything
            return 100 * c[k] / c["poss"] if c["poss"] >= ONOFF_MIN_POSS else None
        on_net = None if rtg(on, "pf") is None else rtg(on, "pf") - rtg(on, "pa")
        off_net = None if rtg(off, "pf") is None else rtg(off, "pf") - rtg(off, "pa")
        d.update({
            "on_poss": round(on["poss"]), "off_poss": round(off["poss"]),
            "on_ortg": rtg(on, "pf"), "on_drtg": rtg(on, "pa"), "on_net": on_net,
            "off_ortg": rtg(off, "pf"), "off_drtg": rtg(off, "pa"), "off_net": off_net,
            "onoff": on_net - off_net if on_net is not None and off_net is not None else None,
        })
    return out


def team_shooting(conn: sqlite3.Connection, sid: int) -> dict[int, dict]:
    """{team_id: {"g": games, "off": {...}, "def": {...}}} shot mix, FG% by zone, transition."""
    tot = collections.defaultdict(lambda: {"off": collections.Counter(), "def": collections.Counter(),
                                           "g": 0})
    for r in conn.execute(
            """SELECT t.*, o.team_id opp_team FROM pbp_team_game t
               JOIN pbp_team_game o ON o.game_id=t.game_id AND o.team_id<>t.team_id
               JOIN pbp_game pg ON pg.game_id=t.game_id JOIN games g ON g.game_id=t.game_id
               WHERE g.season_id=? AND pg.reconciled=1""", (sid,)):
        tot[r["team_id"]]["g"] += 1
        for k in ("rim_a", "rim_m", "jumper_a", "jumper_m", "three_a", "three_m", "unknown_a",
                  "trans_a", "trans_m", "trans_pts"):
            tot[r["team_id"]]["off"][k] += r[k] or 0
    # defense: what opponents did
    for r in conn.execute(
            """SELECT t.team_id, o.* FROM pbp_team_game t
               JOIN pbp_team_game o ON o.game_id=t.game_id AND o.team_id<>t.team_id
               JOIN pbp_game pg ON pg.game_id=t.game_id JOIN games g ON g.game_id=t.game_id
               WHERE g.season_id=? AND pg.reconciled=1""", (sid,)):
        for k in ("rim_a", "rim_m", "jumper_a", "jumper_m", "three_a", "three_m", "unknown_a",
                  "trans_a", "trans_m", "trans_pts"):
            tot[r[0]]["def"][k] += r[k] or 0
    out = {}
    for t, v in tot.items():
        row = {"g": v["g"]}
        for side in ("off", "def"):
            c = v[side]
            known = c["rim_a"] + c["jumper_a"] + c["three_a"]
            fga = known + c["unknown_a"]
            row[side] = {
                "rim_share": _pct(c["rim_a"], known), "rim_pct": _pct(c["rim_m"], c["rim_a"]),
                "mid_share": _pct(c["jumper_a"], known), "mid_pct": _pct(c["jumper_m"], c["jumper_a"]),
                "three_share": _pct(c["three_a"], known), "three_pct": _pct(c["three_m"], c["three_a"]),
                "trans_share": _pct(c["trans_a"], fga),
                "trans_efg": _pct(c["trans_m"] + 0.5 * max(0, c["trans_pts"] - 2 * c["trans_m"]),
                                  c["trans_a"]),
            }
        out[t] = row
    return out
