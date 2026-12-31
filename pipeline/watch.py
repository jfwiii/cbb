"""Watch Score and style tags (DESIGN.md, "Watch Score").

    W = 100 * (0.35 * C * Q^1.5 + 0.35 * X + 0.30 * S)

C: closeness, 1 - 2|p - 0.5| from the pregame win probability.
Q: quality, geometric mean of the two teams' AdjEM percentiles within the division.
X: style. 80% expected style: how fast and high-scoring the game should be, from each team's
   average realized Style (pipeline/excitement.py) in its games so far this season (early on,
   mostly last season's), plus the predicted possessions and total points; mapped to 0-1 with
   a normal curve. 20% style contrast: the largest |z| among the matchup's style stats (0 at 1
   sd, 1 at 3 sd), plus 0.15 for a strength-vs-strength pairing or a tempo tug-of-war.
   Tuning pass, December 2026 (fit on 2025-26, tested on 2026-27): the expected part
   predicts the game's realized Style at r 0.50; the old extremes-only X managed 0.06,
   scoring slow games as high as fast ones and leaning toward blowouts (mismatch tags
   averaged Drama in the low 30s). Mismatch tags still show but add nothing.
S: stakes. How far the result moves three chances, win against loss: a share of the conference
   regular-season title, an NCAA tournament bid, and a top seed (No. 4 or better in D1, No. 1 in
   the region in D2, the top 16 in D3). Each takes the larger swing of the two teams, and they
   add up; 50 points in all scores 1. The title comes from a Monte Carlo of the remaining
   conference schedule, the others from the full season simulation (season_sim.py, bids.py), so
   nonconference games and conference tournaments count too. Bids and top seeds joined on
   2026-12-30, when the full score went from 25 points to 50 to stay as rare as it was.

Only games between two teams in the same division get a score; no team is boosted.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import sqlite3

import numpy as np

from . import config, excitement, season_sim
from .names import conf_region
from .ratings import MODEL_VERSION, load_fit, predict

W_CQ, W_X, W_S, GAMMA = 0.35, 0.35, 0.30, 1.5
PAIRING_BONUS = 0.15
EXTREME_SHARE = 0.20     # share of X from style contrast; the rest is expected style
# Expected realized style_raw = a*poss + b*total + c*(home team avg + away team avg) + d
XS_COEF = (0.0154, 0.0040, 0.5946, -1.7287)
XS_MU, XS_SD = -0.0232, 0.2926   # its mean and sd over 2025-26 games
XS_PRIOR_GAMES = 4       # last season's average counts as this many games...
XS_PRIOR_KEEP = 0.6      # ...after regressing it 40% toward average
S_FULL_SWING = 0.50      # swings in title, bid and top-seed chances adding to 50 points score S = 1
BACKFILL_SIMS = 4000
SIMS = 4000
FACTOR_NAME = {"efg": "shooting", "tov": "turnovers", "orb": "the glass", "ftr": "the line"}
# What "top 10%" means on each side of a factor, for tag descriptions
OFF_PHRASE = {"efg": "shooting", "tov": "ball security", "orb": "offensive rebounding",
              "ftr": "getting to the line"}
DEF_PHRASE = {"efg": "shot defense", "tov": "forcing turnovers", "orb": "defensive rebounding",
              "ftr": "defending without fouling"}
WEAK_DEF = {"efg": "shot defense", "orb": "defensive rebounding", "ftr": "fouling"}


def _pct(values: dict, higher_better=True) -> dict:
    """Percentile in [0, 1] (1 = best) within the given population."""
    items = sorted(values.items(), key=lambda kv: kv[1], reverse=not higher_better)
    n = len(items)
    return {k: (i / (n - 1) if n > 1 else 0.5) for i, (k, _) in enumerate(items)}


def _z(values: dict) -> dict:
    a = np.array(list(values.values()))
    mu, sd = a.mean(), a.std() or 1.0
    return {k: (v - mu) / sd for k, v in values.items()}


def style_profiles(fit: dict, fac: dict) -> dict:
    """Per-team style percentiles (goodness, 1 = best) and z-scores used by X and tags."""
    teams = [t for t in fit["teams"] if t in fac and fac[t]["adjusted"]["off"]]
    if len(teams) < 10:
        return {}
    get = lambda side, f: {t: fac[t]["adjusted"][side][f] for t in teams}  # noqa: E731
    raw = {
        "tempo": {t: fit["teams"][t]["adj_t"] for t in teams},
        "adj_d": {t: fit["teams"][t]["adj_d"] for t in teams},
        "off_efg": get("off", "efg"), "def_efg": get("def", "efg"),
        "off_tov": get("off", "tov"), "def_tov": get("def", "tov"),
        "off_orb": get("off", "orb"), "def_orb": get("def", "orb"),
        "off_ftr": get("off", "ftr"), "def_ftr": get("def", "ftr"),
        "tpar": get("off", "tpar"),
    }
    good = {  # goodness percentiles
        "off_efg": _pct(raw["off_efg"]), "def_efg": _pct(raw["def_efg"], False),
        "off_tov": _pct(raw["off_tov"], False), "def_tov": _pct(raw["def_tov"]),
        "off_orb": _pct(raw["off_orb"]), "def_orb": _pct(raw["def_orb"], False),
        "off_ftr": _pct(raw["off_ftr"]), "def_ftr": _pct(raw["def_ftr"], False),
        "tempo": _pct(raw["tempo"]),   # "top" = fastest
    }
    zs = {k: _z(raw[k]) for k in ("tempo", "off_efg", "def_efg", "def_tov", "off_orb", "tpar",
                                  "adj_d")}
    em_pct = _pct({t: fit["teams"][t]["adj_em"] for t in fit["teams"]})
    return {"good": good, "z": zs, "em_pct": em_pct}


def tags_for(a: int, b: int, prof: dict, names: dict) -> tuple[list[dict], bool]:
    """Style tags for a matchup. A pairing that runs both ways (each offense against the
    other's defense) becomes one tag with both=True; every tag carries a plain description."""
    g = prof["good"]
    top = lambda k, t: g[k].get(t, 0.5) >= 0.9      # noqa: E731
    bot = lambda k, t: g[k].get(t, 0.5) <= 0.1      # noqa: E731
    na, nb = names.get(a, "Home"), names.get(b, "Away")
    tags = []
    both = lambda k, fn: fn(k, a) and fn(k, b)       # noqa: E731
    shared = [("tempo", top, "Track Meet", "tempo", "Both teams play fast (top 10% in tempo)"),
              ("tempo", bot, "Rock Fight", "tempo", "Both teams play slow (bottom 10% in tempo)"),
              ("off_efg", top, "Shooting Gallery", "shooting", "Both offenses shoot well (top 10% in eFG%)"),
              ("off_orb", top, "Glass War", "the glass", "Both crash the offensive glass (top 10% in ORB%)"),
              ("def_tov", top, "Turnover Chaos", "turnovers", "Both defenses force turnovers (top 10%)")]
    for k, fn, name, factor, detail in shared:
        if both(k, fn):
            tags.append({"kind": "shared", "name": name, "factor": factor, "detail": detail})

    pairing = False
    directional = []    # (key, kind, name, factor, offense team, detail)
    for o, d in ((a, b), (b, a)):
        no, nd = names.get(o), names.get(d)
        for f in ("efg", "tov", "orb", "ftr"):
            if top("off_" + f, o) and top("def_" + f, d):
                directional.append((("strength", f), "strength",
                                    f"Unstoppable vs. Immovable: {FACTOR_NAME[f]}", FACTOR_NAME[f], o,
                                    f"{no}'s {OFF_PHRASE[f]} vs. {nd}'s {DEF_PHRASE[f]} (both top 10%)"))
        for f, label in (("efg", "Open Season"), ("orb", "Second-Chance Feast"), ("ftr", "Parade to the Line")):
            if top("off_" + f, o) and bot("def_" + f, d):
                directional.append(((label,), "mismatch", label, FACTOR_NAME[f], o,
                                    f"{no}'s {OFF_PHRASE[f]} (top 10%) vs. {nd}'s {WEAK_DEF[f]} (bottom 10%)"))
        if bot("off_tov", o) and top("def_tov", d):
            directional.append((("Pickpocket Alert",), "mismatch", "Pickpocket Alert", "turnovers", o,
                                f"{no} turns it over a lot (bottom 10%) vs. {nd}'s pressure (top 10%)"))
    seen = {}
    for key, kind, name, factor, o, detail in directional:
        pairing = True
        if key in seen:
            t = seen[key]
            if o not in t["_off"]:
                t["both"] = True
                t["_off"].append(o)
                t["detail"] += f"; {detail}"
            continue
        t = {"kind": kind, "name": name, "factor": factor, "detail": detail, "both": False, "_off": [o]}
        seen[key] = t
        tags.append(t)
    if (top("tempo", a) and bot("tempo", b)) or (top("tempo", b) and bot("tempo", a)):
        fast, slow = (na, nb) if top("tempo", a) else (nb, na)
        tags.append({"kind": "mismatch", "name": "Tempo Tug-of-War", "factor": "tempo",
                     "detail": f"{fast} plays fast (top 10%), {slow} slow (bottom 10%)"})
        pairing = True
    for t in tags:
        t.pop("_off", None)
    return tags, pairing


def contrast_component(a: int, b: int, prof: dict, tags: list[dict]) -> float:
    """Style contrast: the most extreme style stat in the game, plus a bonus for a
    strength-vs-strength pairing or a tempo tug-of-war (not for mismatches)."""
    zmax = max((abs(z.get(t, 0.0)) for z in prof["z"].values() for t in (a, b)), default=0.0)
    x = min(1.0, max(0.0, (zmax - 1) / 2))
    contrast = any(t["kind"] == "strength" or t["name"] == "Tempo Tug-of-War" for t in tags)
    return min(1.0, x + (PAIRING_BONUS if contrast else 0.0))


class TeamStyle:
    """Each team's average realized Style (game-level style_raw, pipeline/excitement.py) in
    its games before a date, with last season's average as a prior."""

    def __init__(self, conn: sqlite3.Connection, sid: int):
        ref = excitement.Reference(conn)
        self.ok = ref.n > 0
        teams = {r[0]: (r[1], r[2], r[3]) for r in conn.execute(
            "SELECT game_id, home_id, away_id, date FROM games WHERE season_id IN (?, ?)",
            (sid, sid - 1))}
        self.games = collections.defaultdict(list)          # team -> [(date, style_raw)]
        prev = collections.defaultdict(list)
        for s, store in ((sid, None), (sid - 1, prev)):
            for gid, x in excitement._games(conn, "g.season_id=?", (s,)).items():
                h, a, d = teams[gid]
                v = ref.style_raw(x) if self.ok else 0.0
                for t in (h, a):
                    (store[t].append(v) if store is not None else self.games[t].append((d, v)))
        self.prior = {t: sum(v) / len(v) for t, v in prev.items() if v}

    def avg(self, team: int, before: str) -> float:
        v = [s for d, s in self.games.get(team, ()) if d < before]
        p = XS_PRIOR_KEEP * self.prior.get(team, 0.0)
        return (sum(v) + XS_PRIOR_GAMES * p) / (len(v) + XS_PRIOR_GAMES)


def expected_style(ts: TeamStyle, a: int, b: int, date: str, poss: float | None,
                   total: float | None) -> float:
    """Expected style on 0-1 (0.5 = an average game)."""
    if poss is None or total is None:
        return 0.5
    ca, cb, cc, cd = XS_COEF
    e = ca * poss + cb * total + cc * (ts.avg(a, date) + ts.avg(b, date)) + cd
    return 0.5 * (1 + math.erf((e - XS_MU) / XS_SD / math.sqrt(2)))


# --------------------------------------------------------------------------- #
# Stakes: conference regular-season title odds swing
# --------------------------------------------------------------------------- #
def title_stakes(conn, sid: int, div: str, fit: dict, horizon: set[int], rng,
                 asof: str | None = None) -> dict[int, float]:
    """{game_id: max over the two teams of |P(title | win) - P(title | loss)|} for upcoming
    conference games in `horizon`. With `asof` (a date), the standings and schedule are taken
    as they stood that morning: finals before it count, every game from it on is remaining."""
    members = collections.defaultdict(list)
    for r in conn.execute("SELECT team_id, conf_id FROM team_seasons WHERE season_id=? AND "
                          "division=? AND conf_id IS NOT NULL", (sid, div)):
        if "independent" not in r["conf_id"]:
            members[r["conf_id"]].append(r["team_id"])
    conf_of = {t: c for c, ts in members.items() for t in ts}
    wins = collections.Counter()
    remaining = collections.defaultdict(list)
    for g in conn.execute(
            """SELECT game_id, date, home_id, away_id, status, home_score, away_score,
                      COALESCE(neutral,0) neutral FROM games
               WHERE season_id=? AND is_conference=1 AND game_type<>'conf_tourney' AND status IN ('final','scheduled')""",
            (sid,)):
        done = g["status"] == "final" and (asof is None or g["date"] < asof)
        c = conf_of.get(g["home_id"])
        if c is None or conf_of.get(g["away_id"]) != c:
            continue
        if done:
            if g["home_score"] is None or g["away_score"] is None:
                continue
            wins[g["home_id" if g["home_score"] > g["away_score"] else "away_id"]] += 1
        else:
            remaining[c].append(g)
    played = collections.Counter()
    for c, games in remaining.items():
        for g in games:
            played[g["home_id"]] += 1
            played[g["away_id"]] += 1
    finals_per_team = collections.Counter()
    for g in conn.execute("SELECT home_id, away_id FROM games WHERE season_id=? AND "
                          "is_conference=1 AND game_type<>'conf_tourney' AND status='final' "
                          "AND date < ?", (sid, asof or "9999")):
        finals_per_team[g["home_id"]] += 1
        finals_per_team[g["away_id"]] += 1
    out = {}
    for c, games in remaining.items():
        if not any(g["game_id"] in horizon for g in games):
            continue
        teams = members[c]
        # Only trust the simulation once the known conference schedule is at least a full
        # round robin (otherwise one listed game looks like it decides the title).
        known = np.mean([played[t] + finals_per_team[t] for t in teams])
        if len(teams) < 3 or known < len(teams) - 1:
            continue
        ti = {t: i for i, t in enumerate(teams)}
        probs = []
        for g in games:
            p = predict(fit, g["home_id"], g["away_id"], bool(g["neutral"]), True)
            probs.append(p["home_win_prob"] if p else 0.5)
        probs = np.array(probs)
        home_wins = rng.random((SIMS, len(games))) < probs           # (S, G)
        W = np.tile(np.array([wins[t] for t in teams], dtype=float), (SIMS, 1))
        for j, g in enumerate(games):
            W[:, ti[g["home_id"]]] += home_wins[:, j]
            W[:, ti[g["away_id"]]] += ~home_wins[:, j]
        best = W.max(axis=1, keepdims=True)
        share = (W == best) / (W == best).sum(axis=1, keepdims=True)  # ties split the title
        for j, g in enumerate(games):
            if g["game_id"] not in horizon:
                continue
            hw = home_wins[:, j]
            if hw.all() or (~hw).all():
                continue
            deltas = []
            for t, won in ((g["home_id"], hw), (g["away_id"], ~hw)):
                i = ti[t]
                deltas.append(abs(share[won, i].mean() - share[~won, i].mean()))
            out[g["game_id"]] = max(deltas)
    return out


def bid_stakes(conn, sid: int, div: str, fit: dict, horizon: set[int], rates: dict,
               today: str, asof: str | None = None) -> dict[int, tuple[float, float]]:
    """{game_id: (swing in NCAA bid chances, in top-seed chances)} from the season simulation.
    With `asof`, the season is simulated as it stood that morning."""
    regions = {r[0]: conf_region(r[0]) for r in conn.execute(
        "SELECT DISTINCT conf_id FROM team_seasons WHERE season_id=? AND division=? AND conf_id IS NOT NULL", (sid, div))}
    out: dict = {}
    if asof:
        day = dt.date.fromisoformat(asof).isoformat()
        cols = [r[1] for r in conn.execute("PRAGMA main.table_info(games)")]
        hide = {"home_score": "NULL", "away_score": "NULL", "status": "CASE WHEN status='final' THEN 'scheduled' ELSE status END"}
        conn.execute("CREATE TEMP VIEW games AS SELECT " + ", ".join(
            f"CASE WHEN date>='{day}' THEN {hide[c]} ELSE {c} END AS {c}" if c in hide else c for c in cols) + " FROM main.games")
    try:
        season_sim.simulate(conn, sid, div, fit, asof or today, rates, np.random.default_rng(sid),
                            sims=BACKFILL_SIMS if asof else season_sim.SIMS, regions=regions, horizon=horizon, stakes=out)
    finally:
        if asof:
            conn.execute("DROP VIEW temp.games")
    return out


# --------------------------------------------------------------------------- #
def _slate(conn, sid: int, div: str, lo: str, hi: str) -> list:
    return conn.execute(
        """SELECT g.game_id, g.date, g.home_id, g.away_id, g.is_conference, p.home_win_prob,
                  p.poss, p.home_pts + p.away_pts total, p.ratings_date, g.status,
                  EXISTS(SELECT 1 FROM watch_scores w WHERE w.game_id=g.game_id) scored
           FROM games g
           JOIN team_seasons th ON th.team_id=g.home_id AND th.season_id=g.season_id
           JOIN team_seasons ta ON ta.team_id=g.away_id AND ta.season_id=g.season_id
           LEFT JOIN predictions p ON p.game_id=g.game_id AND p.model_version=?
           WHERE g.season_id=? AND th.division=? AND ta.division=? AND g.date BETWEEN ? AND ?
             AND g.status NOT IN ('missing','canceled')""",
        (MODEL_VERSION, sid, div, div, lo, hi)).fetchall()


def _score(conn, g, fit: dict, prof: dict, ts: TeamStyle, stakes: dict, names: dict,
           now: str, bids: dict | None = None) -> bool:
    """Score one game and store it. `prof` may lack style data (the first days of a season,
    before enough games for adjusted factors): then there are no tags and no contrast."""
    a, b = g["home_id"], g["away_id"]
    if a not in fit["teams"] or b not in fit["teams"] or g["home_win_prob"] is None:
        return False
    p = g["home_win_prob"]
    c = 1 - 2 * abs(p - 0.5)
    q = math.sqrt(prof["em_pct"].get(a, 0) * prof["em_pct"].get(b, 0))
    if prof.get("good"):
        tags, _ = tags_for(a, b, prof, names)
        x_con = contrast_component(a, b, prof, tags)
    else:
        tags, x_con = [], 0.0
    x_exp = expected_style(ts, a, b, g["date"], g["poss"], g["total"])
    x = (1 - EXTREME_SHARE) * x_exp + EXTREME_SHARE * x_con
    s_raw = stakes.get(g["game_id"], 0.0)
    bid, top = (bids or {}).get(g["game_id"], (0.0, 0.0))
    s = min(1.0, (s_raw + bid + top) / S_FULL_SWING)
    score = 100 * (W_CQ * c * q ** GAMMA + W_X * x + W_S * s)
    comps = {"close_good": round(c * q ** GAMMA, 3), "c": round(c, 3), "q": round(q, 3),
             "style": round(x, 3), "style_exp": round(x_exp, 3), "style_contrast": round(x_con, 3),
             "stakes": round(s, 3), "title_swing": round(s_raw, 3),
             "bid_swing": round(bid, 3), "top_swing": round(top, 3)}
    conn.execute("INSERT OR REPLACE INTO watch_scores (game_id, score, components, tags, "
                 "computed_at) VALUES (?,?,?,?,?)",
                 (g["game_id"], round(score, 1), json.dumps(comps), json.dumps(tags), now))
    return True


def _profile(fit: dict, fac: dict) -> dict:
    prof = style_profiles(fit, fac) if fac else {}
    return prof or {"em_pct": _pct({t: fit["teams"][t]["adj_em"] for t in fit["teams"]})}


def run(conn: sqlite3.Connection, sid: int, factor_result: dict, days_back: int = 3,
        days_ahead: int = 7, log=print) -> int:
    today = config.today_et()
    lo, hi = (today - dt.timedelta(days=days_back)).isoformat(), \
        (today + dt.timedelta(days=days_ahead)).isoformat()
    names = dict(conn.execute("SELECT team_id, name FROM teams").fetchall())
    rng = np.random.default_rng(20261128)
    ts = TeamStyle(conn, sid)
    rates = season_sim.crossover_rates(conn)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = 0
    for div in config.DIVISIONS:
        ds = conn.execute("SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=? "
                          "AND model_version=?", (sid, div, MODEL_VERSION)).fetchone()[0]
        if not ds or div not in factor_result:
            continue
        fit = load_fit(conn, sid, div, ds)
        prof = style_profiles(fit, factor_result[div]["teams"])
        if not prof:
            continue
        # A Watch Score is a pregame number: once the game has been played (or its day has
        # passed) the stored one stands. Rescoring it would use postgame ratings and zero its
        # Stakes, which only cover games still to come.
        games = [g for g in _slate(conn, sid, div, lo, hi) if not g["scored"]
                 or (g["status"] != "final" and g["date"] >= today.isoformat())]
        horizon = {g["game_id"] for g in games}
        stakes = title_stakes(conn, sid, div, fit, horizon, rng)
        bids = bid_stakes(conn, sid, div, fit, horizon, rates, today.isoformat())
        n += sum(_score(conn, g, fit, prof, ts, stakes, names, now, bids) for g in games)
    conn.commit()
    log(f"watch scores: {n} games ({lo} .. {hi})")
    return n


def backfill(conn: sqlite3.Connection, sid: int, before: str, log=print) -> int:
    """Rescore every game of a season dated before `before`, each as of its own date: the
    ratings its prediction was frozen with, adjusted factors and team style from earlier
    games only, and conference standings as they stood that morning. Used once after a
    formula change, so the whole season's Watch Scores are on the same terms."""
    from . import factors
    names = dict(conn.execute("SELECT team_id, name FROM teams").fetchall())
    rng = np.random.default_rng(20261128)
    ts = TeamStyle(conn, sid)
    rates = season_sim.crossover_rates(conn)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = 0
    for div in config.DIVISIONS:
        rows = factors.team_games(conn, sid, div)
        by_date = collections.defaultdict(list)
        for g in _slate(conn, sid, div, "0000", before):
            if g["date"] < before and g["ratings_date"]:
                by_date[g["date"]].append(g)
        fits = {}
        for d in sorted(by_date):
            sub = [r for r in rows if r["date"] < d]
            teams = sorted({r["team"] for r in sub})
            adj = factors.adjusted(sub, teams) if sub else {}
            fac = {t: {"adjusted": adj[t]} for t in teams}
            by_rd = collections.defaultdict(list)
            for g in by_date[d]:
                by_rd[g["ratings_date"]].append(g)
            for rd, games in by_rd.items():
                if rd not in fits:
                    fits[rd] = load_fit(conn, sid, div, rd)
                fit = fits[rd]
                if not fit:
                    continue
                prof = _profile(fit, fac)
                horizon = {g["game_id"] for g in games}
                stakes = title_stakes(conn, sid, div, fit, horizon, rng, asof=d)
                bids = bid_stakes(conn, sid, div, fit, horizon, rates, d, asof=d)
                n += sum(_score(conn, g, fit, prof, ts, stakes, names, now, bids) for g in games)
        log(f"watch backfill {sid} {div}: {len(by_date)} dates")
    conn.commit()
    log(f"watch backfill: {n} games before {before}")
    return n
