"""The team-quality discount is one rule, shared by the Watch Score, Excitement and the site."""
import json
import re
import sqlite3
from pathlib import Path

from pipeline import watch


def test_discount_keeps_a_quarter_and_matches_the_site():
    assert watch.quality(1, 0) == .25 and watch.quality(1, 1) == 1 and abs(watch.quality(.8, .4) - .44) < 1e-9
    js = (Path(__file__).parents[1] / "site/lib/quality.mjs").read_text()
    assert float(re.search(r"Q_FLOOR = ([\d.]+)", js)[1]) == watch.Q_FLOOR


def test_reweight_moves_old_scores_once_and_only_this_season():
    conn = sqlite3.connect(":memory:")
    conn.executescript("CREATE TABLE games (game_id, season_id); CREATE TABLE watch_scores (game_id, score, components);"
                       "INSERT INTO games VALUES (1,2027),(2,2026),(3,2027);")
    k = {"close_good": .08, "c": .336, "q": .383, "style": .873, "stakes": 0.0, "why": {"bid": [0, .1, .05]}}
    for gid, comps in ((1, k), (2, k), (3, {})):
        conn.execute("INSERT INTO watch_scores VALUES (?,33.3,?)", (gid, json.dumps(comps)))
    assert watch.reweight(conn, 2027) == 1 and watch.reweight(conn, 2027) == 0
    rows = dict((g, (s, json.loads(c))) for g, s, c in conn.execute("SELECT * FROM watch_scores"))
    assert rows[1][0] == round(watch.scaled(36.89), 1) == 50.7 and rows[1][1] == {**k, "close_good": .181}
    assert rows[2] == (33.3, k) and rows[3] == (33.3, {})
