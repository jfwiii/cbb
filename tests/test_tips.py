"""Schedule-page parsing (pipeline/tips.py) and NCAA regions (pipeline/names.py)."""
import csv
import json

from pipeline import tips
from pipeline.names import CONF_FILE, conferences, team_region


def ld(*ev):
    return '<script type="application/ld+json">' + json.dumps(
        [{"name": n, "startDate": d} for n, d in ev]) + "</script>"


def test_events_home_side_with_at_in_the_school_name():
    ev = tips.parse_events(ld(("University of Texas at Tyler Vs Angelo State", "2027-01-01T15:00:00"),
                              ("University of Texas at Tyler At Angelo State", "2027-01-08T00:00:00"),
                              (" Vs University of New England", "2026-11-15T13:00:00")))
    assert [e["home"] for e in ev] == [True, False, True]
    assert [e["time"] for e in ev] == ["15:00", None, "13:00"]


def card(side, day, time):
    return (f'<div data-test-id="s-game-card-standard__root" class="x"><div data-test-id="s-stamp__root"><span> {side} </span></div>'
            f'<p class="a" data-test-id="s-game-card-standard__header-game-date"><!--[-->{day} <span>(Sat)</span></p>'
            f'<p data-test-id="s-game-card-standard__header-game-time"><span><svg><use href="#icon-time"></use></svg> {time}</span></p></div>')


def test_newer_layout_cards():
    ev = tips.parse_cards(card("vs", "Jan 2", "3:00 PM") + card("at", "Nov 14", "12 PM")
                          + card("vs", "Feb 24", "TBA") + card("vs", "Feb 25", "Noon") + card("vs", "Dec 5", "11:30 a.m."), 2027)
    assert [(e["date"], e["home"], e["time"]) for e in ev] == [
        ("2027-01-02", True, "15:00"), ("2026-11-14", False, "12:00"), ("2027-02-24", True, None),
        ("2027-02-25", True, "12:00"), ("2026-12-05", True, "11:30")]


def test_refusing_site_is_asked_once(monkeypatch):
    calls = []
    monkeypatch.setattr(tips, "fetch", lambda u: calls.append(u) or (403, ""))
    assert tips.school_page("example.edu", 2027) == (None, [])
    assert len(calls) == 1


def test_site_addresses_are_hosts():
    sites = tips.team_sites()
    assert sites["lyon"] == "lyonscots.com"
    assert all("://" not in s and s for s in sites.values())


def test_regions():
    assert team_region("st-olaf", "miac") == "Region 9"
    assert team_region("emory", "uaa") == "Region 6" and team_region("case", "uaa") == "Region 7"
    assert team_region("harding", "gac") == conferences()["gac"]["region"]
    with open(CONF_FILE.parent / "team_regions.csv") as fh:
        rows = list(csv.DictReader(fh))
    assert len({r["slug"] for r in rows}) == len(rows) == 17
