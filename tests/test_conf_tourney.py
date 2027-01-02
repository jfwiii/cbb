import csv

import numpy as np

from pipeline import bids, conf_tourney as ct, season_sim
from tests.test_bids import _season

SIMS = 4000
FMT = {"teams": 6, "first": "high", "semis": "high", "final_site": "high", "reseed": False}


def _play(fmt, n=6, real=(), strength=None, edge=0.0):
    s = np.zeros((n, SIMS)) if strength is None else np.repeat(np.array(strength, float)[:, None], SIMS, 1)
    seeds = np.repeat(np.arange(n)[:, None], SIMS, 1)
    games = []
    champ, second = ct.play({**FMT, **fmt}, seeds, s, edge, 10.0, np.random.default_rng(1), list(real),
                            lambda x, y, w, live: games.append((x, y, live)))
    return np.bincount(champ, minlength=n) / SIMS, second, games


def test_every_conference_has_a_usable_format():
    for div, n in (("d1", 32), ("d2", 23), ("d3", 43)):
        formats = ct.load(2027, div)
        assert len(formats) == n
        for c, f in formats.items():
            if c in bids.REGULAR_SEASON_BID:
                assert f["teams"] == 0
                continue
            sites = {*f["first"].split("/"), f["semis"], f["final_site"]}
            assert f["start"] and all(s in ("high", "top", "neutral") or s.startswith("host:") for s in sites), c
            if f.get("entry", "").startswith("["):
                assert sorted(x for x in ct.slots(f["teams"], f["entry"]) if x >= 0) == list(range(f["teams"])), c
            elif f.get("entry"):
                assert sum(map(int, f["entry"].split("/"))) == f["teams"], c
            else:
                assert f["teams"] + int(f["byes"]) in (4, 8, 16), c
            assert f["start"][5:] < bids.SELECTION[div] and (f["final"] or "") <= bids.SELECTION[div], c
            assert ct.describe(f, "X").endswith("."), c


def test_byes_of_different_lengths():
    o = ct.slots(12, "6/3/1/2")
    assert len(o) == 32 and sorted(x for x in o if x >= 0) == list(range(12))
    assert {(x, y) for x, y in zip(o[::2], o[1::2]) if y >= 0} == {(6, 11), (7, 10), (8, 9)}
    p, _, games = _play({"teams": 12, "entry": "6/3/1/2"}, 12)
    assert sum(live.sum() for *_, live in games) == 11 * SIMS
    for seed, share in ((0, 1 / 4), (2, 1 / 8), (3, 1 / 16), (11, 1 / 32)):
        assert abs(p[seed] - share) < .03
    seeds = ct.seed(np.repeat(np.linspace(.9, .1, 12)[:, None], SIMS, 1), np.arange(12), 12,
                    [(9, 8, True)], np.random.default_rng(1), "6/3/1/2")
    assert (np.sort(seeds, axis=0) == np.arange(12)[:, None]).all()


def test_an_odd_bracket_written_out():
    big_sky = "[[[1,[9,[10,11]]],[4,5]],[[2,[7,8]],[3,6]]]"
    p, _, games = _play({"teams": 11, "entry": big_sky}, 11)
    assert sum(live.sum() for *_, live in games) == 10 * SIMS
    for s, share in ((0, 1 / 8), (5, 1 / 8), (7, 1 / 16), (8, 1 / 16), (10, 1 / 32)):
        assert abs(p[s] - share) < .02
    p = _play({"teams": 11, "entry": big_sky}, 11, [(9, 10, False), (6, 7, False), (8, 10, True)])[0]
    assert p[9] == p[10] == p[6] == 0 and p[0] > .1 and p[2] > .1


def test_reseeding_with_five_teams_left():
    # Horizon League: 10 v 11, five games, then the two worst seeds left play for the last semifinal spot
    p, _, games = _play({"teams": 11, "entry": "2/9/0", "reseed": True, "semis": "neutral",
                         "final_site": "neutral", "first": "high/high/neutral"}, 11, strength=[400 * (11 - i) for i in range(11)])
    assert p[0] == 1 and sum(live.sum() for *_, live in games) == 10 * SIMS
    assert [(int(x[0]), int(y[0])) for x, y, live in games if live.all()] == \
        [(9, 10), (0, 9), (3, 6), (4, 5), (1, 8), (2, 7), (3, 4), (0, 3), (1, 2), (0, 1)]


def test_byes_in_words():
    say = lambda n, e="": ct.describe({**FMT, "teams": n, "entry": e, "status": ""}).split(";")[0].split(", ")[1:]
    assert say(8) == [] and say(10) == ["top 6 get byes"] and say(11, "2/9/0") == ["top 9 get byes"]
    assert say(8, "4/2/2") == ["top 2 go straight to the semifinals"]
    assert say(18, "4/6/4/4") == ["top 4 go straight to the quarterfinals"]


def test_long_byes_survive_the_early_rounds():
    real = [(6, 11, True), (7, 10, True), (8, 9, True), (3, 8, True), (4, 7, False), (5, 6, False)]
    p = _play({"teams": 12, "entry": "6/3/1/2"}, 12, real)[0]
    assert abs(p[0] - .25) < .03 and abs(p[2] - .125) < .03 and p[4] == 0


def test_a_campus_round_before_a_neutral_site():
    fmt = {"teams": 12, "first": "high/neutral", "semis": "neutral", "final_site": "neutral"}
    p = _play(fmt, 12, edge=30)[0]
    assert abs(p[0] - 1 / 8) < .03 and p[4] > 2 * p[11] and abs(p[4] - 1 / 8) < .03


def test_byes_are_worth_a_round():
    p, _, games = _play({})
    assert abs(p[0] - .25) < .03 and abs(p[5] - .125) < .03
    assert sum(live.sum() for *_, live in games) == 5 * SIMS


def test_host_and_neutral_sites():
    flat = _play({"semis": "neutral", "final_site": "neutral", "first": "neutral", "teams": 4}, 4, edge=8)[0]
    top = _play({"semis": "top", "final_site": "top", "teams": 4}, 4, edge=8)[0]
    host = _play({"semis": "host:x", "final_site": "host:x", "teams": 4, "host": 3}, 4, edge=8)[0]
    assert abs(flat[0] - .25) < .03 and top[0] > .5 and host[3] > .5
    assert abs(top[1] - top[2]) < .03            # at the top seed's gym the others get no edge


def test_reseeding_gives_the_top_seed_the_worst_team_left():
    _, _, games = _play({"reseed": True})
    x, y, _ = games[4]                           # the first semifinal
    assert (x == 0).all() and set(np.unique(y)) == {3, 4, 5}
    _, _, games = _play({"reseed": False})
    assert set(np.unique(games[4][1])) == {3, 4}


def test_real_results_replace_simulated_ones():
    p, _, games = _play({}, real=[(3, 4, False), (2, 5, True), (0, 4, False)])
    assert p[0] == p[3] == p[5] == 0 and abs(p[4] - .5) < .03
    p, second, _ = _play({}, real=[(3, 4, True), (2, 5, True), (0, 3, True), (1, 2, True), (0, 1, False)])
    assert p[1] == 1 and (second == 0).all()


def test_seeds_follow_the_real_first_round():
    pct = np.repeat(np.array([.9, .8, .5, .5, .5, .5, .1])[:, None], SIMS, 1)
    s = ct.seed(pct, np.arange(7), 6, [(5, 2, None), (4, 3, None)], np.random.default_rng(1))
    assert {tuple(x) for x in s[2:].T} <= {(5, 4, 3, 2, 6), (4, 5, 2, 3, 6)}
    s = ct.seed(np.full((7, SIMS), .5), np.arange(7), 4, [(0, 3, None), (1, 2, None)], np.random.default_rng(1))
    assert (s[:4] < 4).all()                     # the real field, although all seven are tied


def test_teams_that_never_appear_drop_out_after_round_two():
    # the file says six teams; the real tournament had four, and one semifinal is still to come
    p, _, _ = _play({}, real=[(2, 5, True), (3, 4, True), (0, 3, False), (0, 2, None)][:3])
    assert p[1] == 0 and p[2] + p[3] == 1


def test_the_team_that_plays_on_won():
    games = [("02-28", 1, 3, True), ("02-26", 1, 2, False), ("02-26", 3, 4, None), ("02-24", 2, 5, True)]
    assert ct.settle(games) == [(2, 5, True), (1, 2, True), (3, 4, True), (1, 3, True)]


def _formats(tmp_path, monkeypatch, start="03-02"):
    with open(tmp_path / "conference-tournaments-2027-d1.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["conf_id", "teams", "start", "first", "semis", "final_site", "reseed"])
        w.writerows([f"c{i}", 4, start, "high", "high", "high", ""] for i in range(8))
    load = ct.load
    monkeypatch.setattr(ct, "load", lambda sid, div, folder=None: load(sid, div, tmp_path))


def test_tournament_games_stay_out_of_the_regular_season(tmp_path, monkeypatch):
    _formats(tmp_path, monkeypatch)
    monkeypatch.setitem(bids.FIELD, "d1", 14)
    monkeypatch.setitem(bids.BUBBLE_RANK, "d1", 14)
    conn, fit = _season()
    for i, (h, a, hs, st) in enumerate([(1, 25, 60, "final"), (9, 17, 80, "final"), (9, 25, None, "scheduled")]):
        conn.execute("INSERT INTO games (game_id, season_id, date, home_id, away_id, neutral, status, home_score, "
                     "away_score, is_conference, source, source_game_id, updated_at) "
                     "VALUES (?,2027,?,?,?,0,?,?,?,1,'x',?,'x')",
                     (900 + i, f"2027-03-0{2 + i // 2}", h, a, st, hs, 70 if hs else None, str(900 + i)))
    assert ct.tag(conn, 2027) == 3
    out = season_sim.simulate(conn, 2027, "d1", fit, "2027-03-03", {}, np.random.default_rng(1), sims=1000, regions={},
                              horizon={902}, stakes=(stakes := {}))
    assert min(stakes[902]["ct"])[0] > 0.99                         # a final: one of them wins the tournament
    assert max(stakes[902]["bid"])[0] > 0.9                         # winner takes the bid; the loser is far from an at-large
    assert out[1]["cproj_w"] == 3 and out[1]["left"] == 0 and out[1]["title"] == 1
    b = {t: out[t]["bid"] for t in (1, 9, 17, 25)}
    assert b[1]["ct"] == {"in": 1.0, "win": 0.0} and b[1]["auto"] == 0 and b[17]["ct"]["win"] == 0
    assert abs(b[9]["ct"]["win"] + b[25]["ct"]["win"] - 1) < 1e-6


def test_no_automatic_bid(tmp_path, monkeypatch):
    _formats(tmp_path, monkeypatch)
    monkeypatch.setitem(bids.NO_AUTO, 2027, {"c0"})
    conn, fit = _season()
    out = season_sim.simulate(conn, 2027, "d1", fit, "2027-01-01", {}, np.random.default_rng(1), sims=500, regions={})
    assert out[1]["bid"]["auto"] is None and out[1]["bid"]["ct"]["win"] > 0
    assert out[2]["bid"]["auto"] == out[2]["bid"]["ct"]["win"] > 0
