from pipeline import seeds

F8 = {"teams": 8, "entry": "4/2/2", "reseed": False}
# 2026 Big West: 1-2 by record, 3-5 tied, 6-7 tied, then the 8
PCT = dict(zip("IHFNDSVC", (.75, .70, .60, .60, .60, .55, .55, .50)))


def test_infer_uses_pairings_to_break_ties():
    first = [("03-11", "C", "D", None), ("03-11", "V", "S", None)]
    got = seeds.infer(PCT, F8, first)
    assert got["D"] == 5 and got["C"] == 8 and "S" not in got        # 6 v 7 doesn't say which is which
    later = [("03-11", "C", "D", False), ("03-11", "V", "S", True), ("03-12", "N", "D", True),
             ("03-12", "F", "V", True), ("03-13", "I", "N", True), ("03-13", "H", "F", True)]
    got = seeds.infer(PCT, F8, later)
    assert {t: got.get(t) for t in "IHFND"} == {"I": 1, "H": 2, "F": 3, "N": 4, "D": 5}


def test_infer_stays_silent_when_the_bracket_does_not_fit():
    assert seeds.infer(PCT, F8, [("03-11", "I", "H", None)]) == {}
    assert seeds.infer(PCT, F8, []) == {}
    assert seeds.infer(PCT, {**F8, "teams": 4, "entry": ""}, [("1", "C", "D", None), ("1", "V", "S", None), ("1", "I", "H", None)]) == {}


def test_listed_drops_conflicts():
    games = [(1, 2, 5, 8), (3, 1, 4, 5), (4, 3, 1, 4), (9, 8, 5, 6), (8, 2, 6, 7)]
    assert seeds.listed(games) == {3: 4, 4: 1, 8: 6}        # 1 and 9 share the 5; 2 was listed twice


def bracket(div):
    t = lambda s, n=None: {"seoname": s, "seed": n}
    g = lambda p, sec, to, *teams: {"bracketPositionId": p, "sectionId": sec, "victorBracketPositionId": to, "contestId": 1000 + p, "teams": list(teams)}
    return {"championships": [{"regions": [{"sectionId": 1, "title": ""}, {"sectionId": 2, "title": " EAST"}], "games": {
        "d1": [g(101, 1, 201, t("a", 16), t("b", 16)), g(201, 2, 301, t("c", 1), t("a", 16)), g(301, 2, 401)],
        "d2": [g(101, 1, 201, t("a", 1), t("b", 8)), g(201, 2, 301, t("a", 1)), g(301, 3, 401), g(401, 4, 501, t("a", 1), t("z", 2))],
        "d3": [g(101, 1, 201, t("a"), t("b"))]}[div]}]}


def test_ncaa_games():
    d1 = seeds.ncaa_games(bracket("d1"), "d1", {})
    assert (d1["1101"]["round"], d1["1101"]["region"], d1["1101"]["seeds"]) == ("Opening Round", "East", {"a": 16, "b": 16})
    assert (d1["1201"]["round"], d1["1201"]["region"]) == ("Round of 64", "East")
    d2 = seeds.ncaa_games(bracket("d2"), "d2", {"a": "South Central", "b": "South Central"})
    assert (d2["1201"]["region"], d2["1401"]["region"], d2["1401"]["seeds"]["z"]) == ("South Central", None, 2)
    d3 = seeds.ncaa_games(bracket("d3"), "d3", {"a": "Region 1"})
    assert d3["1101"] == {"name": "NCAA Tournament", "round": "First Round", "region": None, "seeds": {}}
    assert seeds.ncaa_games(None, "d1", {}) == {}
