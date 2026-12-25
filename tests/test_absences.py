import sqlite3

from pipeline.absences import absences, find


def _p(s):
    return find([c == "x" for c in s])


def test_missing_and_back():
    assert _p("xxxx-") == ("out", 1) and _p("xxx--x---") == ("out", 3)
    assert _p("xx---") is None                      # two games played isn't enough to know
    assert _p("xxx" + "-" * 11) == ("out", 11) and _p("xxx" + "-" * 12) is None
    assert _p("xxx---x") == ("back", 3) and _p("xxx----xx") == ("back", 4)
    assert _p("xxx---xxx") is None and _p("xxx--x") is None
    assert _p("------x") == ("back", 6)             # a late season debut
    assert _p("xxxxx") is None and _p("") is None and _p("---") is None


def test_minutes_cutoff_and_order():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (game_id, season_id, date, status)")
    c.execute("CREATE TABLE player_game_box (game_id, team_id, player_id, minutes)")
    for g in range(1, 7):
        c.execute("INSERT INTO games VALUES (?,2027,?,'final')", (g, f"2026-12-0{g}"))
        for p, m, on in ((1, 30, g < 5), (2, 19, g < 5), (3, 25, g in (1, 2, 6)), (4, 35, True), (5, 33, g < 6)):
            c.execute("INSERT INTO player_game_box VALUES (?,9,?,?)", (g, p, m if on else 0))
    pl = {9: [{"player_id": p, "name": f"P{p}", "bpm": 1.26 if p < 5 else None} for p in range(1, 6)]}
    got = absences(c, 2027, pl)[9]
    assert [(n["name"], n["kind"], n["missed"], n["bpm"]) for n in got] == \
        [("P5", "out", 1, None), ("P1", "out", 2, 1.3), ("P3", "back", 3, 1.3)]
