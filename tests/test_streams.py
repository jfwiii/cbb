import csv

from pipeline.streams import LIST, stream_for


def at(slug, conf, tv=None, neutral=0, tourney=None, division="d2"):
    return stream_for({"slug": slug, "conf_id": conf, "division": division}, tv, neutral, tourney)


def test_school_rows_override_or_inherit():
    assert at("harding", "gac") == {"name": "Harding Sports Network", "cost": "free", "url":
                                    "https://hardingsports.com/sports/2026/3/16/harding-sports-network.aspx"}
    tech = at("arkansas-tech", "gac")
    assert (tech["name"], tech["cost"]) == ("GAC Sports Network", "paid") and tech["url"].endswith("/arkansastech/")
    assert at("southwestern-okla", "gac")["cost"] is None      # its own stream, cost not confirmed
    assert at("ferris-st", "gliac")["name"] == "FloCollege"    # no row of its own


def test_d3():
    assert at("hope", "michigan-intercol. ath. assn.", division="d3")["cost"] == "free"      # no conference row
    assert at("emory", "uaa", division="d3")["cost"] == "paid"
    assert at("elmira", "empire-8", division="d3") == {
        "name": "Empire 8 Network", "url": "https://www.empire8network.com/elmira/", "cost": "free"}
    assert at("lyon", "sliac", division="d3") is None


def test_no_link_when_it_would_mislead():
    assert at("harding", "gac", tv="ESPN+") is None
    assert at("harding", "gac", neutral=1) is None
    assert at("harding", "gac", tourney="NCAA 1st round") is None
    assert at("alabama", "sec", division="d1") is None
    assert at("salem-intl", "dii-independent") is None
    assert at("gannon", "psac", tourney="PSAC quarterfinal")["cost"] is None


def test_list_is_well_formed():
    rows = list(csv.DictReader(open(LIST, newline="")))
    keys = [(r["conf_id"], r["team"]) for r in rows]
    assert len(keys) == len(set(keys))
    confs = {c for c, t in keys if not t}
    for r in rows:
        assert r["url"].startswith("https://") and r["cost"] in ("", "free", "paid")
        assert r["name"] or r["team"]
        assert r["name"] or r["conf_id"] in confs
