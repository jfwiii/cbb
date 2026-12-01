"""Time-ordered backtest and tuning (DESIGN.md, "Validation").

  1. Time-ordered only: every game is predicted from a fit on games strictly before its
     date (refit every `refit_every` game dates during sweeps, daily for final numbers).
     No random cross-validation.
  2. Tune on one season, report on the next one, which tuning never sees.
  3. Metrics: margin MAE / RMSE, log loss, Brier, accuracy, calibration in 10% bins.
  4. Baselines: home court alone; last season's final ratings carried forward.

Usage:
  python -m pipeline.backtest --db work/cbb.sqlite --tune 2025 --test 2026 --out reports/phase3
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime as dt
import json
import math
import sqlite3
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from . import config, db
from .ratings import (Params, division_games, division_teams, fit, keep_for, phi, predict,
                      returning_minutes)

EPS = 1e-6


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
def load_season(conn: sqlite3.Connection, sid: int) -> dict:
    out = {}
    conf = dict(conn.execute("SELECT team_id, conf_id FROM team_seasons WHERE season_id=?",
                             (sid,)).fetchall())
    ret = returning_minutes(conn, sid)
    for div in config.DIVISIONS:
        games = division_games(conn, sid, div)
        teams = division_teams(conn, sid, div)
        if len(games) >= 50:
            out[div] = {"games": games, "teams": teams, "conf": conf, "ret": ret}
    return out


def prior_from(prev_fit: dict | None, teams: list[int], conf: dict, keep: float,
               params: Params | None = None, ret: dict | None = None) -> dict:
    """Prior deviations (O, D, T) from last season's final fit, pulled toward the conference
    mean (same construction as production), scaled by returning minutes when set."""
    if not prev_fit:
        return {}
    prev = {t: (*v["dev"], v["t_dev"]) for t, v in prev_fit["teams"].items()}
    by_conf = collections.defaultdict(list)
    for t in teams:
        if t in prev:
            by_conf[conf.get(t)].append(prev[t])
    cmean = {c: tuple(float(np.mean([v[i] for v in vals])) for i in range(3))
             for c, vals in by_conf.items()}
    out = {}
    for t in teams:
        cm = cmean.get(conf.get(t), (0.0, 0.0, 0.0))
        if t in prev:
            k = keep_for(params, (ret or {}).get(t)) if params else keep
            out[t] = tuple(k * prev[t][i] + (1 - k) * cm[i] for i in range(3))
        else:
            out[t] = tuple(0.5 * cm[i] for i in range(3))
    return out


# --------------------------------------------------------------------------- #
# Running a season
# --------------------------------------------------------------------------- #
def run_season(season: dict, params: Params, prev_final: dict | None = None,
               refit_every: int = 1) -> tuple[list[dict], dict]:
    """Predict every in-division game from earlier games only.

    Returns (predictions, {div: final fit}) — the final fits seed the next season's prior.
    Dates are walked in order across all divisions so the pooled home-court mode can combine
    each date's division estimates before predicting."""
    pooled = params.hca_mode == "pooled"
    free = dataclasses.replace(params, hca_mode="fit") if pooled else params
    preds, finals = [], {}
    st = {}
    for div, d in season.items():
        pf = (prev_final or {}).get(div)
        by_date = collections.defaultdict(list)
        for g in d["games"]:
            by_date[g["date"]].append(g)
        st[div] = {"prior": prior_from(pf, d["teams"], d["conf"], params.prior_keep, params,
                                       d.get("ret")),
                   "h_prev": pf["h"] if pf else None, "by_date": by_date,
                   "dates": sorted(by_date), "k": 0, "current": None}

    def fit_all(day: dt.date, divs: list[str]) -> dict:
        out = {}
        for div in divs:
            d, s_ = season[div], st[div]
            out[div] = fit(d["games"], d["teams"], day, s_["prior"], free, before=True,
                           h_prev=s_["h_prev"])
        if pooled:
            ok = [f for f in out.values() if f and f.get("h_se")]
            if ok:
                wts = [1 / f["h_se"] ** 2 for f in ok]
                hp = sum(w * f["h"] for w, f in zip(wts, ok)) / sum(wts)
                for div in divs:
                    d, s_ = season[div], st[div]
                    out[div] = fit(d["games"], d["teams"], day, s_["prior"], params, before=True,
                                   h_fixed=hp)
        return out

    all_dates = sorted({ds for s_ in st.values() for ds in s_["dates"]})
    for ds in all_dates:
        day = dt.date.fromisoformat(ds)
        todo = [div for div, s_ in st.items() if ds in s_["by_date"] and
                (s_["current"] is None or s_["k"] % refit_every == 0)]
        if todo:
            for div, f in fit_all(day, todo).items():
                st[div]["current"] = f or st[div]["current"]
        for div, s_ in st.items():
            if ds not in s_["by_date"]:
                continue
            s_["k"] += 1
            current = s_["current"]
            if current is None:
                continue
            for g in s_["by_date"][ds]:
                p = predict(current, g["home_id"], g["away_id"], bool(g["neutral"]),
                            bool(g.get("is_conference")), params)
                if not p:
                    continue
                preds.append({"div": div, "date": ds, "game_id": g["game_id"],
                              # scored against the full final margin even when the fit
                              # used a garbage-time-trimmed version of the game
                              "margin": g.get("margin_full", g["home_score"] - g["away_score"]),
                              "pred": p["home_pts"] - p["away_pts"], "p": p["home_win_prob"],
                              "sigma": current["sigma"], "neutral": g["neutral"],
                              "poss": g["poss"]})
    if all_dates:
        last = dt.date.fromisoformat(all_dates[-1]) + dt.timedelta(days=1)
        finals = fit_all(last, list(st))
    return preds, finals


def baselines(season: dict, train_preds: list[dict] | None, prev_final: dict | None) -> dict:
    """Home-court-only and last-season-carried-forward predictions for a season."""
    out = {"home_court": [], "last_season": []}
    for div, d in season.items():
        games = d["games"]
        # home edge and spread from the *previous* season when available (no peeking)
        hm = [p["margin"] for p in (train_preds or []) if p["div"] == div and not p["neutral"]]
        allm = [p["margin"] for p in (train_preds or []) if p["div"] == div]
        h = statistics.mean(hm) if hm else 3.0
        sd = statistics.pstdev(allm) if len(allm) > 10 else 12.0
        pf = (prev_final or {}).get(div)
        for g in games:
            m = g["home_score"] - g["away_score"]
            hp = 0.0 if g["neutral"] else h
            out["home_court"].append({"div": div, "margin": m, "pred": hp, "p": phi(hp / sd),
                                      "date": g["date"], "game_id": g["game_id"]})
            if pf:
                p = predict(pf, g["home_id"], g["away_id"], bool(g["neutral"]))
                if p:
                    out["last_season"].append({"div": div, "margin": m,
                                               "pred": p["home_pts"] - p["away_pts"],
                                               "p": p["home_win_prob"], "date": g["date"],
                                               "game_id": g["game_id"]})
    return out


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def metrics(preds: list[dict], sigma_scale: float = 1.0) -> dict:
    if not preds:
        return {"n": 0}
    m = np.array([p["margin"] for p in preds], dtype=float)
    pm = np.array([p["pred"] for p in preds], dtype=float)
    if sigma_scale != 1.0 and "sigma" in preds[0]:
        prob = np.array([phi(p["pred"] / (p["sigma"] * sigma_scale)) for p in preds])
    else:
        prob = np.array([p["p"] for p in preds], dtype=float)
    won = (m > 0).astype(float)
    pc = np.clip(prob, EPS, 1 - EPS)
    cal = []
    for lo in range(0, 100, 10):
        sel = (prob * 100 >= lo) & (prob * 100 < lo + 10 if lo < 90 else prob * 100 <= 100)
        if sel.sum():
            cal.append({"bin": f"{lo}-{lo + 10}%", "n": int(sel.sum()),
                        "predicted": round(float(prob[sel].mean()), 3),
                        "actual": round(float(won[sel].mean()), 3)})
    return {
        "n": len(preds),
        "mae": round(float(np.mean(np.abs(m - pm))), 3),
        "rmse": round(float(np.sqrt(np.mean((m - pm) ** 2))), 3),
        "log_loss": round(float(-np.mean(won * np.log(pc) + (1 - won) * np.log(1 - pc))), 4),
        "brier": round(float(np.mean((prob - won) ** 2)), 4),
        "accuracy": round(float(np.mean((prob > 0.5) == (won > 0.5))), 4),
        "calibration": cal,
    }


def by_div(preds, **kw):
    out = {"all": metrics(preds, **kw)}
    for div in config.DIVISIONS:
        sub = [p for p in preds if p["div"] == div]
        if sub:
            out[div] = metrics(sub, **kw)
    return out


# --------------------------------------------------------------------------- #
# Tuning: coordinate descent over a small grid
# --------------------------------------------------------------------------- #
GRID = {
    "lam": [1.0, 2.0, 3.0, 5.0, 8.0],
    "half_life_days": [30.0, 45.0, 75.0, 120.0, 400.0],
    "blowout_cap": [10.0, 14.0, 18.0, 25.0, 60.0],
    "blowout_scale": [6.0, 12.0, 24.0],
    "prior_keep": [0.3, 0.45, 0.6, 0.75, 0.9],
    "scale": ["additive", "log"],
    "hca_mode": ["fit", "prev", "fixed", "conf", "pooled"],
    "hca_value": [1.0, 1.5, 2.0, 2.5, 3.0],
    "hca_lam": [300.0, 3000.0, 1e6],
    "ret_weight": [0.0, 0.5, 0.8, 1.0],
    "conf_scale": [0.88, 0.91, 0.94, 0.97, 1.0],
    "dog_bonus": [0.0, 0.5, 1.0, 1.5],
}


def score(preds: list[dict]) -> float:
    """Tuning objective: margin MAE (pts). Probabilities are calibrated separately via sigma."""
    return metrics(preds)["mae"] if preds else float("inf")


def tune(seasons: dict[int, dict], tune_sid: int, base: Params, refit_every: int, log,
         tune_prior: bool) -> tuple[Params, list[dict]]:
    """Coordinate descent over GRID on the tuning season. When the tuning season has a prior
    season loaded, the prior is rebuilt for each candidate with the same settings."""
    cache = {}

    def evaluate(prm: Params) -> float:
        key = json.dumps(dataclasses.asdict(prm), sort_keys=True)
        if key not in cache:
            prev = None
            if tune_sid - 1 in seasons:
                _, prev = run_season(seasons[tune_sid - 1], prm, None, refit_every=10_000)
            preds, _ = run_season(seasons[tune_sid], prm, prev, refit_every)
            cache[key] = score(preds)
        return cache[key]

    best = base
    best_score = evaluate(best)
    log(f"tune start: MAE {best_score:.3f} with {dataclasses.asdict(best)}")
    history = [{"step": "start", "params": dataclasses.asdict(best), "mae": best_score}]
    for rnd in range(2):
        improved = False
        for name, values in GRID.items():
            if name in ("prior_keep", "ret_weight") and not tune_prior:
                continue
            for v in values:
                if getattr(best, name) == v:
                    continue
                cand = dataclasses.replace(best, **{name: v})
                t0 = time.time()
                sc = evaluate(cand)
                log(f"  round {rnd + 1} {name}={v}: MAE {sc:.3f} ({time.time() - t0:.0f}s)")
                if sc < best_score - 1e-4:
                    best, best_score, improved = cand, sc, True
                    history.append({"step": f"round {rnd + 1}: {name}={v}",
                                    "params": dataclasses.asdict(best), "mae": sc})
        if not improved:
            break
    return best, history


def calibrate_sigma(preds: list[dict]) -> float:
    """Pick the sigma multiplier minimizing log loss on the tuning season."""
    best = (None, float("inf"))
    for k in np.arange(0.80, 1.41, 0.05):
        ll = metrics(preds, sigma_scale=float(k))["log_loss"]
        if ll < best[1]:
            best = (float(k), ll)
    return round(best[0], 2)


# --------------------------------------------------------------------------- #
# Reference check: D1 ratings vs the tournament page's composite (Selection Sunday)
# --------------------------------------------------------------------------- #
REF_FILE = Path(__file__).resolve().parent.parent / "data/reference/tournament-2026-composite.csv"
REF_SEASON, REF_DATE = 2026, dt.date(2026, 3, 15)   # composite as of Selection Sunday 2026
REF_ALIASES = {"N. Carolina": "north-carolina", "S. Florida": "south-fla", "N. Iowa": "uni",
               "N. Dakota St.": "north-dakota-st", "PVAMU": "prairie-view"}


def spearman(x, y) -> float:
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1])


def reference_check(conn, season: dict, params: Params, prev_final: dict | None) -> dict | None:
    """Rank and value correlation between our D1 AdjEM as of Selection Sunday and the
    50/25/25 KenPom/Torvik/Massey composite for the 68-team field."""
    import csv
    from .crosswalk import norm_names
    if not REF_FILE.exists() or "d1" not in season:
        return None
    d = season["d1"]
    pf = (prev_final or {}).get("d1")
    prior = prior_from(pf, d["teams"], d["conf"], params.prior_keep, params, d.get("ret"))
    fitres = fit(d["games"], d["teams"], REF_DATE, prior, params, before=True,
                 h_prev=pf["h"] if pf else None)
    teams = {r["team_id"]: r for r in conn.execute(
        "SELECT team_id, slug, name, full_name FROM teams")}
    by_slug = {t["slug"]: tid for tid, t in teams.items()}
    pairs, missing = [], []
    with open(REF_FILE, newline="") as fh:
        for r in csv.DictReader(fh):
            tid = by_slug.get(REF_ALIASES.get(r["team"], ""))
            if tid is None:
                nn = norm_names(r["team"])
                hits = [t for t in fitres["teams"]
                        if nn & norm_names(teams[t]["name"], teams[t]["slug"].replace("-", " "),
                                           teams[t]["full_name"] or "")]
                tid = hits[0] if len(hits) == 1 else None
            if tid is None or tid not in fitres["teams"]:
                missing.append(r["team"])
                continue
            pairs.append((float(r["composite"]), fitres["teams"][tid]["adj_em"]))
    if len(pairs) < 20:
        return None
    a = np.array(pairs)
    return {"n": len(pairs), "missing": missing, "spearman": round(spearman(a[:, 0], a[:, 1]), 3),
            "pearson": round(float(np.corrcoef(a[:, 0], a[:, 1])[0, 1]), 3),
            "date": REF_DATE.isoformat()}


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def table(rows: dict, title: str) -> list[str]:
    L = [f"**{title}**", "", "| | Games | MAE | RMSE | Log loss | Brier | Accuracy |",
         "| --- | --- | --- | --- | --- | --- | --- |"]
    for name, m in rows.items():
        if not m.get("n"):
            continue
        L.append(f"| {name} | {m['n']:,} | {m['mae']:.2f} | {m['rmse']:.2f} | {m['log_loss']:.4f} | "
                 f"{m['brier']:.4f} | {100 * m['accuracy']:.1f}% |")
    return L + [""]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="work/cbb.sqlite")
    ap.add_argument("--tune", type=int, required=True, help="tuning season id (2025 = 2024-25)")
    ap.add_argument("--test", type=int, required=True, help="test season id, never used to tune")
    ap.add_argument("--refit-every", type=int, default=3, help="game dates between refits in sweeps")
    ap.add_argument("--no-tune", action="store_true", help="evaluate default settings only")
    ap.add_argument("--out", default="reports/phase3")
    args = ap.parse_args(argv)
    log = lambda m: print(f"[{dt.datetime.now():%H:%M:%S}] {m}", file=sys.stderr, flush=True)  # noqa

    conn = db.connect(args.db)
    seasons = {}
    for sid in sorted({args.tune - 1, args.tune, args.test}):
        s = load_season(conn, sid)
        if s:
            seasons[sid] = s
            log(f"season {sid}: " + ", ".join(f"{d} {len(v['games'])} games" for d, v in s.items()))
    if args.tune not in seasons or args.test not in seasons:
        log("tuning and test seasons must both be loaded")
        return 2
    tune_prior = args.tune - 1 in seasons

    default = Params()
    if args.no_tune:
        best, history = default, []
    else:
        best, history = tune(seasons, args.tune, default, args.refit_every, log, tune_prior)

    # Final, daily-refit numbers: tuning season (in-sample for tuning) and test season.
    def full(prm: Params, sid: int):
        prev = None
        if sid - 1 in seasons:
            _, prev = run_season(seasons[sid - 1], prm, None, refit_every=10_000)
        return run_season(seasons[sid], prm, prev, refit_every=1)

    log("daily-refit evaluation of default and tuned settings")
    tune_def, _ = full(default, args.tune)
    tune_best, tune_final = full(best, args.tune)
    k = calibrate_sigma(tune_best)
    best = dataclasses.replace(best, sigma_inflate=round(best.sigma_inflate * k, 3))
    test_def, _ = full(default, args.test)
    test_best, _ = full(best, args.test)
    # Last season carried forward needs the tuning season's final ratings
    base = baselines(seasons[args.test], tune_best, tune_final)
    # Compare everything on exactly the same games (the model skips each season's first days,
    # and last season's ratings can't price teams that weren't in the division).
    common = {p["game_id"] for p in test_best} & {p["game_id"] for p in base["last_season"]}
    keep = lambda ps: [p for p in ps if p["game_id"] in common]  # noqa: E731
    test_def, test_best = keep(test_def), keep(test_best)
    base = {k: keep(v) for k, v in base.items()}

    home_edge = {}
    for div, f in (tune_final or {}).items():
        if f:
            h = f["h"] * (f["mu"] if f.get("scale") == "log" else 1.0)   # pts/100 per side
            home_edge[div] = {"per_side_per100": round(h, 2),
                              "margin_pts_per_game": round(2 * h * f["mu_t"] / 100, 2)}
    ref = None
    if args.test == REF_SEASON:
        prev = None
        if args.test - 1 in seasons:
            _, prev = run_season(seasons[args.test - 1], best, None, refit_every=10_000)
        ref = {"tuned": reference_check(conn, seasons[args.test], best, prev),
               "default": reference_check(conn, seasons[args.test], default, prev)}
    res = {
        "reference_composite": ref,
        "home_edge_end_of_tuning_season": home_edge,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "tune_season": args.tune, "test_season": args.test,
        "tuning_has_prior": tune_prior, "refit_every_in_sweeps": args.refit_every,
        "default_params": dataclasses.asdict(default), "tuned_params": dataclasses.asdict(best),
        "sigma_multiplier": k, "history": history,
        "tune": {"default": by_div(tune_def), "tuned": by_div(tune_best)},
        "test": {"default": by_div(test_def), "tuned": by_div(test_best),
                 "home_court": by_div(base["home_court"]),
                 "last_season": by_div(base["last_season"])},
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "backtest.json").write_text(json.dumps(res, indent=2))

    sname = lambda sid: f"{sid - 1}–{str(sid)[2:]}"  # noqa: E731
    L = [f"# Backtest: tune {sname(args.tune)}, test {sname(args.test)}", "",
         f"Generated {res['generated_at']}. Every prediction uses only games before its date. "
         f"Tuning sweeps refit every {args.refit_every} game dates; the numbers below refit daily. "
         f"The test season never influenced any setting.", ""]
    if not tune_prior:
        L += [f"Note: {sname(args.tune - 1)} isn't loaded, so the tuning season starts without a "
              f"prior and `prior_keep` was not tuned (left at {best.prior_keep}).", ""]
    L += ["## Settings", "", "| Setting | Default | Tuned |", "| --- | --- | --- |"]
    for f_ in dataclasses.fields(Params):
        L.append(f"| {f_.name} | {getattr(default, f_.name)} | {getattr(best, f_.name)} |")
    L += ["", f"Win-probability spread (sigma) multiplier from the tuning season: {k}.", ""]
    if home_edge:
        L += ["Home edge at the end of the tuning season (tuned settings): " + "; ".join(
            f"{d.upper()} {v['margin_pts_per_game']:+.1f} pts/game ({v['per_side_per100']:.2f}/100 per side)"
            for d, v in home_edge.items()), ""]
    for div in ("all",) + config.DIVISIONS:
        rows = {"Tuned model": res["test"]["tuned"].get(div, {}),
                "Default settings": res["test"]["default"].get(div, {}),
                "Baseline: last season's final ratings": res["test"]["last_season"].get(div, {}),
                "Baseline: home court only": res["test"]["home_court"].get(div, {})}
        L += table(rows, f"Test season {sname(args.test)}, {div.upper() if div != 'all' else 'all divisions'}")
    if ref and ref.get("tuned"):
        L += ["## D1 vs. the tournament composite (Selection Sunday 2026)", "",
              "Composite = 50% KenPom, 25% Torvik, 25% Massey, for the 68-team field "
              "(`data/reference/tournament-2026-composite.csv`). Our AdjEM as of the same date.", "",
              "| | Teams | Spearman (rank) | Pearson (value) |", "| --- | --- | --- | --- |"]
        for k in ("tuned", "default"):
            r = ref.get(k)
            if r:
                L.append(f"| {k.capitalize()} settings | {r['n']} | {r['spearman']:.3f} | {r['pearson']:.3f} |")
        if ref["tuned"]["missing"]:
            L.append(f"\nUnmatched names: {', '.join(ref['tuned']['missing'])}")
        L.append("")
    L += ["## Calibration (test season, all divisions, tuned model)", "",
          "| Predicted bin | Games | Predicted | Actual |", "| --- | --- | --- | --- |"]
    for c in res["test"]["tuned"]["all"]["calibration"]:
        L.append(f"| {c['bin']} | {c['n']:,} | {100 * c['predicted']:.1f}% | {100 * c['actual']:.1f}% |")
    L += ["", "## Tuning path", ""]
    for h in history:
        L.append(f"- {h['step']}: MAE {h['mae']:.3f}")
    (out / "backtest.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
