import datetime as dt

from pipeline import config, db, watch


def test_played_games_keep_their_pregame_score(monkeypatch):
    conn = db.connect(":memory:")
    monkeypatch.setattr(config, "today_et", lambda: dt.date(2027, 1, 10))
    conn.execute("INSERT INTO model_meta (season_id, division, date, model_version, mu, h, mu_t, sigma, n_games) "
                 "VALUES (2027,'d1','2027-01-10',?,100,1.5,70,11,9)", (watch.MODEL_VERSION,))
    for t in (1, 2):
        conn.execute("INSERT INTO teams (team_id, slug, name) VALUES (?,?,?)", (t, f"t{t}", f"T{t}"))
        conn.execute("INSERT INTO team_seasons (team_id, season_id, division, conf_id) VALUES (?,2027,'d1','c')", (t,))
    for gid, date, status in ((1, "2027-01-09", "final"), (2, "2027-01-09", "final"),
                              (3, "2027-01-10", "scheduled"), (4, "2027-01-09", "scheduled")):
        conn.execute("INSERT INTO games (game_id, season_id, date, home_id, away_id, status, source, "
                     "source_game_id, updated_at) VALUES (?,2027,?,1,2,?,'x',?,'x')", (gid, date, status, str(gid)))
    for gid in (1, 3, 4):
        conn.execute("INSERT INTO watch_scores (game_id, score, components, tags, computed_at) VALUES (?,50,'{}','[]','x')", (gid,))
    seen = []
    monkeypatch.setattr(watch, "TeamStyle", lambda *a: None)
    monkeypatch.setattr(watch, "load_fit", lambda *a: {"teams": {}})
    monkeypatch.setattr(watch, "style_profiles", lambda *a: {"good": 1})
    monkeypatch.setattr(watch, "title_stakes", lambda *a, **k: {})
    monkeypatch.setattr(watch, "bid_stakes", lambda *a, **k: {})
    monkeypatch.setattr(watch, "_score", lambda conn, g, *a: seen.append(g["game_id"]) or True)
    watch.run(conn, 2027, {"d1": {"teams": {}}}, log=lambda *a: None)
    assert sorted(seen) == [2, 3]        # unscored final, and today's game
