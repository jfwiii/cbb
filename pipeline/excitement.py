"""Post-game Excitement rating (DESIGN.md, "Watch Score" feedback loop; Phase 5).

    Excitement = scaled(100 * (0.35 * Drama * (0.25 + 0.75 * Q) + 0.35 * Style + 0.30 * Stakes))

The same formula and weights as the Watch Score (pipeline/watch.py), so the two compare
directly, with what actually happened in place of the two parts that were forecasts:

Drama (for the Watch Score's closeness): how much the result was in doubt, the total movement
of the in-game home win probability from pregame to final (pipeline/pbp.py, win_prob and
excitement_stats).

Style (for expected style): what the game was like to watch, the average z-score (each capped
at +/-3) of pace, the lower of the two teams' scoring efficiencies (a shootout needs both teams
scoring; the combined figure rewards mismatches), and made threes, dunks and transition points
per 40 minutes.

Team quality (Q) and Stakes are the game's pregame values, unchanged, as stored with its Watch
Score. A game without a Watch Score (e.g. between divisions) gets Drama and Style but no
Excitement.

Drama and Style are percentiles against a fixed reference, every scored game of 2025-26 in all
three divisions, so a 90 means more drama (or style) than 90% of last season's games.
"""
from __future__ import annotations

import bisect
import json
import sqlite3

REF_SEASON = 2026           # 2025-26
STYLE_KEYS = ("pace", "eff", "threes", "dunks", "trans")
Z_CAP = 3.0


def _games(conn: sqlite3.Connection, where: str, args: tuple) -> dict[int, dict]:
    """Raw inputs per scored game: wp_swing plus the style stats per 40 minutes."""
    out = {}
    q = f"""SELECT g.game_id, p.wp_swing, p.total_sec, p.runs, p.dunks, p.lead_changes, p.max_run,
                   SUM(b.poss), MIN(100.0 * b.pts / b.poss), SUM(b.tpm), COUNT(b.team_id),
                   SUM(t.trans_pts), COUNT(t.team_id)
            FROM games g JOIN pbp_game p ON p.game_id=g.game_id
            JOIN team_game_box b ON b.game_id=g.game_id
            LEFT JOIN pbp_team_game t ON t.game_id=g.game_id AND t.team_id=b.team_id
            WHERE p.wp_swing IS NOT NULL AND {where}
            GROUP BY g.game_id"""
    for (gid, swing, sec, runs, dunks, lc, mr, poss, eff, tpm, nb, trans, nt) in conn.execute(q, args):
        if nb != 2 or not poss or not sec:
            continue
        per40 = 2400 / sec
        out[gid] = {"wp_swing": swing, "lead_changes": lc, "max_run": mr,
                    "pace": poss / 2 * per40, "eff": eff,
                    "threes": tpm * per40, "dunks": dunks * per40,
                    "trans": trans * per40 if nt == 2 else None}
    return out


class Reference:
    """Fixed scale from REF_SEASON: means and sds for the style z-scores, and the sorted
    Drama and Style values for percentiles."""

    def __init__(self, conn: sqlite3.Connection, season: int = REF_SEASON):
        g = _games(conn, "g.season_id=?", (season,))
        self.n = len(g)
        self.stats = {}
        for k in STYLE_KEYS:
            v = [x[k] for x in g.values() if x[k] is not None]
            mu = sum(v) / len(v) if v else 0.0
            sd = (sum((a - mu) ** 2 for a in v) / len(v)) ** 0.5 if v else 1.0
            self.stats[k] = (mu, sd or 1.0)
        self.drama = sorted(x["wp_swing"] for x in g.values())
        self.style = sorted(self.style_raw(x) for x in g.values())

    def style_raw(self, x: dict) -> float:
        zs = [max(-Z_CAP, min(Z_CAP, (x[k] - self.stats[k][0]) / self.stats[k][1]))
              for k in STYLE_KEYS if x[k] is not None]
        return sum(zs) / len(zs)

    @staticmethod
    def pct(sorted_vals: list, v: float) -> float:
        if not sorted_vals:
            return 50.0
        lo, hi = bisect.bisect_left(sorted_vals, v), bisect.bisect_right(sorted_vals, v)
        return 100 * (lo + hi) / 2 / len(sorted_vals)


# Live Excitement (site/lib/excite.mjs) projects the final number while a game is on; fit on
# 2025-26 and tested on 2026-27 (reports/phase5/live-excitement.md). Drama: swing so far plus
# LIVE_SWING * sqrt(share of the game left) * normal density at the live win probability. Style:
# the pace so far counts t / (t + LIVE_STYLE_SEC * share left), pregame Style the rest.
LIVE_SWING, LIVE_STYLE_SEC, LIVE_STYLE_PRIOR = 10.3, 1500, 0.4


def live_reference(ref: Reference) -> dict:
    """What the site needs to score a live game: the style scale, both percentile curves (101
    points) and the weights."""
    from .watch import SCALE, W_CQ, W_S, W_X
    n = ref.n - 1
    curve = lambda v: [round(v[round(i * n / 100)], 4) for i in range(101)]  # noqa: E731
    mu = sum(ref.style) / ref.n
    sd = (sum((x - mu) ** 2 for x in ref.style) / ref.n) ** 0.5
    return {"stats": {k: [round(m, 4), round(s, 4)] for k, (m, s) in ref.stats.items()},
            "drama": curve(ref.drama), "style": curve(ref.style), "cap": Z_CAP,
            "w": [W_CQ, W_X, W_S], "scale": [list(k) for k in SCALE], "swing": LIVE_SWING,
            "style_sec": LIVE_STYLE_SEC, "style_prior": round(LIVE_STYLE_PRIOR * sd, 4)}


def scores(conn: sqlite3.Connection, season: int, ref: Reference | None = None) -> dict[int, dict]:
    """{game_id: {"excitement", "drama", "style", "q", "stakes", "forecast", "lead_changes",
    "max_run"}} for a season, all 0-100. `forecast` is the pregame view of what Drama and Style
    measure, the average of the Watch Score's closeness and expected style. excitement, q,
    stakes and forecast are None without a pregame Watch Score."""
    from .watch import W_CQ, W_S, W_X, quality, scaled      # watch imports this module
    ref = ref or Reference(conn)
    if not ref.n:
        return {}
    pre = {r[0]: json.loads(r[1]) for r in conn.execute(
        "SELECT w.game_id, w.components FROM watch_scores w JOIN games g ON g.game_id=w.game_id "
        "WHERE g.season_id=? AND w.components IS NOT NULL", (season,))}
    out = {}
    for gid, x in _games(conn, "g.season_id=?", (season,)).items():
        d = ref.pct(ref.drama, x["wp_swing"])
        s = ref.pct(ref.style, ref.style_raw(x))
        c = pre.get(gid)
        e = None if c is None else \
            scaled(W_CQ * quality(d, c["q"]) + W_X * s + W_S * 100 * c["stakes"])
        out[gid] = {"excitement": None if e is None else round(e), "drama": round(d),
                    "style": round(s), "q": None if c is None else round(100 * c["q"]),
                    "stakes": None if c is None else round(100 * c["stakes"]),
                    "forecast": None if c is None else round(50 * (c["c"] + c["style"]), 1),
                    "lead_changes": x["lead_changes"], "max_run": x["max_run"]}
    return out
