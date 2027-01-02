"""Phase 2 site JSON (DESIGN.md, "Build approach"): everything the static site loads.

  ratings/{div}.json           current ratings table (+ 30-day AdjEM trend per team)
  ratings/{div}-history.json   ratings through every fitted date (as-of date picker)
  factors/{div}.json           four factors: season / last10 / conference raw, season adjusted,
                               ranks, percentiles; division regression weights
  teams/{slug}.json            team page: header, factors, contributions, schedule, players
  tonight/{date}.json          games for a date ranked by Watch Score (today-3 .. today+7)
  teams/index.json             slug -> name/division (route generation, search)
"""
from __future__ import annotations

import bisect
import collections
import datetime as dt
import json
import sqlite3
from pathlib import Path

import numpy as np

from . import config, excitement, seeds
from .factors import FACTORS
from .absences import absences
from .players import season_players
from .names import conf_mid, conf_name, conf_short, team_region, team_towns
from .ratings import MODEL_VERSION, load_fit
from .season_sim import crossover_rates, simulate
from .streams import stream_for

LOGO = "https://www.ncaa.com/sites/default/files/images/logos/schools/bgl/{slug}.svg"
SMALL_SAMPLE = 5
LEADER_MIN_PCT = 40.0


def _w(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), default=_round))


def _round(x):
    raise TypeError(type(x))


def r1(x):
    return None if x is None else round(float(x), 1)


def r3(x):
    return None if x is None else round(float(x), 3)


def rank_pct(values: dict, higher_better: bool) -> dict:
    """{key: (rank, percentile 0-100 where 100 = best)} over non-null values."""
    items = [(k, v) for k, v in values.items() if v is not None]
    items.sort(key=lambda kv: kv[1], reverse=higher_better)
    n = len(items)
    out = {}
    for i, (k, _) in enumerate(items):
        out[k] = (i + 1, round(100 * (1 - i / (n - 1)), 1) if n > 1 else 50.0)
    return out


# Which direction is "good" for each stat (offense / defense)
GOOD_OFF = {"efg": True, "tov": False, "orb": True, "ftr": True, "eff": True, "tpar": None,
            "tp": True, "twop": True, "ft": True, "ast": True, "blk": True, "stl": True}
GOOD_DEF = {"efg": False, "tov": True, "orb": False, "ftr": False, "eff": False}


TOURNEY: dict[int, dict] = {}  # conference and NCAA tournament games: label and seeds (seeds.py)
EXC: dict[int, dict] = {}      # post-game Excitement for this build's season, by game
GBOX: dict[int, dict] = {}     # post-game efficiency and possessions, with percentiles


def game_box_stats(conn: sqlite3.Connection, sid: int) -> dict[int, dict]:
    """{game_id: {"poss", "poss_pct", "home": [ORtg, pct], "away": [ORtg, pct]}} for finals.
    ORtg is points per 100 game possessions (both teams' estimates averaged); percentiles
    are within the team's division this season: ORtg among all team-games, and tempo
    (possessions per 40 minutes, so overtime doesn't count as pace) among all games."""
    rows = conn.execute(
        """SELECT g.game_id, hb.pts hp, ab.pts ap, hb.poss hpo, ab.poss apo, hb.minutes mins,
                  hs.division hdiv, as_.division adiv
           FROM games g
           JOIN team_game_box hb ON hb.game_id=g.game_id AND hb.team_id=g.home_id
           JOIN team_game_box ab ON ab.game_id=g.game_id AND ab.team_id=g.away_id
           LEFT JOIN team_seasons hs ON hs.team_id=g.home_id AND hs.season_id=g.season_id
           LEFT JOIN team_seasons as_ ON as_.team_id=g.away_id AND as_.season_id=g.season_id
           WHERE g.season_id=? AND g.status='final'""", (sid,)).fetchall()
    eff = collections.defaultdict(list)
    pace = collections.defaultdict(list)
    per = {}
    for r in rows:
        poss = ((r["hpo"] or 0) + (r["apo"] or 0)) / 2
        if poss <= 0 or r["hp"] is None or r["ap"] is None:
            continue
        p40 = poss * 40 / (r["mins"] or 40)
        he, ae = 100 * r["hp"] / poss, 100 * r["ap"] / poss
        per[r["game_id"]] = (poss, p40, he, ae, r["hdiv"], r["adiv"])
        eff[r["hdiv"]].append(he)
        eff[r["adiv"]].append(ae)
        pace[r["hdiv"]].append(p40)
    for d in list(eff):
        eff[d].sort()
    for d in list(pace):
        pace[d].sort()

    def pct(vals, v):
        if not vals:
            return None
        lo, hi = bisect.bisect_left(vals, v), bisect.bisect_right(vals, v)
        return round(100 * (lo + hi) / 2 / len(vals))
    return {gid: {"poss": r1(poss), "poss_pct": pct(pace[hd], p40),
                  "home": [r1(he), pct(eff[hd], he)], "away": [r1(ae), pct(eff[ad], ae)]}
            for gid, (poss, p40, he, ae, hd, ad) in per.items()}


def build(conn: sqlite3.Connection, site: Path, sid: int, factor_result: dict) -> list[str]:
    files = []
    EXC.clear()
    EXC.update(excitement.scores(conn, sid))
    TOURNEY.clear()
    TOURNEY.update(seeds.season(conn, sid))
    GBOX.clear()
    GBOX.update(game_box_stats(conn, sid))
    today = config.today_et()
    teams = {r["team_id"]: dict(r) for r in conn.execute(
        """SELECT t.team_id, t.slug, t.name, t.full_name, t.nickname, t.color, t.kind,
                  ts.division, ts.conf_id,
                  c.name conf_name FROM teams t
           LEFT JOIN team_seasons ts ON ts.team_id=t.team_id AND ts.season_id=?
           LEFT JOIN conferences c ON c.conf_id=ts.conf_id AND c.season_id=ts.season_id""",
        (sid,))}
    towns = team_towns(conn)
    for t, v in teams.items():
        v["town"] = towns.get(t)
        v["conf_short"] = conf_short(v["conf_id"])
        v["conf_full"] = conf_name(v["conf_id"])
        v["region"] = team_region(v["slug"], v["conf_id"])
        v["conf_mid"] = conf_mid(v["conf_id"])
    rec = collections.defaultdict(lambda: [0, 0])
    conf_rec = collections.defaultdict(lambda: [0, 0])
    sims: dict[str, dict] = {}       # full-season simulation by division
    xrates = crossover_rates(conn)
    for g in conn.execute("SELECT home_id, away_id, home_score, away_score, is_conference, "
                          "game_type FROM games WHERE season_id=? AND status='final'", (sid,)):
        if g["home_score"] is None or g["away_score"] is None or g["home_score"] == g["away_score"]:
            continue
        w, l = (g["home_id"], g["away_id"]) if g["home_score"] > g["away_score"] else \
            (g["away_id"], g["home_id"])
        rec[w][0] += 1
        rec[l][1] += 1
        if g["is_conference"] and g["game_type"] != "conf_tourney":
            conf_rec[w][0] += 1
            conf_rec[l][1] += 1

    _w(site / "teams/index.json", sorted(
        [{"slug": t["slug"], "name": t["name"], "div": t["division"], "conf": t["conf_id"],
          "conf_short": t["conf_short"], "town": t["town"]}
         for t in teams.values() if t["division"] in config.DIVISIONS],
        key=lambda x: x["name"]))
    files.append("teams/index.json")

    players = season_players(conn, sid)
    gone: dict[int, list[dict]] = {}              # missing and returning players
    try:
        from .pbp_season import team_shooting
        shooting_all = team_shooting(conn, sid)
    except sqlite3.OperationalError:          # summary tables not built yet
        shooting_all = {}
    meta_all = {}
    div_ctx = {}
    for div in config.DIVISIONS:
        meta = conn.execute("SELECT * FROM model_meta WHERE season_id=? AND division=? AND "
                            "model_version=? ORDER BY date DESC LIMIT 1",
                            (sid, div, MODEL_VERSION)).fetchone()
        if not meta:
            continue
        ds = meta["date"]
        meta_all[div] = meta
        fit_dates = [r[0] for r in conn.execute(
            "SELECT date FROM model_meta WHERE season_id=? AND division=? AND model_version=? "
            "ORDER BY date", (sid, div, MODEL_VERSION))]
        cur = {r["team_id"]: dict(r) for r in conn.execute(
            """SELECT r.* FROM ratings_daily r JOIN team_seasons ts ON ts.team_id=r.team_id
               AND ts.season_id=? AND ts.division=? WHERE r.date=? AND r.model_version=?""",
            (sid, div, ds, MODEL_VERSION))}
        hist = collections.defaultdict(dict)
        for r in conn.execute(
                f"""SELECT r.team_id, r.date, r.adj_em, r.adj_o, r.adj_d, r.adj_t, r.rank_em
                    FROM ratings_daily r WHERE r.model_version=? AND r.date IN
                    ({','.join('?' * len(fit_dates))})""", (MODEL_VERSION, *fit_dates)):
            if r["team_id"] in cur:
                hist[r["team_id"]][r["date"]] = r
        cutoff = (dt.date.fromisoformat(ds) - dt.timedelta(days=30)).isoformat()
        trend_dates = [d for d in fit_dates if d >= cutoff]

        # luck / sos ranks
        luck_rk = rank_pct({t: v["luck"] for t, v in cur.items()}, True)
        sos_rk = rank_pct({t: v["sos"] for t, v in cur.items()}, True)
        ncsos_rk = rank_pct({t: v["ncsos"] for t, v in cur.items()}, True)
        rows = []
        for t, v in sorted(cur.items(), key=lambda kv: kv[1]["rank_em"]):
            tm = teams[t]
            rows.append({
                "id": t, "slug": tm["slug"], "name": tm["name"], "conf": tm["conf_id"],
                "conf_short": tm["conf_short"], "conf_name": tm["conf_full"], "town": tm["town"],
                "conf_mid": tm["conf_mid"], "region": tm["region"], "w": rec[t][0], "l": rec[t][1], "cw": conf_rec[t][0], "cl": conf_rec[t][1],
                "rk": v["rank_em"], "em": r1(v["adj_em"]), "o": r1(v["adj_o"]),
                "o_rk": v["rank_o"], "d": r1(v["adj_d"]), "d_rk": v["rank_d"],
                "t": r1(v["adj_t"]), "t_rk": v["rank_t"],
                "luck": r3(v["luck"]), "luck_rk": luck_rk.get(t, (None,))[0],
                "sos": r1(v["sos"]), "sos_rk": sos_rk.get(t, (None,))[0],
                "ncsos": r1(v["ncsos"]), "ncsos_rk": ncsos_rk.get(t, (None,))[0],
                "se": r1(v["se_em"]), "rk_lo": v["rank_lo"], "rk_hi": v["rank_hi"],
                "g": v["games"], "small": v["games"] < SMALL_SAMPLE,
                "trend": [r1(hist[t][d]["adj_em"]) if d in hist[t] else None for d in trend_dates],
            })
        _w(site / f"ratings/{div}.json", {
            "season": sid, "div": div, "asof": ds, "model_version": MODEL_VERSION, "beta": True,
            "mu": r1(meta["mu"]), "home": r1(meta["h"]), "sigma": r1(meta["sigma"]),
            # home edge in points per game: home +h and visitor -h per 100 possessions
            "home_pts": r1(2 * meta["h"] * meta["mu_t"] / 100) if meta["mu_t"] else None,
            "n_games": meta["n_games"], "trend_dates": trend_dates, "dates": fit_dates,
            "teams": rows})
        _w(site / f"ratings/{div}-history.json", {
            "dates": fit_dates,
            "teams": {str(t): {k: [r1(hist[t][d][k]) if d in hist[t] else None
                                   for d in fit_dates] for k in ("adj_em", "adj_o", "adj_d", "adj_t")}
                      for t in cur}})
        files += [f"ratings/{div}.json", f"ratings/{div}-history.json"]

        # ---- four factors ------------------------------------------------------
        fr = factor_result.get(div)
        if not fr:
            continue
        ft = fr["teams"]
        ranks = {}
        for split in ("season", "last10", "conference"):
            for side, good in (("off", GOOD_OFF), ("def", GOOD_DEF)):
                for f, hb in good.items():
                    if hb is None:
                        continue
                    ranks[(split, side, f)] = rank_pct(
                        {t: ft[t]["splits"][split][side].get(f) for t in ft
                         if ft[t]["splits"][split]["g"]}, hb if side == "off" else hb)
        for side, good in (("off", GOOD_OFF), ("def", GOOD_DEF)):
            for f in FACTORS:
                hb = good[f]
                ranks[("adjusted", side, f)] = rank_pct(
                    {t: ft[t]["adjusted"][side].get(f) for t in ft}, hb)
        tempo_rk = rank_pct({t: ft[t]["splits"]["season"]["tempo"] for t in ft}, True)

        def cell(split, side, f, t, val):
            rk = ranks.get((split, side, f), {}).get(t)
            return [r1(val), rk[0] if rk else None, rk[1] if rk else None]

        frows = []
        for t in sorted(ft, key=lambda x: teams[x]["name"]):
            out = {"id": t, "slug": teams[t]["slug"], "name": teams[t]["name"],
                   "conf": teams[t]["conf_id"], "conf_short": teams[t]["conf_short"],
                   "town": teams[t]["town"], "region": teams[t]["region"]}
            for split in ("season", "last10", "conference"):
                s = ft[t]["splits"][split]
                out[split] = {"g": s["g"], "tempo": r1(s["tempo"]),
                              "off": {f: cell(split, "off", f, t, s["off"].get(f))
                                      for f in FACTORS + ("eff",)},
                              "def": {f: cell(split, "def", f, t, s["def"].get(f))
                                      for f in FACTORS + ("eff",)}}
            so = ft[t]["splits"]["season"]["off"]
            out["extra"] = {k: cell("season", "off", k, t, so.get(k))
                            for k in ("tpar", "tp", "twop", "ft", "ast", "blk", "stl")}
            out["extra"]["tempo"] = [r1(ft[t]["splits"]["season"]["tempo"]),
                                     tempo_rk.get(t, (None,))[0], None]
            a = ft[t]["adjusted"]
            out["adjusted"] = {
                "off": {f: cell("adjusted", "off", f, t, a["off"].get(f)) for f in FACTORS},
                "def": {f: cell("adjusted", "def", f, t, a["def"].get(f)) for f in FACTORS}}
            if t in cur:
                out["adjusted"]["off"]["eff"] = [r1(cur[t]["adj_o"]), cur[t]["rank_o"], None]
                out["adjusted"]["def"]["eff"] = [r1(cur[t]["adj_d"]), cur[t]["rank_d"], None]
            frows.append(out)
        n_eff = len(cur)
        for out in frows:  # percentile for adjusted efficiency from rank
            for side in ("off", "def"):
                e = out["adjusted"][side].get("eff")
                if e and e[1]:
                    e[2] = round(100 * (1 - (e[1] - 1) / max(n_eff - 1, 1)), 1)
        _w(site / f"factors/{div}.json", {
            "season": sid, "div": div, "asof": fr["date"], "weights": fr["weights"],
            "avg": {k: r1(v) for k, v in fr["avg"].items()}, "teams": frows})
        files.append(f"factors/{div}.json")

        # ---- team pages ----------------------------------------------------------
        frow = {r["id"]: r for r in frows}
        # BPM-style rating (Phase 5), team-adjusted to the current ratings
        from .bpm import compute as compute_bpm
        compute_bpm(conn, sid, {t: players.get(t, []) for t in cur},
                    {t: (v["adj_em"], v["adj_o"], v["adj_d"], div) for t, v in cur.items()},
                    {div: meta["mu"]})
        gone.update(absences(conn, sid, {t: players.get(t, []) for t in cur}))
        div_players = [p for t in cur for p in players.get(t, [])
                       if p["min_pct"] >= LEADER_MIN_PCT]
        pkeys = {"ortg": True, "usg": None, "shots": None, "floor": True, "efg": True, "ts": True,
                 "orb_pct": True, "drb_pct": True, "ast_pct": True, "tov_pct": False,
                 "blk_pct": True, "stl_pct": True, "fc40": False, "ftr": True, "ft_pct": True,
                 "twop_pct": True, "tp_pct": True, "tpar": None, "min_pct": None,
                 "rim_pct": True, "mid_pct": True, "rim_share": None, "fd40": True,
                 "on_ortg": True, "on_drtg": False, "on_net": True,
                 "bpm": True, "obpm": True, "dbpm": True}
        ppct = {k: rank_pct({p["player_id"]: p.get(k) for p in div_players}, hb)
                for k, hb in pkeys.items() if hb is not None}
        usage_ref = usage_line([p for p in div_players if p["ortg"] is not None])
        shoot = division_shooting(shooting_all, cur)
        if shoot:
            _w(site / f"shooting/{div}.json", {"season": sid, "div": div, "teams": [
                {"slug": teams[t]["slug"], "name": teams[t]["name"], "conf": teams[t]["conf_id"],
                 "conf_short": teams[t]["conf_short"],
                 **{k: s["off"][k][0] for k in ("rim_share", "three_share", "rim_pct", "three_pct")}}
                for t, s in shoot.items()]})
            files.append(f"shooting/{div}.json")
        div_ctx[div] = {"cur": cur, "frow": frow, "fr": fr, "ft": ft, "meta": meta,
                        "usage_ref": usage_ref}
        sims[div] = simulate(conn, sid, div, load_fit(conn, sid, div, ds), today.isoformat(),
                             xrates, np.random.default_rng(sid),
                             regions={v["conf_id"]: v["region"] for v in teams.values()})
        for t in cur:
            team_json(conn, site, sid, div, t, teams, rec, conf_rec, cur, frow.get(t), ft.get(t),
                      fr, players.get(t, []), ppct, today, usage_ref, shoot.get(t), sims[div].get(t),
                      gone.get(t))
        files.append(f"teams/<slug>.json ({len(cur)} {div} teams)")

    # ---- NCAA tournament pages (unlisted for now) ----------------------------------
    from . import tournament
    files += tournament.publish(conn, site, sid, teams, rec, sims, factor_result, today, players, shooting_all)

    # ---- conferences + player leaderboards -------------------------------------------
    from .conferences import build as build_conferences
    files += build_conferences(conn, site, sid, factor_result, players, sims)

    # ---- tonight + game detail ------------------------------------------------------
    n_detail = 0
    for k in range(-3, 8):
        d = today + dt.timedelta(days=k)
        slate = tonight(conn, sid, d, teams, rec)
        _w(site / f"tonight/{d.isoformat()}.json", slate)
        for g in slate["games"]:
            gd = game_detail(conn, sid, g, teams, rec, div_ctx, players, gone)
            if gd:
                _w(site / f"game/{g['id']}.json", gd)
                n_detail += 1
    files.append("tonight/<date>.json (today-3 .. today+7)")
    files.append(f"game/<id>.json ({n_detail} matchups)")

    # ---- result archive: every other finished game this season (compact) ------------
    window_ids = set()
    for k in range(-3, 8):
        d = (today + dt.timedelta(days=k)).isoformat()
        window_ids |= {r[0] for r in conn.execute("SELECT game_id FROM games WHERE date=?", (d,))}
    n_arch = 0
    for g in conn.execute("SELECT * FROM games WHERE season_id=? AND status='final'", (sid,)).fetchall():
        if g["game_id"] in window_ids:
            continue
        gd = game_archive(conn, g, teams, rec)
        if gd:
            _w(site / f"game/{g['game_id']}.json", gd)
            n_arch += 1
    files.append(f"game/<id>.json ({n_arch} archived results)")
    files += excitement_archive(conn, site, sid, teams)
    return files


def excitement_archive(conn, site: Path, sid: int, teams: dict) -> list[str]:
    """excitement/{div}.json: every final this season with an Excitement score, for the
    archive page (best games, and how well the pregame Watch Score picked them). A game
    appears in each division one of its teams plays in."""
    ws = {r[0]: r[1] for r in conn.execute(
        "SELECT w.game_id, w.score FROM watch_scores w JOIN games g ON g.game_id=w.game_id "
        "WHERE g.season_id=?", (sid,))}
    by_div = collections.defaultdict(list)
    for g in conn.execute("SELECT game_id, date, home_id, away_id, home_score, away_score, num_ot, "
                          "neutral, is_conference FROM games WHERE season_id=? AND status='final' "
                          "ORDER BY date, game_id", (sid,)):
        e = EXC.get(g["game_id"])
        if not e:
            continue
        def side(tid, pts):
            tm = teams.get(tid, {})
            return {"slug": tm.get("slug"), "name": tm.get("name"), "div": tm.get("division"),
                    "conf": tm.get("conf_id"), "conf_short": tm.get("conf_short"), "pts": pts}
        row = {"id": g["game_id"], "date": g["date"], "ot": g["num_ot"] or 0,
               "neutral": g["neutral"], "conf_game": g["is_conference"],
               "away": side(g["away_id"], g["away_score"]), "home": side(g["home_id"], g["home_score"]),
               "exc": e["excitement"], "drama": e["drama"], "style": e["style"],
               "q": e["q"], "stakes": e["stakes"], "fc": e["forecast"],
               "lc": e["lead_changes"], "run": e["max_run"], "watch": ws.get(g["game_id"])}
        for dv in {row["home"]["div"], row["away"]["div"]} & {"d1", "d2", "d3"}:
            by_div[dv].append(row)
    for dv in ("d1", "d2", "d3"):
        _w(site / f"excitement/{dv}.json", {"season": sid, "asof": config.today_et().isoformat(),
                                             "games": by_div.get(dv, [])})
    ref = excitement.Reference(conn)
    if ref.n:
        _w(site / "excitement/live.json", excitement.live_reference(ref))
    return ["excitement/{div}.json (" + ", ".join(f"{d} {len(v)}" for d, v in sorted(by_div.items())) + ")"]


SHOOT_HB = {"rim_pct": True, "mid_pct": True, "three_pct": True, "trans_efg": True,
            "rim_share": None, "mid_share": None, "three_share": None, "trans_share": None}


def division_shooting(all_rows: dict, members) -> dict:
    """Team shooting rows for one division, each value as [value, rank, percentile]; defense
    percentiles favour allowing less (lower FG%)."""
    rows = {t: all_rows[t] for t in members if t in all_rows and all_rows[t]["g"]}
    out = {t: {"g": r["g"], "off": {}, "def": {}} for t, r in rows.items()}
    for side in ("off", "def"):
        for k, hb in SHOOT_HB.items():
            vals = {t: r[side].get(k) for t, r in rows.items()}
            rk = rank_pct(vals, hb if side == "off" else (None if hb is None else not hb)) \
                if hb is not None else {}
            for t, v in vals.items():
                x = rk.get(t)
                out[t][side][k] = [r1(v), x[0] if x else None, x[1] if x else None]
    return out


def team_json(conn, site, sid, div, t, teams, rec, conf_rec, cur, frow, ft, fr, plist, ppct,
              today, usage_ref=None, shoot=None, proj=None, gone=None):
    tm = teams[t]
    v = cur[t]
    sched = []
    for g in conn.execute(
            """SELECT g.*, p.home_pts, p.away_pts, p.home_win_prob, w.score watch,
                      w.components wcomp, w.tags wtags, q.ok_for_ratings
               FROM games g LEFT JOIN predictions p ON p.game_id=g.game_id AND p.model_version=?
               LEFT JOIN watch_scores w ON w.game_id=g.game_id
               LEFT JOIN game_quality q ON q.game_id=g.game_id
               WHERE g.season_id=? AND (g.home_id=? OR g.away_id=?)
                 AND g.status NOT IN ('missing') ORDER BY g.date, g.tipoff_utc""",
            (MODEL_VERSION, sid, t, t)):
        home = g["home_id"] == t
        opp = g["away_id"] if home else g["home_id"]
        o = teams.get(opp, {})
        orow = cur.get(opp)
        pm = None if g["home_pts"] is None else (g["home_pts"] - g["away_pts"]) * (1 if home else -1)
        am = None if g["home_score"] is None or g["status"] != "final" else \
            (g["home_score"] - g["away_score"]) * (1 if home else -1)
        ty = TOURNEY.get(g["game_id"], {})
        sched.append({
            "id": g["game_id"], "date": g["date"], "tip": g["tipoff_utc"], "status": g["status"],
            "nid": g["source_game_id"] if g["source"] == "ncaa" else None, "home": home,   # for live scores
            "site": "N" if g["neutral"] else ("H" if home else "A"),
            "opp": {"slug": o.get("slug"), "name": o.get("name"), "div": o.get("division"),
                    "rk": orow["rank_em"] if orow else None,
                    "seed": ty.get("away" if home else "home")},
            "seed": ty.get("home" if home else "away"), "tourney": ty.get("label"),
            "pts": g["home_score"] if home else g["away_score"],
            "opp_pts": g["away_score"] if home else g["home_score"],
            "pred_margin": r1(pm), "margin": am,
            "win_prob": r3(None if g["home_win_prob"] is None else
                           (g["home_win_prob"] if home else 1 - g["home_win_prob"])),
            "conf_game": g["is_conference"], "crossover": g["crossover"], "tv": g["broadcast"],
            "watch": g["watch"], "ok": g["ok_for_ratings"],
            "excitement": EXC.get(g["game_id"]),
        })
    # game-level four factors for finals
    gf = {}
    for r in conn.execute(
            """SELECT b.game_id, b.fgm, b.fga, b.tpm, b.ftm, b.oreb, b.tov, b.poss,
                      o.fgm ofgm, o.fga ofga, o.tpm otpm, o.ftm oftm, o.oreb ooreb, o.dreb odreb,
                      b.dreb, o.tov otov, o.poss oposs
               FROM team_game_box b JOIN team_game_box o ON o.game_id=b.game_id AND o.team_id=b.opp_id
               JOIN games g ON g.game_id=b.game_id WHERE g.season_id=? AND b.team_id=?""", (sid, t)):
        def pct(a, b):
            return r1(100 * a / b) if b else None
        gf[r["game_id"]] = {
            "off": {"efg": pct(r["fgm"] + 0.5 * r["tpm"], r["fga"]), "tov": pct(r["tov"], r["poss"]),
                    "orb": pct(r["oreb"], r["oreb"] + r["odreb"]), "ftr": pct(r["ftm"], r["fga"])},
            "def": {"efg": pct(r["ofgm"] + 0.5 * r["otpm"], r["ofga"]), "tov": pct(r["otov"], r["oposs"]),
                    "orb": pct(r["ooreb"], r["ooreb"] + r["dreb"]), "ftr": pct(r["oftm"], r["ofga"])}}
    for s in sched:
        s["factors"] = gf.get(s["id"])

    pl = []
    for p in plist:
        row = {"name": p["name"], "cls": p["class"], "pos": p["position"], "no": p["jersey"],
               "ht": p["height"], "g": p["g"], "gs": p["gs"], "min": r1(p["min"])}
        for k in ("min_pct", "ortg", "usg", "shots", "floor", "efg", "ts", "orb_pct", "drb_pct",
                  "ast_pct", "tov_pct", "blk_pct", "stl_pct", "fc40", "ftr", "ft_pct", "twop_pct",
                  "tp_pct", "tpar", "rim_pct", "mid_pct", "rim_share", "mid_share", "fd40",
                  "on_ortg", "on_drtg", "on_net", "bpm", "obpm", "dbpm"):
            pc = ppct.get(k, {}).get(p["player_id"])
            row[k] = [r1(p.get(k)), pc[1] if pc else None]
        for k in ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "stl",
                  "blk", "tov", "pf", "rim_a", "rim_m", "jumper_a", "jumper_m", "three_a",
                  "three_m", "on_poss",
                  "off_poss", "g_pbp"):
            row[k] = p[k]
        row["onoff_split"] = None if p.get("on_ortg") is None or p.get("off_ortg") is None else \
            [r1(p["on_ortg"]), r1(p["on_drtg"]), r1(p["off_ortg"]), r1(p["off_drtg"])]
        pl.append(row)

    _w(site / f"teams/{tm['slug']}.json", {
        "season": sid, "asof": v["date"], "model_version": MODEL_VERSION, "beta": True,
        "team": {"id": t, "slug": tm["slug"], "name": tm["name"], "div": div,
                 "full_name": tm["full_name"] or tm["name"], "nickname": tm["nickname"],
                 "conf": tm["conf_id"], "conf_name": tm["conf_full"], "conf_short": tm["conf_short"],
                 "town": tm["town"], "color": tm["color"],
                 "logo": LOGO.format(slug=tm["slug"])},
        "record": {"w": rec[t][0], "l": rec[t][1], "cw": conf_rec[t][0], "cl": conf_rec[t][1]},
        "ratings": {"rk": v["rank_em"], "em": r1(v["adj_em"]), "o": r1(v["adj_o"]),
                    "o_rk": v["rank_o"], "d": r1(v["adj_d"]), "d_rk": v["rank_d"],
                    "t": r1(v["adj_t"]), "t_rk": v["rank_t"], "se": r1(v["se_em"]),
                    "rk_lo": v["rank_lo"], "rk_hi": v["rank_hi"], "g": v["games"],
                    "luck": r3(v["luck"]), "sos": r1(v["sos"]), "ncsos": r1(v["ncsos"]),
                    "n_teams": len(cur)},
        "trend": [[r["date"], r1(r["adj_em"]), r["rank_em"]] for r in conn.execute(
            "SELECT date, adj_em, rank_em FROM ratings_daily WHERE team_id=? AND model_version=? "
            "AND date IN (SELECT date FROM model_meta WHERE season_id=? AND division=?) "
            "ORDER BY date", (t, MODEL_VERSION, sid, div))],
        "factors": frow,
        "contrib": {k: r1(x) for k, x in (ft or {}).get("contrib", {}).items()},
        "weights": fr["weights"],
        "schedule": sched,
        "players": pl,
        "absences": gone,
        "usage_ref": usage_ref,
        "shooting": shoot,
        "projection": proj,
    })


_SCHOOL_TIPS = {}


def school_tips(conn) -> set:
    """Game ids whose tip time comes from the home team's own schedule page (pipeline/tips.py)."""
    key = id(conn)
    if key not in _SCHOOL_TIPS:
        try:
            _SCHOOL_TIPS[key] = {r[0] for r in conn.execute(
                "SELECT game_id FROM tip_checks WHERE differs=1")}
        except sqlite3.OperationalError:
            _SCHOOL_TIPS[key] = set()
    return _SCHOOL_TIPS[key]


def tonight(conn, sid, d: dt.date, teams, rec) -> dict:
    games = []
    for g in conn.execute(
            """SELECT g.*, w.score, w.components, w.tags, p.home_pts, p.away_pts, p.home_win_prob,
                      p.poss, rh.rank_em h_rk, ra.rank_em a_rk
               FROM games g LEFT JOIN watch_scores w ON w.game_id=g.game_id
               LEFT JOIN predictions p ON p.game_id=g.game_id AND p.model_version=?
               LEFT JOIN ratings_daily rh ON rh.team_id=g.home_id AND rh.model_version=?
                 AND rh.date=p.ratings_date
               LEFT JOIN ratings_daily ra ON ra.team_id=g.away_id AND ra.model_version=?
                 AND ra.date=p.ratings_date
               WHERE g.date=? AND g.status NOT IN ('missing','canceled')""",
            (MODEL_VERSION, MODEL_VERSION, MODEL_VERSION, d.isoformat())):
        h, a = teams.get(g["home_id"], {}), teams.get(g["away_id"], {})
        ty = TOURNEY.get(g["game_id"], {})

        def side(tm, tid, pts, rk, pred, seed):
            return {"slug": tm.get("slug"), "seed": seed, "name": tm.get("name"), "div": tm.get("division"),
                    "conf": tm.get("conf_id"), "conf_short": tm.get("conf_short"),
                    "conf_name": tm.get("conf_full"), "conf_mid": tm.get("conf_mid"),
                    "region": tm.get("region"),
                    "town": tm.get("town"), "w": rec[tid][0], "l": rec[tid][1], "rk": rk,
                    "pts": pts, "pred": r1(pred)}
        games.append({
            "id": g["game_id"], "nid": g["source_game_id"] if g["source"] == "ncaa" else None,
            "tip": g["tipoff_utc"], "status": g["status"],
            "tip_src": "school" if g["game_id"] in school_tips(conn) else None,
            "neutral": g["neutral"], "tv": g["broadcast"],
            "stream": None if g["status"] == "final" else stream_for(
                {"slug": h.get("slug"), "conf_id": h.get("conf_id"), "division": h.get("division")},
                g["broadcast"], g["neutral"], ty.get("label")),
            "conf_game": g["is_conference"], "crossover": g["crossover"], "type": g["game_type"], "tourney": ty.get("label"), "venue": g["venue"],
            "home": side(h, g["home_id"], g["home_score"], g["h_rk"], g["home_pts"], ty.get("home")),
            "away": side(a, g["away_id"], g["away_score"], g["a_rk"], g["away_pts"], ty.get("away")),
            "home_win_prob": r3(g["home_win_prob"]), "poss": r1(g["poss"]),
            "watch": g["score"], "components": json.loads(g["components"]) if g["components"] else None,
            "tags": json.loads(g["tags"]) if g["tags"] else [],
            "excitement": EXC.get(g["game_id"]),
            "box": GBOX.get(g["game_id"]) if g["status"] == "final" else None,
        })
    games.sort(key=lambda x: (x["watch"] is None, -(x["watch"] or 0), x["tip"] or ""))
    return {"date": d.isoformat(), "model_version": MODEL_VERSION, "beta": True, "games": games}


def usage_line(plist: list[dict]) -> dict | None:
    """Minutes-weighted least-squares line of ORtg on Usg% among qualified division players:
    the typical efficiency at each usage level, as a reference for team charts."""
    if len(plist) < 20:
        return None
    w = [p["min"] for p in plist]
    x = [p["usg"] for p in plist]
    y = [p["ortg"] for p in plist]
    sw = sum(w)
    mx = sum(wi * xi for wi, xi in zip(w, x)) / sw
    my = sum(wi * yi for wi, yi in zip(w, y)) / sw
    sxx = sum(wi * (xi - mx) ** 2 for wi, xi in zip(w, x))
    sxy = sum(wi * (xi - mx) * (yi - my) for wi, xi, yi in zip(w, x, y))
    slope = sxy / sxx if sxx else 0.0
    return {"slope": round(slope, 3), "intercept": round(my - slope * mx, 2), "n": len(plist)}


def key_players(plist: list[dict], n: int = 6) -> list[dict]:
    out = []
    for p in plist[:n]:
        g = p["g"] or 1
        out.append({"name": p["name"], "cls": p["class"], "pos": p["position"], "no": p["jersey"],
                    "min": r1(p["min"] / g), "pts": r1(p["pts"] / g),
                    "reb": r1((p["oreb"] + p["dreb"]) / g), "ast": r1(p["ast"] / g),
                    "ortg": r1(p["ortg"]), "usg": r1(p["usg"]), "ts": r1(p["ts"]),
                    "bpm": r1(p.get("bpm")), "obpm": r1(p.get("obpm")), "dbpm": r1(p.get("dbpm")),
                    "min_pct": r1(p["min_pct"])})
    return out


MATCH_ROWS = [("eff", "Efficiency"), ("efg", "eFG%"), ("tov", "TOV%"), ("orb", "ORB%"),
              ("ftr", "FTr"), ("tpar", "3PAr")]
GOOD = {"eff": True, "efg": True, "tov": False, "orb": True, "ftr": True, "tpar": None}


def game_detail(conn, sid, g, teams, rec, div_ctx, players, gone) -> dict | None:
    """Matchup view data: each offense against the other defense, factor by factor, with a
    projected value for this game (division average + offense effect + defense effect)."""
    h, a = g["home"], g["away"]
    hid = next((t for t, v in teams.items() if v["slug"] == h["slug"]), None)
    aid = next((t for t, v in teams.items() if v["slug"] == a["slug"]), None)
    if hid is None or aid is None:
        return None
    same_div = h["div"] == a["div"] and h["div"] in div_ctx
    ctx = div_ctx.get(h["div"]) if same_div else None

    def side(tid, s):
        tm = teams[tid]
        out = {"slug": tm["slug"], "name": tm["name"], "div": tm["division"],
               "full_name": tm["full_name"] or tm["name"], "nickname": tm["nickname"],
               "conf": tm["conf_id"], "conf_short": tm["conf_short"], "conf_name": tm["conf_full"],
               "town": tm["town"], "w": rec[tid][0], "l": rec[tid][1],
               "players": key_players(players.get(tid, []))}
        if g["status"] != "final" and gone.get(tid):
            out["absences"] = gone[tid]
        if ctx and tid in ctx["cur"]:
            v = ctx["cur"][tid]
            out["ratings"] = {"rk": v["rank_em"], "em": r1(v["adj_em"]), "o": r1(v["adj_o"]),
                              "o_rk": v["rank_o"], "d": r1(v["adj_d"]), "d_rk": v["rank_d"],
                              "t": r1(v["adj_t"]), "t_rk": v["rank_t"], "n": len(ctx["cur"])}
        return out

    out = {"id": g["id"], "nid": g["nid"], "date": None, "tip": g["tip"], "tip_src": g.get("tip_src"),
           "status": g["status"], "tv": g["tv"], "stream": g.get("stream"),
           "venue": g["venue"], "neutral": g["neutral"], "conf_game": g["conf_game"],
           "crossover": g["crossover"], "home_win_prob": g["home_win_prob"], "poss": g["poss"],
           "tourney": g.get("tourney"),
           "watch": g["watch"], "components": g["components"], "tags": g["tags"],
           "excitement": g.get("excitement"),
           "home": {**side(hid, h), "seed": h.get("seed"), "pts": h["pts"], "pred": h["pred"]},
           "away": {**side(aid, a), "seed": a.get("seed"), "pts": a["pts"], "pred": a["pred"]}}
    row = conn.execute("SELECT date FROM games WHERE game_id=?", (g["id"],)).fetchone()
    out["date"] = row[0] if row else None

    if ctx and ctx["frow"].get(hid) and ctx["frow"].get(aid):
        avg = ctx["fr"]["avg"]
        poss = g["poss"]
        blocks = []
        for off_id, def_id, off_key in ((aid, hid, "away"), (hid, aid, "home")):
            fo, fd = ctx["frow"][off_id], ctx["frow"][def_id]
            pred_pts = out[off_key]["pred"]
            rows = []
            for k, label in MATCH_ROWS:
                o = fo["adjusted"]["off"].get(k) or [None, None, None]
                dv = fd["adjusted"]["def"].get(k) or [None, None, None]
                if k == "eff":
                    proj = r1(100 * pred_pts / poss) if pred_pts and poss else None
                elif k == "tpar":
                    ao = ctx["ft"][off_id]["adjusted"]["off"].get("tpar")
                    ad = ctx["ft"][def_id]["adjusted"]["def"].get("tpar")
                    base = avg.get("tpar")
                    proj = r1(ao + ad - base) if None not in (ao, ad, base) else None
                    o = [r1(ao), None, None]
                    dv = [r1(ad), None, None]
                else:
                    base = avg.get(k)
                    proj = r1(o[0] + dv[0] - base) if None not in (o[0], dv[0], base) else None
                # edge: which side ranks better in this matchup (percentiles are "good" scaled)
                gap = None if o[2] is None or dv[2] is None else round(o[2] - dv[2], 1)
                rows.append({"k": k, "label": label, "off": o, "def": dv, "proj": proj,
                             "avg": r1(avg.get(k)) if k != "eff" else r1(ctx["meta"]["mu"]),
                             "gap": gap})
            tempo = [fo.get("extra", {}).get("tempo"), fd.get("extra", {}).get("tempo")]
            watch = max((r for r in rows if r["gap"] is not None and r["k"] != "eff"),
                        key=lambda r: abs(r["gap"]), default=None)
            blocks.append({"off": off_key, "def": "home" if off_key == "away" else "away",
                           "rows": rows, "tempo": tempo,
                           "matchup_to_watch": watch["k"] if watch else None})
        out["blocks"] = blocks

    if g["status"] == "final":
        box = {}
        for r in conn.execute("SELECT * FROM team_game_box WHERE game_id=?", (g["id"],)):
            box[r["team_id"]] = {k: r[k] for k in r.keys() if k not in ("game_id", "opp_id")}
        def act(tid, oid):
            b, o = box.get(tid), box.get(oid)
            if not b or not o:
                return None
            def pc(x, y):
                return r1(100 * x / y) if y else None
            poss = ((b["poss"] or 0) + (o["poss"] or 0)) / 2
            return {"eff": pc(b["pts"], poss), "efg": pc(b["fgm"] + 0.5 * b["tpm"], b["fga"]),
                    "tov": pc(b["tov"], b["poss"]), "orb": pc(b["oreb"], b["oreb"] + o["dreb"]),
                    "ftr": pc(b["ftm"], b["fga"]), "tpar": pc(b["tpa"], b["fga"]),
                    "box": b, "poss": r1(poss)}
        out["home"]["actual"] = act(hid, aid)
        out["away"]["actual"] = act(aid, hid)
        out["home"]["box"] = game_box(conn, g["id"], hid, aid)
        out["away"]["box"] = game_box(conn, g["id"], aid, hid)
        out["home"]["zones"] = game_zones(conn, g["id"], hid)
        out["away"]["zones"] = game_zones(conn, g["id"], aid)
    return out


BOX_STATS = ("fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov",
             "pf", "pts")


def game_zones(conn, game_id: int, tid: int) -> dict | None:
    """Shot zones for one team in one game, from play-by-play that reconciles to the box."""
    try:
        r = conn.execute(
            """SELECT t.* FROM pbp_team_game t JOIN pbp_game g USING (game_id)
               WHERE t.game_id=? AND t.team_id=? AND g.reconciled=1""", (game_id, tid)).fetchone()
    except sqlite3.OperationalError:
        return None
    if not r:
        return None
    return {k: r[k] for k in ("rim_a", "rim_m", "jumper_a", "jumper_m", "three_a", "three_m",
                              "unknown_a", "trans_a", "trans_m", "trans_pts")}


def game_box(conn, game_id: int, tid: int, oid: int) -> list[dict]:
    """One team's player box score for a game, with game-level advanced stats computed from
    that game's team and opponent totals (same formulas as the season numbers)."""
    from .players import CLASS_ABBR, class_abbr, oliver
    tb = conn.execute("SELECT * FROM team_game_box WHERE game_id=? AND team_id=?",
                      (game_id, tid)).fetchone()
    ob = conn.execute("SELECT * FROM team_game_box WHERE game_id=? AND team_id=?",
                      (game_id, oid)).fetchone()
    if not tb or not ob:
        return []
    team = {k: tb[k] or 0 for k in BOX_STATS}
    opp = {k: ob[k] or 0 for k in BOX_STATS}
    team["min"] = 5 * (tb["minutes"] or 40)
    team["poss"], opp["poss"] = tb["poss"] or 0, ob["poss"] or 0
    rows = []
    for r in conn.execute(
            """SELECT pg.*, p.name, ps.jersey, ps.class, ps.position FROM player_game_box pg
               JOIN players p ON p.player_id = pg.player_id
               JOIN games g ON g.game_id = pg.game_id
               LEFT JOIN player_seasons ps ON ps.player_id = pg.player_id
                 AND ps.team_id = pg.team_id AND ps.season_id = g.season_id
               WHERE pg.game_id=? AND pg.team_id=?
               ORDER BY pg.starter DESC, COALESCE(pg.minutes, 0) DESC""", (game_id, tid)):
        p = {k: r[k] or 0 for k in BOX_STATS}
        p["min"] = r["minutes"] or 0
        ortg, _ = oliver(p, team, opp) if p["min"] and (p["fga"] or p["fta"] or p["tov"]) else (None, None)
        share = p["min"] / (team["min"] / 5) if team["min"] else 0
        usg_den = team["fga"] + 0.475 * team["fta"] + team["tov"]
        rows.append({
            "name": r["name"], "no": r["jersey"], "cls": class_abbr(r["class"]),
            "pos": r["position"], "starter": bool(r["starter"]),
            "min": r1(r["minutes"]), **{k: r[k] for k in BOX_STATS},
            "efg": r1(100 * (p["fgm"] + 0.5 * p["tpm"]) / p["fga"]) if p["fga"] else None,
            "ts": r1(100 * p["pts"] / (2 * (p["fga"] + 0.44 * p["fta"]))) if (p["fga"] or p["fta"]) else None,
            "usg": r1(100 * (p["fga"] + 0.475 * p["fta"] + p["tov"]) / (share * usg_den))
            if share and usg_den else None,
            "ortg": r1(ortg),
        })
    return rows


def game_archive(conn, g, teams, rec) -> dict | None:
    """Compact result page for a finished game outside the Tonight window: result, team
    totals and box scores, plus the frozen pregame prediction and each team's rating as of
    that prediction's date (opponent-adjusted factors aren't stored by date, so no factor
    blocks here)."""
    hid, aid = g["home_id"], g["away_id"]
    if hid not in teams or aid not in teams:
        return None
    pred = conn.execute("SELECT * FROM predictions WHERE game_id=? AND model_version=?",
                        (g["game_id"], MODEL_VERSION)).fetchone()
    ws = conn.execute("SELECT score, components FROM watch_scores WHERE game_id=?",
                      (g["game_id"],)).fetchone()

    def rating(tid):
        if not pred or not pred["ratings_date"]:
            return None
        r = conn.execute("SELECT rank_em, adj_em, adj_o, adj_d, adj_t FROM ratings_daily WHERE "
                         "team_id=? AND date=? AND model_version=?",
                         (tid, pred["ratings_date"], MODEL_VERSION)).fetchone()
        return None if not r else {"rk": r["rank_em"], "em": r1(r["adj_em"]), "o": r1(r["adj_o"]),
                                   "d": r1(r["adj_d"]), "t": r1(r["adj_t"])}

    box = {r["team_id"]: {k: r[k] for k in r.keys() if k not in ("game_id", "opp_id")}
           for r in conn.execute("SELECT * FROM team_game_box WHERE game_id=?", (g["game_id"],))}

    def actual(tid, oid):
        b, o = box.get(tid), box.get(oid)
        if not b or not o:
            return None
        def pc(x, y):
            return r1(100 * x / y) if y else None
        poss = ((b["poss"] or 0) + (o["poss"] or 0)) / 2
        return {"eff": pc(b["pts"], poss), "efg": pc(b["fgm"] + 0.5 * b["tpm"], b["fga"]),
                "tov": pc(b["tov"], b["poss"]), "orb": pc(b["oreb"], b["oreb"] + o["dreb"]),
                "ftr": pc(b["ftm"], b["fga"]), "tpar": pc(b["tpa"], b["fga"]), "box": b,
                "poss": r1(poss)}

    ty = TOURNEY.get(g["game_id"], {})

    def side(tid, oid, pts, pred_pts):
        tm = teams[tid]
        return {"slug": tm["slug"], "seed": ty.get("home" if tid == hid else "away"), "name": tm["name"], "div": tm["division"],
                "full_name": tm["full_name"] or tm["name"], "nickname": tm["nickname"],
                "conf": tm["conf_id"], "conf_short": tm["conf_short"], "conf_name": tm["conf_full"],
                "town": tm["town"], "w": rec[tid][0], "l": rec[tid][1], "pts": pts,
                "pred": r1(pred_pts), "pregame_rating": rating(tid),
                "actual": actual(tid, oid), "box": game_box(conn, g["game_id"], tid, oid),
                "zones": game_zones(conn, g["game_id"], tid)}

    return {"id": g["game_id"], "archived": True, "date": g["date"], "tip": g["tipoff_utc"],
            "status": "final", "tv": g["broadcast"], "venue": g["venue"], "neutral": g["neutral"],
            "conf_game": g["is_conference"], "crossover": g["crossover"], "tourney": ty.get("label"),
            "home_win_prob": r3(pred["home_win_prob"]) if pred else None,
            "poss": r1(pred["poss"]) if pred else None, "ratings_date": pred["ratings_date"] if pred else None,
            "watch": ws["score"] if ws else None,
            "components": json.loads(ws["components"]) if ws and ws["components"] else None,
            "excitement": EXC.get(g["game_id"]),
            "home": side(hid, aid, g["home_score"], pred["home_pts"] if pred else None),
            "away": side(aid, hid, g["away_score"], pred["away_pts"] if pred else None)}
