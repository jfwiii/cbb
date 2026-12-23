"""Conference ratings, standings and simulations; player leaderboards (DESIGN.md,
"Conference ratings", site map: Conferences, Conference, Players).

Each conference is ranked by its members' average AdjEM. A Monte Carlo of the remaining
conference schedule (10,000 runs, pregame win probabilities from the current ratings) gives
projected conference records and regular-season title odds (ties share the title).
"""
from __future__ import annotations

import collections
import datetime as dt
import json
from pathlib import Path

import numpy as np

from . import config
from .names import conf_mid, conf_name, conf_region, conf_short, team_towns
from .ratings import MODEL_VERSION, load_fit, predict

SIMS = 10_000
CO_FAVORITE_GAP = 0.015
REGION_BIDS = 8          # D2: 64-team field, 8 per region
LEADER_MIN_PCT = 40.0


def _w(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":")))


def r1(x):
    return None if x is None else round(float(x), 1)


def simulate_conference(members: list[int], wins: dict, losses: dict, remaining: list,
                        fit: dict, rng) -> dict:
    """Projected conference wins/losses and title share per team."""
    ti = {t: i for i, t in enumerate(members)}
    W = np.tile(np.array([wins.get(t, 0) for t in members], dtype=float), (SIMS, 1))
    games_left = collections.Counter()
    if remaining:
        probs = []
        for g in remaining:
            p = predict(fit, g["home_id"], g["away_id"], bool(g["neutral"]), True) if fit else None
            probs.append(p["home_win_prob"] if p else 0.5)
            games_left[g["home_id"]] += 1
            games_left[g["away_id"]] += 1
        hw = rng.random((SIMS, len(remaining))) < np.array(probs)
        for j, g in enumerate(remaining):
            W[:, ti[g["home_id"]]] += hw[:, j]
            W[:, ti[g["away_id"]]] += ~hw[:, j]
    best = W.max(axis=1, keepdims=True)
    share = (W == best) / (W == best).sum(axis=1, keepdims=True)
    out = {}
    for t, i in ti.items():
        proj_w = float(W[:, i].mean())
        played = wins.get(t, 0) + losses.get(t, 0)
        out[t] = {"proj_w": round(proj_w, 1),
                  "proj_l": round(played + games_left[t] - proj_w, 1),
                  "title": round(float(share[:, i].mean()), 4),
                  "left": games_left[t]}
    return out


def build(conn, site: Path, sid: int, factor_result: dict, players: dict) -> list[str]:
    files = []
    rng = np.random.default_rng(sid)
    teams = {r["team_id"]: dict(r) for r in conn.execute(
        "SELECT team_id, slug, name FROM teams")}
    towns = team_towns(conn)
    rec = collections.defaultdict(lambda: [0, 0])
    for g in conn.execute("SELECT home_id, away_id, home_score, away_score FROM games "
                          "WHERE season_id=? AND status='final'", (sid,)):
        if g["home_score"] is None or g["away_score"] is None or g["home_score"] == g["away_score"]:
            continue
        w, l = (g["home_id"], g["away_id"]) if g["home_score"] > g["away_score"] else \
            (g["away_id"], g["home_id"])
        rec[w][0] += 1
        rec[l][1] += 1

    for div in config.DIVISIONS:
        ds = conn.execute("SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=? "
                          "AND model_version=?", (sid, div, MODEL_VERSION)).fetchone()[0]
        if not ds:
            continue
        fit = load_fit(conn, sid, div, ds)
        cur = fit["teams"]
        members = collections.defaultdict(list)
        names = {}
        for r in conn.execute(
                """SELECT ts.team_id, ts.conf_id, c.name FROM team_seasons ts
                   LEFT JOIN conferences c ON c.conf_id=ts.conf_id AND c.season_id=ts.season_id
                   WHERE ts.season_id=? AND ts.division=? AND ts.conf_id IS NOT NULL""", (sid, div)):
            members[r["conf_id"]].append(r["team_id"])
            names[r["conf_id"]] = conf_name(r["conf_id"])
        conf_of = {t: c for c, ts in members.items() for t in ts}

        cw, cl = collections.Counter(), collections.Counter()
        remaining = collections.defaultdict(list)
        for g in conn.execute(
                """SELECT game_id, home_id, away_id, status, home_score, away_score,
                          COALESCE(neutral,0) neutral FROM games
                   WHERE season_id=? AND is_conference=1 AND status IN ('final','scheduled')""",
                (sid,)):
            c = conf_of.get(g["home_id"])
            if c is None or conf_of.get(g["away_id"]) != c:
                continue
            if g["status"] == "final":
                if g["home_score"] is None or g["away_score"] is None:
                    continue
                w, l = (g["home_id"], g["away_id"]) if g["home_score"] > g["away_score"] else \
                    (g["away_id"], g["home_id"])
                cw[w] += 1
                cl[l] += 1
            else:
                remaining[c].append(g)

        ff = (factor_result.get(div) or {}).get("teams", {})
        conf_rows = []
        for c, ts in members.items():
            rated = [t for t in ts if t in cur]
            if not rated or "independent" in c:
                continue
            sim = simulate_conference(ts, cw, cl, remaining.get(c, []), fit, rng)
            avg = float(np.mean([cur[t]["adj_em"] for t in rated]))
            best = max(rated, key=lambda t: cur[t]["adj_em"])
            worst = min(rated, key=lambda t: cur[t]["adj_em"])
            # Title odds within Monte Carlo noise of the leader (10,000 runs: about +/-0.5 points
            # each, so 1.5 points between two teams) make co-favorites, best-rated first.
            by_odds = sorted(ts, key=lambda t: (-sim[t]["title"], -cur.get(t, {}).get("adj_em", -99)))
            top = sim[by_odds[0]]["title"]
            favs = sorted([t for t in by_odds if top - sim[t]["title"] < CO_FAVORITE_GAP and sim[t]["title"] > 0],
                          key=lambda t: -cur.get(t, {}).get("adj_em", -99)) or by_odds[:1]
            fav = favs[0]
            standings = []
            for t in ts:
                v = cur.get(t)
                fc = ff.get(t, {}).get("splits", {}).get("conference")
                standings.append({
                    "slug": teams[t]["slug"], "name": teams[t]["name"], "town": towns.get(t),
                    "cw": cw[t], "cl": cl[t], "w": rec[t][0], "l": rec[t][1],
                    "rk": v["rank_em"] if v else None, "em": r1(v["adj_em"]) if v else None,
                    "o": r1(v["adj_o"]) if v else None, "d": r1(v["adj_d"]) if v else None,
                    "t": r1(v["adj_t"]) if v else None,
                    "proj_w": sim[t]["proj_w"], "proj_l": sim[t]["proj_l"],
                    "title": sim[t]["title"], "left": sim[t]["left"],
                    "conf_factors": None if not fc or not fc["g"] else {
                        "g": fc["g"],
                        "off": {k: r1(fc["off"].get(k)) for k in ("eff", "efg", "tov", "orb", "ftr")},
                        "def": {k: r1(fc["def"].get(k)) for k in ("eff", "efg", "tov", "orb", "ftr")}},
                })
            standings.sort(key=lambda x: (-(x["cw"] - x["cl"]), -x["cw"], -(x["em"] or -99)))
            _w(site / f"conf/{div}/{c}.json", {
                "season": sid, "div": div, "conf": c, "name": names[c], "short": conf_short(c),
                "asof": ds,
                "avg_em": r1(avg), "sims": SIMS, "remaining_games": len(remaining.get(c, [])),
                "standings": standings})
            conf_rows.append({"conf": c, "name": names[c], "mid": conf_mid(c), "short": conf_short(c),
                              "teams": len(ts),
                              "avg_em": r1(avg),
                              "best": {"slug": teams[best]["slug"], "name": teams[best]["name"],
                                       "em": r1(cur[best]["adj_em"])},
                              "worst": {"slug": teams[worst]["slug"], "name": teams[worst]["name"],
                                        "em": r1(cur[worst]["adj_em"])},
                              "favorite": {"slug": teams[fav]["slug"], "name": teams[fav]["name"],
                                           "title": sim[fav]["title"]},
                              "favorites": [{"slug": teams[t]["slug"], "name": teams[t]["name"],
                                             "title": sim[t]["title"]} for t in favs],
                              "remaining_games": len(remaining.get(c, []))})
        conf_rows.sort(key=lambda x: -x["avg_em"])
        for i, r in enumerate(conf_rows, 1):
            r["rk"] = i
        # ---- region strength (D2: NCAA tournament regions are whole conferences) ----
        regions = collections.defaultdict(list)
        for c, ts in members.items():
            reg = conf_region(c)
            if reg:
                regions[reg] += [t for t in ts if t in cur]
        by_conf_avg = {r["conf"]: r["avg_em"] for r in conf_rows}
        region_rows = []
        for reg, ts in regions.items():
            if not ts:
                continue
            ems = sorted((cur[t]["adj_em"] for t in ts), reverse=True)
            best = max(ts, key=lambda t: cur[t]["adj_em"])
            ranked = sorted(ts, key=lambda t: -cur[t]["adj_em"])
            last_in = ranked[REGION_BIDS - 1] if len(ranked) >= REGION_BIDS else None
            confs = sorted({conf_of[t] for t in ts}, key=lambda c: -(by_conf_avg.get(c) or -99))
            region_rows.append({
                "region": reg, "teams": len(ts), "avg_em": r1(float(np.mean(ems))),
                "top8_em": r1(float(np.mean(ems[:REGION_BIDS]))),
                "top50": sum(1 for t in ts if cur[t]["rank_em"] <= 50),
                "best": {"slug": teams[best]["slug"], "name": teams[best]["name"],
                         "em": r1(cur[best]["adj_em"]), "rk": cur[best]["rank_em"]},
                # the region's 8th-best team: the rating line for its last bid
                "last_in": None if last_in is None else {
                    "slug": teams[last_in]["slug"], "name": teams[last_in]["name"],
                    "em": r1(cur[last_in]["adj_em"]), "rk": cur[last_in]["rank_em"]},
                "conferences": [{"conf": c, "short": conf_short(c), "avg_em": by_conf_avg.get(c)}
                                for c in confs]})
        region_rows.sort(key=lambda x: -x["top8_em"])
        for i, r in enumerate(region_rows, 1):
            r["rk"] = i
        _w(site / f"conferences/{div}.json", {"season": sid, "div": div, "asof": ds,
                                              "conferences": conf_rows,
                                              "regions": region_rows or None,
                                              "region_bids": REGION_BIDS})
        files += [f"conferences/{div}.json", f"conf/{div}/<conf>.json ({len(conf_rows)})"]

        # ---- player leaderboard -------------------------------------------------
        # Everyone who played is exported; the page applies the 40%-of-minutes and
        # shooting-attempt minimums (both on by default, both can be switched off).
        board = []
        for t in cur:
            plist = players.get(t, [])
            tg = max((p["g"] or 0 for p in plist), default=0)  # team games so far
            for p in plist:
                if not p["g"]:
                    continue
                g = p["g"]
                board.append({
                    "name": p["name"], "team": teams[t]["name"], "slug": teams[t]["slug"],
                    "conf": conf_of.get(t), "conf_short": conf_short(conf_of.get(t)),
                    "region": conf_region(conf_of.get(t)),
                    "town": towns.get(t), "cls": p["class"], "pos": p["position"],
                    "no": p["jersey"], "g": p["g"], "tg": tg, "min_pct": r1(p["min_pct"]),
                    "pts": p["pts"], "fgm": p["fgm"], "fga": p["fga"], "tpm": p["tpm"], "tpa": p["tpa"],
                    "ftm": p["ftm"], "fta": p["fta"], "mid_a": p.get("jumper_a"),
                    "ortg": r1(p["ortg"]), "usg": r1(p["usg"]), "shots": r1(p["shots"]),
                    "floor": r1(p["floor"]), "efg": r1(p["efg"]), "ts": r1(p["ts"]),
                    "orb_pct": r1(p["orb_pct"]), "drb_pct": r1(p["drb_pct"]),
                    "ast_pct": r1(p["ast_pct"]), "tov_pct": r1(p["tov_pct"]),
                    "blk_pct": r1(p["blk_pct"]), "stl_pct": r1(p["stl_pct"]),
                    "fc40": r1(p["fc40"]), "ftr": r1(p["ftr"]), "ft_pct": r1(p["ft_pct"]),
                    "twop_pct": r1(p["twop_pct"]), "tp_pct": r1(p["tp_pct"]), "tpar": r1(p["tpar"]),
                    "ppg": r1(p["pts"] / g), "rpg": r1((p["oreb"] + p["dreb"]) / g),
                    "apg": r1(p["ast"] / g),
                    "rim_pct": r1(p.get("rim_pct")), "mid_pct": r1(p.get("mid_pct")),
                    "rim_share": r1(p.get("rim_share")), "fd40": r1(p.get("fd40")),
                    "rim_a": p.get("rim_a"), "rim_m": p.get("rim_m"),
                    "bpm": r1(p.get("bpm")), "obpm": r1(p.get("obpm")), "dbpm": r1(p.get("dbpm")),
                    "on_ortg": r1(p.get("on_ortg")), "on_drtg": r1(p.get("on_drtg")),
                    "on_net": r1(p.get("on_net")), "on_poss": p.get("on_poss")})
        _w(site / f"players/{div}.json", {"season": sid, "div": div, "asof": ds,
                                          "min_pct": LEADER_MIN_PCT, "players": board})
        n_q = sum(1 for b in board if b["min_pct"] >= LEADER_MIN_PCT)
        files.append(f"players/{div}.json ({len(board)} players, {n_q} at 40%+ minutes)")
    return files
