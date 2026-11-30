"""Display names and nicknames for team pages (data/teams.csv: full_name, nickname).

ncaa.com's short names abbreviate ("South Fla.", "Alas. Anchorage"). That's right for long
tables, but team and game headers have room for the full form ("South Florida") and the
nickname ("Bulls"). This is a refresh tool, run by hand now and then; the result is committed
in teams.csv. Each run recomputes every NCAA team's names; hand corrections go in OVERRIDES.

Sources, in order:
  full_name: ESPN's team "location" for teams matched to ESPN; otherwise the ncaa.com short
             name with its abbreviations spelled out.
  nickname:  the "Nickname" on the team's ncaa.com school page; otherwise ESPN's team name.

    python -m pipeline.team_names --db work/cbb.sqlite [--cache DIR]
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

import requests

from .crosswalk import TEAMS_COLS, names_agree, norm_names

UA = {"User-Agent": "Mozilla/5.0 (compatible; cbb-names/1.0)"}
ESPN_TEAM = ("https://site.api.espn.com/apis/site/v2/sports/basketball/"
             "mens-college-basketball/teams/{}")
ESPN_ALL = ("https://site.api.espn.com/apis/site/v2/sports/basketball/"
            "mens-college-basketball/teams?limit=1000")
NCAA_SCHOOL = "https://www.ncaa.com/schools/{}"

# ncaa.com short-name abbreviations, spelled out (whole words only).
ABBR = {
    "St.": "State", "Fla.": "Florida", "Ga.": "Georgia", "Ala.": "Alabama", "Ark.": "Arkansas",
    "Ariz.": "Arizona", "Calif.": "California", "Cal.": "California", "Colo.": "Colorado",
    "Conn.": "Connecticut", "Del.": "Delaware", "Ill.": "Illinois", "Ind.": "Indiana",
    "Kan.": "Kansas", "Ky.": "Kentucky", "La.": "Louisiana", "Mass.": "Massachusetts",
    "Md.": "Maryland", "Mich.": "Michigan", "Minn.": "Minnesota", "Miss.": "Mississippi",
    "Mo.": "Missouri", "Mont.": "Montana", "Neb.": "Nebraska", "Nev.": "Nevada",
    "Okla.": "Oklahoma", "Ore.": "Oregon", "Pa.": "Pennsylvania", "Tenn.": "Tennessee",
    "Tex.": "Texas", "Va.": "Virginia", "Vt.": "Vermont", "Wash.": "Washington",
    "Wis.": "Wisconsin", "Wyo.": "Wyoming", "Alas.": "Alaska", "Mt.": "Mount",
    "Univ.": "University", "Col.": "College", "Inst.": "Institute", "Tech.": "Tech",
    "Int'l": "International", "So.": "Southern", "Southeast.": "Southeastern",
    "Southwest.": "Southwestern", "Northwest.": "Northwestern", "Northeast.": "Northeastern",
    "Ga": "Georgia", "N.C.": "North Carolina", "S.C.": "South Carolina", "N.M.": "New Mexico",
    "N.Y.": "New York", "Fort": "Fort", "Ft.": "Fort", "Chris.": "Christian", "Sci.": "Science",
    "Wesleyan": "Wesleyan", "Bapt.": "Baptist", "U.": "University", "Dom.": "Dominguez",
    "Sch.": "School", "Jeff.": "Jefferson",
    "East.": "Eastern", "Me.": "Maine", "Atl.": "Atlantic", "Pitt.": "Pittsburgh",
    "N.H.": "New Hampshire",
}
ABBR["Chris."] = "Christopher"   # ncaa.com's "Chris. Newport"

# Hand corrections, by ncaa.com short name: the common name where ESPN's differs.
OVERRIDES = {
    "Penn": "Penn", "Southern California": "Southern California",
    "Washington Col.": "Washington College", "Southeastern La.": "Southeastern Louisiana",
    "Southwestern (TX)": "Southwestern (TX)", "MUW": "Mississippi University for Women",
    "CCNY": "City College of New York", "UCCS": "Colorado-Colorado Springs",
    "UTRGV": "UT Rio Grande Valley", "Batten": "Batten",
    "UAH": "Alabama-Huntsville",
    "CSUSB": "Cal State San Bernardino",
    "CMS": "Claremont-Mudd-Scripps",
    "CUI": "Concordia Irvine",
    "DBU": "Dallas Baptist",
    "MCLA": "Massachusetts College of Liberal Arts",
    "MSOE": "Milwaukee School of Engineering",
    "UMSV": "Mount Saint Vincent", "Mt. St. Mary (NY)": "Mount Saint Mary (NY)",
}


def expand(short: str) -> str:
    """'South Fla.' -> 'South Florida'; 'St. Cloud St.' -> 'St. Cloud State'. A leading
    'St.' (Saint) stays, as do parenthetical qualifiers like '(NY)'."""
    words = short.split()
    out = []
    for i, w in enumerate(words):
        if w.startswith("("):
            out.append(w)
            continue
        if w == "St." and (i == 0 or words[i - 1] in ("Mt.", "Mount")):
            out.append(w)          # Saint
            continue
        parts = w.split("-")
        out.append("-".join(
            part if (part == "St." and j == len(parts) - 1 and j > 0 and i < len(words) - 1)
            else ABBR.get(part, part)               # "Concordia-St. Paul": Saint
            for j, part in enumerate(parts)))
    return " ".join(out)


def _flat(x: str) -> str:
    return re.sub(r"[^a-z0-9]", "", x.lower())


def _get(url: str, cache: Path, name: str, as_json: bool):
    p = cache / name
    if p.exists():
        txt = p.read_text()
    else:
        for attempt in range(3):
            try:
                r = requests.get(url, headers=UA, timeout=30)
                if r.status_code == 404:
                    txt = ""
                    break
                r.raise_for_status()
                txt = r.text
                break
            except requests.RequestException:
                if attempt == 2:
                    return None
                time.sleep(2 + 3 * attempt)
        p.write_text(txt)
        time.sleep(0.4)
    if not txt:
        return None
    return json.loads(txt) if as_json else txt


def ncaa_nickname(page: str | None) -> str | None:
    if not page:
        return None
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    t = re.sub(r"<[^>]+>", "\n", t)
    lines = [ln.strip() for ln in html.unescape(t).splitlines() if ln.strip()]
    for i, ln in enumerate(lines[:-1]):
        if ln == "Nickname":
            nick = lines[i + 1]
            return None if nick in ("Colors", "Conference") else nick
    return None


def keep_qualifier(ncaa_short: str, espn_loc: str) -> str:
    """ESPN drops some disambiguators ('Miami' for Miami (FL)); keep ncaa.com's."""
    m = re.search(r"\s(\([^)]*\))$", ncaa_short)
    if m and "(" not in espn_loc:
        base = ncaa_short[:m.start()]
        if _flat(espn_loc) in (_flat(base), _flat(expand(base))):
            return f"{espn_loc} {m.group(1)}"
    return espn_loc


def display_name(r: dict, et: dict | None) -> tuple[str, str]:
    """(full name, source) for a teams.csv row and its ESPN team, if any."""
    if r["name"] in OVERRIDES:
        return OVERRIDES[r["name"]], "override"
    exp = expand(r["name"])
    loc = (et or {}).get("location")
    if loc:
        ours = norm_names(r["name"], r["slug"].replace("-", " "), r.get("char6") or "")
        theirs = norm_names(loc, et.get("shortDisplayName", ""), et.get("abbreviation", ""))
        if names_agree(ours, theirs):
            if _flat(loc) == _flat(exp):
                return exp, "expanded"          # same words; keep ncaa.com's punctuation
            return keep_qualifier(r["name"], loc), "espn"
    return exp, "expanded"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="work/cbb.sqlite")
    ap.add_argument("--csv", default="data/teams.csv")
    ap.add_argument("--cache", default="work/names-cache")
    args = ap.parse_args(argv)
    cache = Path(args.cache)
    (cache / "espn").mkdir(parents=True, exist_ok=True)
    (cache / "ncaa").mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(args.db)
    espn_id = {tid: key for key, tid in conn.execute(
        "SELECT source_key, team_id FROM team_aliases WHERE source='espn'")}

    espn = {}
    allj = _get(ESPN_ALL, cache, "espn_all.json", True) or {}
    for t in allj.get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", []):
        espn[t["team"]["id"]] = t["team"]

    rows = list(csv.DictReader(open(args.csv, newline="")))
    cols = TEAMS_COLS if "nickname" in TEAMS_COLS else TEAMS_COLS + ["nickname"]
    stats = {"nick_ncaa": 0, "nick_espn": 0}
    for i, r in enumerate(rows):
        if r.get("kind", "ncaa") != "ncaa":
            continue
        tid = int(r["team_id"])
        et = None
        eid = espn_id.get(tid)
        if eid and r["name"] not in OVERRIDES:
            et = espn.get(eid)
            if et is None:
                j = _get(ESPN_TEAM.format(eid), cache / "espn", f"{eid}.json", True)
                et = (j or {}).get("team")
        page = _get(NCAA_SCHOOL.format(r.get("ncaa_key") or r["slug"]), cache / "ncaa",
                    f"{r.get('ncaa_key') or r['slug']}.html", False)
        r["full_name"], src = display_name(r, et)
        stats[src] = stats.get(src, 0) + 1
        if True:
            bad = lambda x: not x or _flat(x) == _flat(r["full_name"])  # noqa: E731
            nick = ncaa_nickname(page)
            if not bad(nick):
                stats["nick_ncaa"] += 1
            elif et and not bad(et.get("name")):
                nick = et["name"]
                stats["nick_espn"] += 1
            else:
                nick = None
            r["nickname"] = nick or ""
        if i % 100 == 0:
            print(f"{i}/{len(rows)} {r['name']} -> {r['full_name']} / {r['nickname']}",
                  file=sys.stderr, flush=True)
    with open(args.csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") or "" for c in cols})
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    sys.exit(main())
