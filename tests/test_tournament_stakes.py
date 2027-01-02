"""Stakes in conference and NCAA tournament games, and the 50-centered scale."""
import json
import sqlite3

import numpy as np
import pytest

from pipeline import bids, conf_tourney, db, watch


def test_scale():
    xs = np.linspace(0, 100, 401)
    ys = [watch.scaled(x) for x in xs]
    assert ys[0] == 0 and ys[-1] == 100 and all(b > a for a, b in zip(ys, ys[1:]))      # order never changes
    assert watch.scaled(36) == 50


def test_odds_close_on_selection_day_but_stakes_do_not():
    for div, day in bids.SELECTION.items():
        d = f"2027-{day}"
        assert not bids.open_for(div, d) and bids.open_for(div, d, last_day=True)
    assert not bids.open_for("d1", "2027-03-15", last_day=True)
    assert not bids.open_for("d1", "2026-03-15", last_day=True)          # no real formats that season


G = {"home_id": 1, "away_id": 2, "date": "2027-03-13", "home_win_prob": .6, "poss": 70, "total": 150, "game_id": 9}


def _score(monkeypatch, game_type, stakes):
    monkeypatch.setattr(watch, "expected_style", lambda *a: .5)
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE watch_scores (game_id PRIMARY KEY, score, components, tags, computed_at)")
    watch._score(conn, {**G, "game_type": game_type}, {"teams": {1: {}, 2: {}}}, {"em_pct": {1: .9, 2: .9}}, None, {9: stakes}, {}, "x")
    return json.loads(conn.execute("SELECT components FROM watch_scores").fetchone()[0])


def test_ncaa_games_get_full_stakes(monkeypatch):
    k = _score(monkeypatch, "ncaa", {})
    assert k["stakes"] == 1 and k["ncaa"]
    assert _score(monkeypatch, "regular", {})["stakes"] == 0


def test_a_final_between_two_sure_things_still_matters(monkeypatch):
    sure = {"bid": ((.01, 1, .99), (.02, 1, .98)), "ct": ((1, 1, 0), (1, 1, 0))}
    k = _score(monkeypatch, "conf_tourney", sure)
    assert k["stakes"] == 1 and set(k["why"]) == {"ct"}


def test_the_title_and_the_bid_it_brings_count_once(monkeypatch):
    k = _score(monkeypatch, "conf_tourney", {"bid": ((.2, .2, 0), (.1, .1, 0)), "ct": ((.2, .2, 0), (.1, .1, 0))})
    assert k["stakes"] == pytest.approx(.2 / .35, abs=.001) and set(k["why"]) == {"bid"}


def test_rivals_meeting_in_the_nit_are_not_in_their_conference_tournament(monkeypatch):
    conn = db.connect(":memory:")
    monkeypatch.setattr(conf_tourney, "load", lambda sid, div: {"c": {"teams": 8, "start": "2027-03-09"}} if div == "d1" else {})
    for t in (1, 2):
        conn.execute("INSERT INTO teams (team_id, slug, name) VALUES (?,?,?)", (t, f"t{t}", f"T{t}"))
        conn.execute("INSERT INTO team_seasons (team_id, season_id, division, conf_id) VALUES (?,2027,'d1','c')", (t,))
    for i, d in enumerate(("2027-03-01", "2027-03-14", "2027-03-23")):
        conn.execute("INSERT INTO games (game_id, season_id, date, home_id, away_id, is_conference, status, source, source_game_id, updated_at) "
                     "VALUES (?,2027,?,1,2,1,'final','x',?,'x')", (i, d, str(i)))
    conn.execute("UPDATE games SET home_seed=1, away_seed=4 WHERE game_id=2")        # the NIT seeds its teams too
    conf_tourney.tag(conn, 2027)
    assert [r[0] for r in conn.execute("SELECT game_type FROM games ORDER BY game_id")] == ["regular", "conf_tourney", "regular"]
