"""Adjusted efficiency ratings and predictions (DESIGN.md, "Stats and ratings methodology").

Per division and season, a ridge regression on one row per team-game:

    100 * pts / poss = mu + O[team] + D[opp] + h * venue

O and D are shrunk toward a prior (last season's final rating, pulled toward the
conference mean; zero when there is none). AdjO = mu + O, AdjD = mu + D,
AdjEM = AdjO - AdjD. Tempo uses the same structure on possessions per 40 minutes.
Only games between two teams in the division that pass validation count.

Ratings are fitted "through" every date that had games, using only games up to and
including that date. Predictions for a date use the ratings through the day before,
so every stored prediction is a genuine pregame number (frozen with model_version).

Phase 2 uses sensible defaults; Phase 3 tunes every setting in a time-ordered backtest.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import sqlite3
from dataclasses import asdict, dataclass

import numpy as np

from . import config

MODEL_VERSION = "v0-beta"


@dataclass(frozen=True)
class Params:
    # Defaults tuned by the Phase 3 backtest (reports/phase3: tuned on 2024-25 with a
    # 2023-24 prior, tested on 2025-26). Former defaults in comments.
    lam: float = 3.0               # ridge strength on O/D, in game-equivalents
    lam_tempo: float = 3.0
    half_life_days: float = 400.0  # recency decay; effectively none within a season (was 75)
    blowout_cap: float = 60.0      # margin error (pts) beyond which a game is down-weighted;
    blowout_scale: float = 12.0    #   60 means effectively never (was 18)
    prior_keep: float = 0.75       # last-season rating kept; rest pulled to conf mean (was 0.6)
    sigma_inflate: float = 1.10    # in-sample margin residuals understate real error
    sigma_floor: float = 9.0
    scale: str = "additive"        # "additive" (PPP) or "log" (multiplicative, KenPom-style)
    # Home court (h is the per-team bump in pts/100: the home team +h, the visitor -h).
    #   fit:   estimated freely from this season's games
    #   prev:  shrunk toward the previous full season's estimate for the division
    #   fixed: shrunk toward hca_value
    #   conf:  estimated from conference games only (balanced home/away schedules), shrunk
    #          toward last season's value by hca_lam; non-conference home games get their own
    #          term, so one-sided "buy game" scheduling can't inflate the edge used to predict
    #   pooled: one value shared by all three divisions (backtest only for now: each date's
    #          free per-division estimates are combined by precision, then each division is
    #          refitted with that value pinned)
    hca_mode: str = "fixed"        # pulled softly toward hca_value; data still moves it (was fit)
    hca_value: float = 1.5         # pts/100 per side, used by "fixed" (was 2.0)
    hca_lam: float = 3000.0        # strength of the pull for prev/fixed (1e6 = pinned)
    # Returning minutes: how much last season's rating carries over scales with the share
    # of last season's minutes that came back. keep = prior_keep * (1 - w + w * returning)
    ret_weight: float = 0.0
    # Prediction-time adjustments (ratings are unchanged):
    #   conf_scale: conference games finish closer than the neutral-court rating gap implies
    #     (familiar opponents); the gap is multiplied by this in conference games.
    #   dog_bonus / dog_span: home teams that are the weaker side beat predictions; they get up
    #     to dog_bonus extra points, reached when the neutral-court gap is dog_span points.
    conf_scale: float = 0.94       # backtest: 2025-26 MAE 9.288 -> 9.273 (reports/phase3/home-court.md)
    dog_bonus: float = 0.0         # tested; no gain once ratings refit daily
    dog_span: float = 10.0


P = Params()
GAMES_RULE = 2      # which games count; change it to refit every stored date (2: fast games in, January 2027)


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
def division_games(conn: sqlite3.Connection, sid: int, div: str) -> list[dict]:
    """In-division finals that pass validation, with both team boxes."""
    q = """
    SELECT g.game_id, g.date, g.home_id, g.away_id, COALESCE(g.neutral, 0) AS neutral,
           g.is_conference, g.home_score, g.away_score,
           bh.poss AS h_poss, ba.poss AS a_poss, bh.minutes AS minutes
    FROM games g
    JOIN game_quality q ON q.game_id = g.game_id AND q.ok_for_ratings = 1
    JOIN team_seasons th ON th.team_id = g.home_id AND th.season_id = g.season_id
    JOIN team_seasons ta ON ta.team_id = g.away_id AND ta.season_id = g.season_id
    JOIN team_game_box bh ON bh.game_id = g.game_id AND bh.team_id = g.home_id
    JOIN team_game_box ba ON ba.game_id = g.game_id AND ba.team_id = g.away_id
    WHERE g.season_id = ? AND g.status = 'final' AND th.division = ? AND ta.division = ?
    ORDER BY g.date"""
    out = []
    for r in conn.execute(q, (sid, div, div)):
        poss = (r["h_poss"] + r["a_poss"]) / 2
        out.append({**dict(r), "poss": poss,
                    "tempo": poss * 40 / (r["minutes"] or 40)})
    return out


def division_teams(conn, sid: int, div: str) -> list[int]:
    return [r[0] for r in conn.execute(
        "SELECT team_id FROM team_seasons WHERE season_id=? AND division=? ORDER BY team_id",
        (sid, div))]


def returning_minutes(conn, sid: int) -> dict[int, float]:
    """{team_id: share of last season's minutes played by players on the same team this
    season}. Players are matched by normalized name within a team, so transfers count as
    departures. The season's roster is taken from everyone who appears in its box scores
    (in effect preseason knowledge; a player who hasn't appeared yet counts as gone)."""
    rows = conn.execute(
        """SELECT ps.team_id, ps.name_key, SUM(COALESCE(pg.minutes, 0)) AS mins,
                  EXISTS (SELECT 1 FROM player_seasons cur WHERE cur.team_id = ps.team_id
                          AND cur.season_id = ? AND cur.name_key = ps.name_key) AS back
           FROM player_game_box pg
           JOIN games g ON g.game_id = pg.game_id AND g.season_id = ?
           JOIN player_seasons ps ON ps.player_id = pg.player_id AND ps.team_id = pg.team_id
             AND ps.season_id = ?
           GROUP BY ps.team_id, ps.name_key""", (sid, sid - 1, sid - 1)).fetchall()
    tot, back = collections.Counter(), collections.Counter()
    for r in rows:
        tot[r["team_id"]] += r["mins"] or 0
        if r["back"]:
            back[r["team_id"]] += r["mins"] or 0
    return {t: back[t] / tot[t] for t in tot if tot[t] > 0}


def store_returning_minutes(conn, sid: int) -> dict[int, float]:
    ret = returning_minutes(conn, sid)
    for t, v in ret.items():
        conn.execute("UPDATE team_seasons SET returning_min_pct=? WHERE team_id=? AND season_id=?",
                     (round(v, 4), t, sid))
    return ret


def keep_for(params: "Params", ret: float | None) -> float:
    if ret is None or params.ret_weight == 0:
        return params.prior_keep
    return params.prior_keep * (1 - params.ret_weight + params.ret_weight * ret)


def prior_date(conn, sid: int, div: str) -> str | None:
    """Date of the last-season fit the prior comes from (None = no prior)."""
    return conn.execute(
        "SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=? AND model_version=?",
        (sid - 1, div, MODEL_VERSION)).fetchone()[0]


def prior_for(conn, sid: int, div: str, teams: list[int]) -> dict[int, tuple[float, float, float]]:
    """(O, D, T) deviations to shrink toward: last season's final ratings, pulled toward the
    team's current conference mean. Empty when last season isn't rated."""
    last = conn.execute(
        "SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=? AND model_version=?",
        (sid - 1, div, MODEL_VERSION)).fetchone()[0]
    if not last:
        return {}
    meta = conn.execute("SELECT mu, mu_t FROM model_meta WHERE season_id=? AND division=? "
                        "AND date=? AND model_version=?",
                        (sid - 1, div, last, MODEL_VERSION)).fetchone()
    if not meta:
        return {}
    prev = {}
    for r in conn.execute(
            """SELECT r.team_id, r.adj_o, r.adj_d, r.adj_t FROM ratings_daily r
               JOIN team_seasons ts ON ts.team_id = r.team_id AND ts.season_id = ?
                 AND ts.division = ?
               WHERE r.date = ? AND r.model_version = ?""", (sid - 1, div, last, MODEL_VERSION)):
        prev[r["team_id"]] = (r["adj_o"] - meta["mu"], r["adj_d"] - meta["mu"],
                              r["adj_t"] - meta["mu_t"])
    conf = dict(conn.execute("SELECT team_id, conf_id FROM team_seasons WHERE season_id=?",
                             (sid,)).fetchall())
    by_conf = collections.defaultdict(list)
    for t in teams:
        if t in prev:
            by_conf[conf.get(t)].append(prev[t])
    conf_mean = {c: tuple(float(np.mean([v[i] for v in vals])) for i in range(3))
                 for c, vals in by_conf.items()}
    ret = dict(conn.execute("SELECT team_id, returning_min_pct FROM team_seasons WHERE "
                            "season_id=?", (sid,)).fetchall())
    out = {}
    for t in teams:
        cm = conf_mean.get(conf.get(t), (0.0, 0.0, 0.0))
        if t in prev:
            k = keep_for(P, ret.get(t))
            out[t] = tuple(k * prev[t][i] + (1 - k) * cm[i] for i in range(3))
        else:
            out[t] = tuple(0.5 * cm[i] for i in range(3))  # new to the division
    return out


# --------------------------------------------------------------------------- #
# Fitting
# --------------------------------------------------------------------------- #
def _solve(n_params, rows_idx, rows_val, y, w, penalized, lam, prior_vec):
    """Weighted ridge via normal equations. rows_idx/val: (R, k) sparse design rows.
    `lam` is a scalar or an array aligned with `penalized`."""
    A = np.zeros((n_params, n_params))
    b = np.zeros(n_params)
    R, k = rows_idx.shape
    for a in range(k):
        np.add.at(b, rows_idx[:, a], w * rows_val[:, a] * y)
        for c in range(k):
            np.add.at(A, (rows_idx[:, a], rows_idx[:, c]), w * rows_val[:, a] * rows_val[:, c])
    pen = np.zeros(n_params)
    pen[penalized] = lam
    A[np.diag_indices(n_params)] += pen
    b += pen * prior_vec
    Ainv = np.linalg.inv(A)
    coef = Ainv @ b
    pred = (coef[rows_idx] * rows_val).sum(axis=1)
    resid = y - pred
    sigma2 = float((w * resid ** 2).sum() / max(w.sum() - n_params * 0.5, 1.0))
    return coef, Ainv * sigma2, pred


def fit(games: list[dict], teams: list[int], through: dt.date, prior: dict,
        params: "Params | None" = None, before: bool = False,
        h_prev: float | None = None, h_fixed: float | None = None) -> dict | None:
    """Fit ratings using games on or before `through` (strictly before when `before`).

    Prior values are deviations in the model's own scale (PPP points, or log units).
    `h_fixed` pins home court to a value in the model's scale (used by the pooled mode)."""
    P = params or globals()["P"]
    log_scale = P.scale == "log"
    cut = through.isoformat()
    gs = [g for g in games if (g["date"] < cut if before else g["date"] <= cut)]
    if len(gs) < 5:
        return None
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    # parameters: 0 mu, 1 h, 2..n+1 O, n+2..2n+1 D (+ 2n+2 non-conference h in "conf" mode)
    conf_mode = P.hca_mode == "conf" and h_fixed is None
    h_nc = 2 + 2 * n
    rows_idx, rows_val, y, base_w, gref = [], [], [], [], []
    for gi, g in enumerate(gs):
        if g["home_id"] not in idx or g["away_id"] not in idx:
            continue
        age = (through - dt.date.fromisoformat(g["date"])).days
        wr = 0.5 ** (age / P.half_life_days)
        venue = 0 if g["neutral"] else 1
        h, a = idx[g["home_id"]], idx[g["away_id"]]
        hp = 100 * g["home_score"] / g["poss"]
        ap = 100 * g["away_score"] / g["poss"]
        hc = h_nc if conf_mode and not g.get("is_conference") else 1
        rows_idx.append([0, hc, 2 + h, 2 + n + a])
        rows_val.append([1, venue, 1, 1])
        y.append(math.log(max(hp, 1.0)) if log_scale else hp)
        rows_idx.append([0, hc, 2 + a, 2 + n + h])
        rows_val.append([1, -venue, 1, 1])
        y.append(math.log(max(ap, 1.0)) if log_scale else ap)
        base_w += [wr, wr]
        gref += [gi, gi]
    if len(y) < 10:
        return None
    rows_idx, rows_val = np.array(rows_idx), np.array(rows_val, dtype=float)
    y, base_w = np.array(y), np.array(base_w)
    n_params = 2 + 2 * n + (1 if conf_mode else 0)
    penalized = np.arange(2, n_params)
    prior_vec = np.zeros(n_params)
    for t, i in idx.items():
        if t in prior:
            prior_vec[2 + i], prior_vec[2 + n + i] = prior[t][0], prior[t][1]

    # Home court: free, or pulled toward last season's value / a fixed value.
    lam_vec = np.full(len(penalized), P.lam)
    h_target, h_lam = None, P.hca_lam
    if h_fixed is not None:
        h_target, h_lam = h_fixed, 1e6
    elif P.hca_mode == "fixed":
        h_target = P.hca_value / 105.0 if log_scale else P.hca_value   # pts/100 -> log units
    elif P.hca_mode == "prev" and h_prev is not None:
        h_target = h_prev                            # already in this model's scale
    elif conf_mode:
        # Few or no conference games early on: lean on last season (or the fixed value,
        # weakly) until conference play supplies the data.
        if h_prev is not None:
            h_target = h_prev
        else:
            h_target = P.hca_value / 105.0 if log_scale else P.hca_value
            h_lam = 10.0
    if h_target is not None:
        penalized = np.concatenate([[1], penalized])
        lam_vec = np.concatenate([[h_lam], lam_vec])
        prior_vec[1] = h_target

    coef, cov, pred = _solve(n_params, rows_idx, rows_val, y, base_w, penalized, lam_vec, prior_vec)
    # Blowout down-weighting: compare each game's margin with the fitted margin.
    gref = np.array(gref)
    poss = np.array([gs[i]["poss"] for i in gref])
    to_ppp = np.exp if log_scale else (lambda v: v)
    margin_err = np.zeros(len(gs))
    for r in range(0, len(y), 2):
        act = (to_ppp(y[r]) - to_ppp(y[r + 1])) * poss[r] / 100
        exp = (to_ppp(pred[r]) - to_ppp(pred[r + 1])) * poss[r] / 100
        margin_err[gref[r]] = abs(act - exp)
    excess = np.maximum(0, margin_err[gref] - P.blowout_cap)
    w = base_w / (1 + excess / P.blowout_scale)
    coef, cov, pred = _solve(n_params, rows_idx, rows_val, y, w, penalized, lam_vec, prior_vec)

    # Tempo: possessions/40 = mu_t + T[home] + T[away]
    t_idx, t_val, ty, tw = [], [], [], []
    for gi, g in enumerate(gs):
        if g["home_id"] in idx and g["away_id"] in idx:
            age = (through - dt.date.fromisoformat(g["date"])).days
            t_idx.append([0, 1 + idx[g["home_id"]], 1 + idx[g["away_id"]]])
            t_val.append([1, 1, 1])
            ty.append(g["tempo"])
            tw.append(0.5 ** (age / P.half_life_days))
    tprior = np.zeros(1 + n)
    for t, i in idx.items():
        if t in prior:
            tprior[1 + i] = prior[t][2]
    tcoef, _, _ = _solve(1 + n, np.array(t_idx), np.array(t_val, dtype=float), np.array(ty),
                         np.array(tw), np.arange(1, 1 + n), P.lam_tempo, tprior)

    # Margin residual SD (for win probabilities)
    errs = []
    for r in range(0, len(y), 2):
        act = (to_ppp(y[r]) - to_ppp(y[r + 1])) * poss[r] / 100
        exp = (to_ppp(pred[r]) - to_ppp(pred[r + 1])) * poss[r] / 100
        errs.append(act - exp)
    sigma = max(P.sigma_floor, float(np.std(errs)) * P.sigma_inflate)

    mu, hca = float(coef[0]), float(coef[1])
    h_se = math.sqrt(max(cov[1, 1], 0.0))
    games_played = collections.Counter()
    for g in gs:
        games_played[g["home_id"]] += 1
        games_played[g["away_id"]] += 1
    out = {}
    for t, i in idx.items():
        o, d = 2 + i, 2 + n + i
        se = math.sqrt(max(cov[o, o] + cov[d, d] - 2 * cov[o, d], 0))
        if log_scale:   # report in PPP units; keep log deviations for priors
            ao, ad = math.exp(mu + coef[o]), math.exp(mu + coef[d])
            out[t] = {"adj_o": ao, "adj_d": ad, "adj_em": ao - ad, "se_em": se * math.exp(mu),
                      "dev": (float(coef[o]), float(coef[d]))}
        else:
            out[t] = {"adj_o": mu + coef[o], "adj_d": mu + coef[d], "adj_em": coef[o] - coef[d],
                      "se_em": se, "dev": (float(coef[o]), float(coef[d]))}
        out[t].update({"adj_t": float(tcoef[0] + tcoef[1 + i]), "games": games_played[t],
                       "t_dev": float(tcoef[1 + i])})
    return {"teams": out, "mu": math.exp(mu) if log_scale else mu, "h": hca, "h_se": h_se,
            "h_nonconf": float(coef[h_nc]) if conf_mode else None,
            "mu_t": float(tcoef[0]), "sigma": sigma, "n_games": len(gs), "scale": P.scale}


def components(games: list[dict], teams: list[int]) -> int:
    """Number of connected pieces in the division's schedule graph (1 = fully linked)."""
    parent = {t: t for t in teams}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    played = set()
    for g in games:
        if g["home_id"] in parent and g["away_id"] in parent:
            parent[find(g["home_id"])] = find(g["away_id"])
            played |= {g["home_id"], g["away_id"]}
    return len({find(t) for t in played})


# --------------------------------------------------------------------------- #
# Predictions
# --------------------------------------------------------------------------- #
def predict(fitres: dict, home: int, away: int, neutral: bool, conference: bool = False,
            params: "Params | None" = None) -> dict | None:
    th, ta = fitres["teams"].get(home), fitres["teams"].get(away)
    if not th or not ta:
        return None
    P = params or globals()["P"]
    mu_t = fitres["mu_t"]
    poss = th["adj_t"] * ta["adj_t"] / mu_t if mu_t else (th["adj_t"] + ta["adj_t"]) / 2
    venue = 0 if neutral else 1
    mu, h = fitres["mu"], fitres["h"]
    if fitres.get("scale") == "log":   # multiplicative: offense x defense / average, times home edge
        home_ppp = th["adj_o"] * ta["adj_d"] / mu * math.exp(h * venue)
        away_ppp = ta["adj_o"] * th["adj_d"] / mu * math.exp(-h * venue)
    else:
        home_ppp = mu + (th["adj_o"] - mu) + (ta["adj_d"] - mu) + h * venue
        away_ppp = mu + (ta["adj_o"] - mu) + (th["adj_d"] - mu) - h * venue
    hp, ap = home_ppp * poss / 100, away_ppp * poss / 100
    if P.conf_scale != 1.0 or P.dog_bonus:
        # split the margin into the home edge and the neutral-court gap, adjust, rebuild
        if fitres.get("scale") == "log":
            nh = th["adj_o"] * ta["adj_d"] / mu * poss / 100
            na = ta["adj_o"] * th["adj_d"] / mu * poss / 100
        else:
            nh = (mu + (th["adj_o"] - mu) + (ta["adj_d"] - mu)) * poss / 100
            na = (mu + (ta["adj_o"] - mu) + (th["adj_d"] - mu)) * poss / 100
        gap = nh - na
        edge = (hp - ap) - gap
        if conference:
            gap *= P.conf_scale
        if not neutral and P.dog_bonus:
            edge += P.dog_bonus * min(max(-gap / P.dog_span, 0.0), 1.0)
        total = hp + ap
        hp, ap = (total + gap + edge) / 2, (total - gap - edge) / 2
    return {"home_pts": hp, "away_pts": ap, "poss": poss,
            "home_win_prob": phi((hp - ap) / fitres["sigma"])}


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #
def run(conn: sqlite3.Connection, seasons: list[int] | None = None, recompute_days: int = 5,
        log=print) -> dict:
    """Fit ratings through every game date (refitting the last `recompute_days` and any
    missing dates), store ratings_daily + model_meta, and write pregame predictions."""
    today = config.today_et()
    seasons = seasons or [r[0] for r in conn.execute(
        "SELECT DISTINCT season_id FROM games ORDER BY 1")]
    if P.hca_mode == "pooled":
        raise NotImplementedError("hca_mode='pooled' is backtest-only so far")
    current = {}
    for sid in seasons:
        store_returning_minutes(conn, sid)
        for div in config.DIVISIONS:
            teams = division_teams(conn, sid, div)
            games = division_games(conn, sid, div)
            if not teams or len(games) < 5:
                continue
            prior = prior_for(conn, sid, div, teams)
            row = conn.execute("SELECT h FROM model_meta WHERE season_id=? AND division=? AND "
                               "model_version=? ORDER BY date DESC LIMIT 1",
                               (sid - 1, div, MODEL_VERSION)).fetchone()
            prev_h = row[0] if row else None
            dates = sorted({g["date"] for g in games})
            last_game_day = dt.date.fromisoformat(dates[-1])
            through_days = [dt.date.fromisoformat(d) for d in dates]
            if sid == config.season_for(today) and today > last_game_day:
                through_days.append(min(today, config.season_bounds(sid)[1]))
            # A stored fit is reusable only if it used the same settings and prior status.
            # ...including which last-season fit the prior came from: when last season's data
            # grows (e.g. a backfill finishes), every date of this season refits.
            setup = json.dumps({**asdict(P), "prior": prior_date(conn, sid, div) if prior else None,
                                "games": GAMES_RULE})
            done = {r[0] for r in conn.execute(
                "SELECT date FROM model_meta WHERE season_id=? AND division=? AND model_version=? "
                "AND params=?", (sid, div, MODEL_VERSION, setup))}
            cutoff = (today - dt.timedelta(days=recompute_days)).isoformat()
            fits = {}
            for d in through_days:
                ds = d.isoformat()
                if ds in done and ds < cutoff:
                    continue
                res = fit(games, teams, d, prior, h_prev=prev_h)
                if not res:
                    continue
                fits[ds] = res
                store(conn, sid, div, ds, res, teams, setup)
            n_comp = components(games, teams)
            log(f"ratings {sid} {div}: {len(games)} games, {len(fits)} dates fitted, "
                f"schedule components={n_comp}, prior={'yes' if prior else 'no'}")
            write_predictions(conn, sid, div, today)
            current[(sid, div)] = latest_fit_date(conn, sid, div)
    compute_luck_sos(conn, seasons)
    conn.commit()
    return current


def store(conn, sid, div, ds, res, teams, setup: str):
    conn.execute(
        """INSERT INTO model_meta (season_id, division, date, model_version, mu, h, mu_t, sigma,
             n_games, params) VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(season_id, division, date, model_version) DO UPDATE SET mu=excluded.mu,
             h=excluded.h, mu_t=excluded.mu_t, sigma=excluded.sigma, n_games=excluded.n_games,
             params=excluded.params""",
        (sid, div, ds, MODEL_VERSION, res["mu"], res["h"], res["mu_t"], res["sigma"],
         res["n_games"], setup))
    rated = [(t, v) for t, v in res["teams"].items() if v["games"] > 0]
    em_sorted = sorted(rated, key=lambda x: -x[1]["adj_em"])
    rank = {t: i + 1 for i, (t, _) in enumerate(em_sorted)}
    o_rank = {t: i + 1 for i, (t, _) in enumerate(sorted(rated, key=lambda x: -x[1]["adj_o"]))}
    d_rank = {t: i + 1 for i, (t, _) in enumerate(sorted(rated, key=lambda x: x[1]["adj_d"]))}
    t_rank = {t: i + 1 for i, (t, _) in enumerate(sorted(rated, key=lambda x: -x[1]["adj_t"]))}
    ems = np.array([v["adj_em"] for _, v in em_sorted])
    conn.execute("DELETE FROM ratings_daily WHERE date=? AND model_version=? AND team_id IN "
                 f"({','.join('?' * len(teams))})", (ds, MODEL_VERSION, *teams))
    for t, v in rated:
        lo_em, hi_em = v["adj_em"] - 1.2816 * v["se_em"], v["adj_em"] + 1.2816 * v["se_em"]
        rank_hi = int((ems > lo_em).sum())          # worst plausible rank
        rank_lo = int((ems > hi_em).sum()) + 1      # best plausible rank
        conn.execute(
            """INSERT INTO ratings_daily (team_id, date, model_version, adj_o, adj_d, adj_em, adj_t,
                 rank_em, rank_o, rank_d, rank_t, se_em, rank_lo, rank_hi, games)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (t, ds, MODEL_VERSION, v["adj_o"], v["adj_d"], v["adj_em"], v["adj_t"], rank[t],
             o_rank[t], d_rank[t], t_rank[t], v["se_em"], rank_lo, max(rank_hi, rank_lo),
             v["games"]))


def latest_fit_date(conn, sid, div):
    return conn.execute("SELECT MAX(date) FROM model_meta WHERE season_id=? AND division=? AND "
                        "model_version=?", (sid, div, MODEL_VERSION)).fetchone()[0]


def load_fit(conn, sid, div, ds) -> dict | None:
    m = conn.execute("SELECT * FROM model_meta WHERE season_id=? AND division=? AND date=? AND "
                     "model_version=?", (sid, div, ds, MODEL_VERSION)).fetchone()
    if not m:
        return None
    teams = {r["team_id"]: dict(r) for r in conn.execute(
        "SELECT r.* FROM ratings_daily r JOIN team_seasons ts ON ts.team_id=r.team_id AND "
        "ts.season_id=? AND ts.division=? WHERE r.date=? AND r.model_version=?",
        (sid, div, ds, MODEL_VERSION))}
    return {"teams": teams, "mu": m["mu"], "h": m["h"], "mu_t": m["mu_t"], "sigma": m["sigma"]}


def write_predictions(conn, sid, div, today: dt.date):
    """Pregame predictions for in-division games: ratings through the previous game date.
    Past games keep their first (frozen) prediction; future games are refreshed."""
    fit_dates = [r[0] for r in conn.execute(
        "SELECT date FROM model_meta WHERE season_id=? AND division=? AND model_version=? "
        "ORDER BY date", (sid, div, MODEL_VERSION))]
    if not fit_dates:
        return
    cache = {}
    q = """SELECT g.game_id, g.date, g.home_id, g.away_id, COALESCE(g.neutral,0) neutral, g.status,
                  COALESCE(g.is_conference,0) is_conference
           FROM games g
           JOIN team_seasons th ON th.team_id=g.home_id AND th.season_id=g.season_id
           JOIN team_seasons ta ON ta.team_id=g.away_id AND ta.season_id=g.season_id
           WHERE g.season_id=? AND th.division=? AND ta.division=?
             AND g.status NOT IN ('missing','canceled')"""
    import bisect
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for g in conn.execute(q, (sid, div, div)).fetchall():
        i = bisect.bisect_left(fit_dates, g["date"]) - 1   # last fit strictly before game date
        if i < 0:
            continue
        ds = fit_dates[i]
        if ds not in cache:
            cache[ds] = load_fit(conn, sid, div, ds)
        p = predict(cache[ds], g["home_id"], g["away_id"], bool(g["neutral"]),
                    bool(g["is_conference"]))
        if not p:
            continue
        frozen = g["date"] < today.isoformat() or g["status"] == "final"
        verb = "INSERT OR IGNORE" if frozen else "INSERT OR REPLACE"
        conn.execute(
            f"""{verb} INTO predictions (game_id, model_version, home_pts, away_pts, poss,
                 home_win_prob, created_at, ratings_date) VALUES (?,?,?,?,?,?,?,?)""",
            (g["game_id"], MODEL_VERSION, p["home_pts"], p["away_pts"], p["poss"],
             p["home_win_prob"], now, ds))


def compute_luck_sos(conn, seasons):
    """Luck = wins - sum of pregame win probabilities; SOS / NCSOS = mean opponent AdjEM
    (current ratings) over in-division games."""
    for sid in seasons:
        for div in config.DIVISIONS:
            ds = latest_fit_date(conn, sid, div)
            if not ds:
                continue
            cur = {r["team_id"]: r["adj_em"] for r in conn.execute(
                "SELECT team_id, adj_em FROM ratings_daily WHERE date=? AND model_version=?",
                (ds, MODEL_VERSION))}
            luck = collections.defaultdict(float)
            opp = collections.defaultdict(list)
            nc_opp = collections.defaultdict(list)
            for g in conn.execute(
                    """SELECT g.home_id, g.away_id, g.home_score, g.away_score, g.is_conference,
                              p.home_win_prob FROM games g
                       JOIN predictions p ON p.game_id=g.game_id AND p.model_version=?
                       WHERE g.season_id=? AND g.status='final'""", (MODEL_VERSION, sid)):
                if g["home_id"] not in cur or g["away_id"] not in cur:
                    continue
                if g["home_score"] is None or g["away_score"] is None:
                    continue   # ncaa.com occasionally marks a game final with no score
                hw = 1.0 if g["home_score"] > g["away_score"] else 0.0
                luck[g["home_id"]] += hw - g["home_win_prob"]
                luck[g["away_id"]] += (1 - hw) - (1 - g["home_win_prob"])
                for t, o in ((g["home_id"], g["away_id"]), (g["away_id"], g["home_id"])):
                    opp[t].append(cur[o])
                    if not g["is_conference"]:
                        nc_opp[t].append(cur[o])
            for t in cur:
                conn.execute(
                    "UPDATE ratings_daily SET luck=?, sos=?, ncsos=? WHERE team_id=? AND date=? "
                    "AND model_version=?",
                    (round(luck[t], 3), float(np.mean(opp[t])) if opp[t] else None,
                     float(np.mean(nc_opp[t])) if nc_opp[t] else None, t, ds, MODEL_VERSION))
