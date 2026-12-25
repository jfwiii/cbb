import json
from pathlib import Path

import numpy as np
import pytest

from pipeline import availability
from pipeline import tournament as T


def fake_d1():
    confs = [f"c{i}" for i in range(32)]
    conf, em, bids = {}, {}, {}
    for i in range(160):
        s = f"t{i}"
        conf[s], em[s] = confs[i % 32], 30 - i * 0.3
        bids[s] = {"auto": 0.6 if i < 32 else 0.1, "al": max(0, 1 - i / 100), "wab": 10 - i * 0.1}
    return bids, conf, em


def test_projected_d1_bracket_has_76_teams_and_12_opening_games():
    bids, conf, em = fake_d1()
    b = T.project("d1", bids, conf, em, {}, 76)
    opening = [g for g in b["games"].values() if g["round"] == 0]
    assert len(b["seeds"]) == 76 and len(opening) == 12 and len(b["games"]) == 75
    kinds = [{s in b["autos"] for _, s in g["slots"]} for g in opening]
    assert kinds.count({True}) == 6 and kinds.count({False}) == 6       # never one of each
    fed = [v for g in b["games"].values() for k, v in g["slots"] if k == "w"]
    assert len(fed) == len(set(fed)) == 74                              # every winner goes to one place
    first = [g for g in b["games"].values() if g["round"] == 1]
    for g in first:                                                     # 1 v 16 ... 8 v 9
        s = [b["seeds"][v if k == "t" else b["games"][v]["slots"][0][1]] for k, v in g["slots"]]
        assert sum(s) == 17


def test_simulation_counts_every_slot_once_and_respects_results():
    bids, conf, em = fake_d1()
    b = T.project("d1", bids, conf, em, {}, 76)
    idx = {s: i for i, s in enumerate(b["seeds"])}
    st = np.array([em[s] * 0.7 for s in b["seeds"]])
    r = T.simulate(b["games"], idx, st, 11.5, 0, np.random.default_rng(1), sims=2000)["reach"]
    assert np.allclose(r[:, 1:].sum(0), [64, 32, 16, 8, 4, 2, 1])
    g = b["games"][101]
    g["won"], g["teams"] = g["slots"][1][1], [v for _, v in g["slots"]]
    r = T.simulate(b["games"], idx, st, 11.5, 0, np.random.default_rng(1), sims=2000)["reach"]
    assert 0 < r[idx[g["won"]], 1] < 1                                  # before the round: not known yet
    r = T.simulate(b["games"], idx, st, 11.5, 0, np.random.default_rng(1), sims=2000, now=True)["reach"]
    assert r[idx[g["won"]], 1] == 1


@pytest.mark.parametrize("name,games", [("d1-2026", 67), ("d2-2026", 63)])
def test_saved_tournaments(name, games):
    o = json.loads((T.ROOT / "tournament" / f"{name}.json").read_text())
    assert o["finished"] and len(o["games"]) == games
    last = max(o["games"], key=lambda g: g["pos"])
    for s in o["stages"]:
        assert abs(sum(r[-1] for r in s["odds"]) - 1) < 0.01
        assert all(s["odds"][i][-1] == 0 for i in s["out"])             # nobody comes back
        assert s["odds"][last["won"]][-1] > 0


def test_d2_last_eight_are_reseeded_by_rating():
    games = {p: T._game(p, 0, f"R{p}", [("t", f"a{p}"), ("t", f"b{p}")]) for p in range(301, 309)}
    for j, (a, b) in enumerate(((0, 7), (3, 4), (1, 6), (2, 5))):
        games[401 + j] = T._game(401 + j, 1, None, [("r", a), ("r", b)])
    slugs = [f"{x}{p}" for x in "ab" for p in range(301, 309)]
    idx = {s: i for i, s in enumerate(slugs)}
    st = np.array([100.0 - 5 * i for i in range(8)] + [-900.0] * 8)     # the a's always win
    r = T.simulate(games, idx, st, 11.0, 0, np.random.default_rng(1), sims=50, tau=0.0)
    n = len(idx)
    assert [divmod(int(r["meet"][p].argmax()), n) for p in (401, 402, 403, 404)] == [(0, 7), (3, 4), (1, 6), (2, 5)]


def test_availability_file_is_checked(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("season,team,player,status,from,until,source,note\n2027,duke,X,hurt,2027-03-10,,espn,\n")
    with pytest.raises(ValueError):
        availability.load(2027, f)
    f.write_text("season,team,player,status,from,until,source,note\n2027,duke,X,out,2027-03-10,,espn,\n")
    assert len(availability.load(2027, f)) == 1 and availability.load(2026, f) == []
    availability.load(2027)                                             # the real file parses
