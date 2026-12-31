"""What the NCAA tournament matchup pages know about each team in the field: ratings, four
factors and shot mix with division ranks, and the main players. Written next to the bracket as
tournament/teams/{div}-{season}.json; the site builds its matchup notes from it
(site/lib/matchup.mjs), so any two teams in the field can be compared."""
from __future__ import annotations

FACTOR_GOOD = {"off": {"efg": True, "tov": False, "orb": True, "ftr": True, "tpar": True},
               "def": {"efg": False, "tov": True, "orb": False, "ftr": False, "tpar": True}}
SHOT_KEYS = ("rim_share", "rim_pct", "mid_share", "mid_pct", "three_share", "three_pct")
PLAYER_RANKS = {"bpm": True, "usg": True, "ts": True, "orb_pct": True, "drb_pct": True, "ast_pct": True,
                "blk_pct": True, "stl_pct": True, "pts_g": True, "tpm_g": True, "tp_pct": True}
RANK_MIN_PCT = 40          # share of the team's minutes a player needs to be ranked
RANK_TOP = 100             # ranks beyond this aren't worth a mention


def _ranks(values: dict, high_first: bool) -> dict:
    """{key: rank}, 1 = best (or highest)."""
    items = sorted(((k, v) for k, v in values.items() if v is not None), key=lambda kv: kv[1], reverse=high_first)
    return {k: i + 1 for i, (k, _) in enumerate(items)}


def _table(rows: dict, high_first: bool) -> dict:
    rk = _ranks(rows, high_first)
    return {t: [round(v, 1), rk[t]] for t, v in rows.items() if v is not None}


def _player(p: dict, ranks: dict) -> dict:
    g = p["g"] or 1
    r = lambda x: None if x is None else round(x, 1)
    out = {"id": p["player_id"], "name": p["name"], "cls": p["class"], "pos": p["position"], "ht": p["height"], "g": p["g"],
           "min": r(p["min"] / g), "min_pct": r(p["min_pct"]), "pts": r(p["pts"] / g),
           "reb": r((p["oreb"] + p["dreb"]) / g), "ast": r(p["ast"] / g), "stl": r(p["stl"] / g), "blk": r(p["blk"] / g),
           "tpm": r(p["tpm"] / g), "tpa": p["tpa"], "fta": p["fta"]}
    for k in ("ts", "usg", "tp_pct", "ft_pct", "orb_pct", "drb_pct", "ast_pct", "blk_pct", "stl_pct", "bpm", "obpm", "dbpm"):
        out[k] = r(p.get(k))
    rk = {k: v[p["player_id"]] for k, v in ranks.items() if v.get(p["player_id"], 999) <= RANK_TOP}
    if rk:
        out["rk"] = rk
    return out


def build(fit: dict, adjusted: dict, avg: dict, weights: dict, players: dict, shooting: dict,
          field: dict[str, int], through: str, n_players: int = 9) -> dict:
    """fit: ratings.load_fit; adjusted: {team: factor values, schedule-adjusted}; avg, weights:
    division averages and points per 100 possessions for each point of a factor; players:
    players.season_players with bpm; shooting: pbp_season.team_shooting; field: {slug: team_id}."""
    members = list(fit["teams"])
    rate = {k: _table({t: fit["teams"][t][k] for t in members}, hi)
            for k, hi in (("adj_em", True), ("adj_o", True), ("adj_d", False), ("adj_t", True))}
    fac = {side: {k: _table({t: adjusted[t][side].get(k) for t in members if adjusted.get(t)}, hi) for k, hi in good.items()}
           for side, good in FACTOR_GOOD.items()}
    ft = {}
    for t in members:
        a = sum(p["fta"] for p in players.get(t, []))
        ft[t] = 100 * sum(p["ftm"] for p in players.get(t, [])) / a if a else None
    ft = _table(ft, True)
    shot = {side: {k: _table({t: shooting[t][side].get(k) for t in members if t in shooting},
                             k.endswith("share") or side == "off") for k in SHOT_KEYS} for side in ("off", "def")}
    pool = [p for t in members for p in players.get(t, []) if (p["min_pct"] or 0) >= RANK_MIN_PCT]
    val = {"pts_g": lambda p: p["pts"] / (p["g"] or 1), "tpm_g": lambda p: p["tpm"] / (p["g"] or 1),
           "tp_pct": lambda p: p["tp_pct"] if p["tpa"] >= 2.5 * (p["g"] or 1) else None}
    ranks = {k: _ranks({p["player_id"]: val.get(k, lambda p, k=k: p.get(k))(p) for p in pool}, hi) for k, hi in PLAYER_RANKS.items()}
    mean = lambda side, k: (lambda v: round(sum(v) / len(v), 1) if v else None)([x[0] for x in shot[side][k].values()])
    teams = {}
    for slug, t in field.items():
        teams[slug] = {
            "em": rate["adj_em"].get(t), "o": rate["adj_o"].get(t), "d": rate["adj_d"].get(t), "t": rate["adj_t"].get(t), "ft": ft.get(t),
            "f": {s: {k: fac[s][k].get(t) for k in FACTOR_GOOD[s]} for s in ("off", "def")},
            "shots": {s: {k: shot[s][k].get(t) for k in SHOT_KEYS} for s in ("off", "def")} if t in shooting else None,
            "players": [_player(p, ranks) for p in sorted(players.get(t, []), key=lambda p: -p["min"])[:n_players] if (p["min_pct"] or 0) >= 8]}
    return {"through": through, "n": len(members), "mu": round(fit["mu"], 2), "mu_t": round(fit["mu_t"], 2), "sigma": round(fit["sigma"], 2),
            "avg": {**{k: round(avg[k], 1) for k in ("efg", "tov", "orb", "ftr", "tpar") if avg.get(k) is not None},
                    **{k: mean("off", k) for k in SHOT_KEYS}},
            "weights": {k: round(weights[k], 3) for k in ("efg", "tov", "orb", "ftr") if k in weights}, "teams": teams}
