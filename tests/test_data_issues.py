"""Fast games count, a game listed twice counts once, and the weekly recheck only ever improves things."""
import datetime as dt

from pipeline import db, ingest

TODAY = dt.date(2027, 1, 2)


def _db(rows):
    conn = db.connect(":memory:")
    for t in range(1, 9):
        conn.execute("INSERT INTO teams (team_id, slug, name) VALUES (?,?,?)", (t, f"t{t}", f"T{t}"))
        conn.execute("INSERT INTO team_seasons (team_id, season_id, division) VALUES (?,2027,'d3')", (t,))
    for i, (h, a, status, hs, as_, tip) in enumerate(rows, 1):
        conn.execute("INSERT INTO games (game_id, season_id, date, listed_date, listed_in, tipoff_utc, home_id, away_id, status, home_score, "
                     "away_score, source, source_game_id, updated_at) VALUES (?,2027,'2026-12-01','2026-12-01','d3',?,?,?,?,?,?,'ncaa',?,'x')",
                     (i, tip, h, a, status, hs, as_, str(i)))
    return conn


def _box(conn, gid, poss, **q):
    g = conn.execute("SELECT * FROM games WHERE game_id=?", (gid,)).fetchone()
    for t, o, p in ((g["home_id"], g["away_id"], g["home_score"]), (g["away_id"], g["home_id"], g["away_score"])):
        conn.execute("INSERT INTO team_game_box (game_id, team_id, opp_id, pts, minutes, poss) VALUES (?,?,?,?,40,?)", (gid, t, o, p, poss))
    q = {"has_box": 1, "box_totals_match": 1, "player_box_complete": 1, "poss_ok": 1, "has_pbp": 1, "issues": None, **q}
    conn.execute(f"INSERT INTO game_quality (game_id, {', '.join(q)}) VALUES (?{',?' * len(q)})", (gid, *q.values()))


def _status(conn):
    return [r[0] for r in conn.execute("SELECT status FROM games ORDER BY game_id")]


def test_fast_games_count_and_impossible_ones_do_not():
    conn = _db([(1, 2, "final", 120, 110, None), (3, 4, "final", 37, 34, None)])
    _box(conn, 1, 108, poss_ok=0, issues="possessions/40 = 108.0; player box incomplete")
    _box(conn, 2, 30, poss_ok=0, issues="possessions/40 = 30.0")
    ingest.finalize(conn, {2027})
    got = [tuple(r) for r in conn.execute("SELECT ok_for_ratings, issues FROM game_quality ORDER BY game_id")]
    assert got == [(1, "player box incomplete"), (0, "possessions/40 = 30.0")]


def test_a_game_listed_twice_counts_once():
    conn = _db([(1, 2, "final", 61, 81, None), (2, 1, "final", 81, 61, None),           # sides swapped; the second has more data
                (3, 4, "final", 70, 60, None), (3, 4, "scheduled", None, None, None),    # a leftover listing
                (5, 6, "scheduled", None, None, "2026-12-01T22:00:00Z"), (5, 6, "scheduled", None, None, "2026-12-02T01:30:00Z"),
                (7, 8, "final", 70, 60, None), (7, 8, "final", 55, 50, None)])           # really two games
    _box(conn, 1, 70, player_box_complete=0)
    for g in (2, 3, 7, 8):
        _box(conn, g, 70)
    ingest.finalize(conn, {2027})
    assert _status(conn) == ["missing", "final", "final", "missing", "missing", "scheduled", "final", "final"]
    assert [r[0] for r in conn.execute("SELECT ok_for_ratings FROM game_quality ORDER BY game_id")][1:] == [1, 1, 0, 0]


class Fake:
    def __init__(self, box_status=200, pts=(70, 60), listed=("1",)):
        self.a = (box_status, pts, listed)

    def scoreboard(self, div, d):
        return 200, [{"gameID": g, "gameState": "final", "home": {"score": "70"}, "away": {"score": "60"}} for g in self.a[2]]

    def boxscore(self, gid):
        return self.a[0], {}

    def pbp(self, gid):
        return 502, None, None


def _recheck(monkeypatch, client, conn):
    line = {"fgm": 25, "fga": 60, "tpm": 5, "tpa": 20, "ftm": 15, "fta": 20, "oreb": 10, "dreb": 20, "tov": 12}
    monkeypatch.setattr(ingest, "parse_boxscore", lambda b: {s: {"team": {**line, "pts": p}, "players": []}
                                                             for s, p in zip(("home", "away"), client.a[1])})
    monkeypatch.setattr(ingest, "fix_dates", lambda *a: 0)
    stored = []
    monkeypatch.setattr(ingest, "ingest_game", lambda *a, **k: stored.append((a[3], k["bundle"])) or True)
    return ingest.recheck(conn, client, ingest.RunState(), TODAY, 2027), stored


def _bad():
    conn = _db([(1, 2, "final", 70, 60, None)])
    _box(conn, 1, 70, box_totals_match=0)
    conn.execute("UPDATE game_quality SET ok_for_ratings=0, has_pbp=0")
    return conn


def test_recheck_stores_only_improvements(monkeypatch):
    with monkeypatch.context() as m:
        assert _recheck(m, Fake(), _bad())[1] == [("1", "2026-12-01r0102")]      # its own archive file, not the day's
    with monkeypatch.context() as m:
        assert _recheck(m, Fake(pts=(70, 59)), _bad())[1] == []                  # still wrong
    with monkeypatch.context() as m:
        assert _recheck(m, Fake(box_status=502), _bad())[1] == []


def test_recheck_is_weekly_and_finds_late_finals(monkeypatch):
    conn = _db([(1, 2, "scheduled", None, None, None), (3, 4, "scheduled", None, None, None)])
    n, stored = _recheck(monkeypatch, Fake(), conn)
    assert n == {"games": 2, "fixed": 0, "late": 1, "dropped": 1} and len(stored) == 1
    assert _status(conn)[1] == "missing"
    assert _recheck(monkeypatch, Fake(), conn)[0] is None
