"""Late-night tips belong to the evening before their Eastern calendar date."""
import datetime as dt

from pipeline import db, ingest

CASES = [  # town, listed date, tip (UTC), status, espn_id, expected date
    ("Honolulu, HI", "2026-12-23", "2026-12-23T05:00:00Z", "final", None, "2026-12-22"),
    ("Honolulu, HI", "2027-01-13", "2027-01-13T05:00:00Z", "scheduled", None, "2027-01-12"),
    ("San Jose, CA", "2026-11-23", "2026-11-23T05:00:00Z", "final", None, "2026-11-22"),
    ("Manhattan, KS", "2026-11-25", "2026-11-25T05:30:00Z", "final", None, "2026-11-24"),
    ("High Point, NC", "2026-11-02", "2026-11-02T05:00:00Z", "final", "9", "2026-11-01"),
    ("High Point, NC", "2027-02-02", "2027-02-02T05:00:00Z", "scheduled", None, "2027-02-02"),
    ("San Jose, CA", "2027-01-02", "2027-01-02T08:00:00Z", "scheduled", None, "2027-01-02"),
    ("Houston, TX", "2026-12-30", "2026-12-30T06:00:00Z", "scheduled", None, "2026-12-30"),
    ("Honolulu, HI", "2026-12-20", "2026-12-21T03:00:00Z", "final", None, "2026-12-20"),
]


def _db():
    conn = db.connect(":memory:")
    for i, (town, day, tip, status, espn, _) in enumerate(CASES, 1):
        for t in (2 * i, 2 * i + 1):
            conn.execute("INSERT INTO teams (team_id, slug, name) VALUES (?,?,?)", (t, f"t{t}", f"T{t}"))
        q = ("INSERT INTO games (game_id, season_id, date, listed_date, tipoff_utc, home_id, away_id, "
             "status, venue, neutral, espn_id, source, source_game_id, updated_at) "
             "VALUES (?,2027,?,?,?,?,?,?,?,0,?,?,?,'x')")
        conn.execute(q, (i, day, day, tip, 2 * i, 2 * i + 1, status, None, espn, "ncaa", str(i)))
        # an ordinary earlier home game gives the team its town
        conn.execute(q, (100 + i, "2026-11-15", "2026-11-15", "2026-11-16T00:00:00Z", 2 * i, 2 * i + 1,
                         "final", f"Arena, {town}", None, "ncaa", str(100 + i)))
    return conn


def test_late_games_move_to_their_evening():
    conn = _db()
    assert ingest.fix_dates(conn) == sum(c[1] != c[5] for c in CASES)
    got = [conn.execute("SELECT date FROM games WHERE game_id=?", (i,)).fetchone()[0]
           for i in range(1, len(CASES) + 1)]
    assert got == [c[5] for c in CASES]
    assert ingest.fix_dates(conn) == 0          # stable when run again


def test_moved_game_returns_when_the_tip_changes():
    conn = _db()
    ingest.fix_dates(conn)
    conn.execute("UPDATE games SET tipoff_utc='2027-01-14T03:00:00Z' WHERE game_id=2")
    ingest.fix_dates(conn, dt.date(2027, 1, 13))
    assert conn.execute("SELECT date FROM games WHERE game_id=2").fetchone()[0] == "2027-01-13"
