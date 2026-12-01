"""D2/D3 tip times cross-checked against schools' own schedule pages (DESIGN.md, Phase 5).

ncaa.com sometimes lists placeholder or outdated tip times for D2/D3 games (Christian
Brothers @ Harding, 2026-11-28: listed 4:00 PM ET, the school had 7:00 PM CT). Most schools
publish their schedule on Sidearm or PrestoSports sites (data/team_sites.csv, from ncaa.com's
school pages). This module fetches the home team's schedule page and, where it names a
different time for the same game, the school's time wins.

    python -m pipeline.tips sample --teams harding,... --out DIR   # save raw pages (development)
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (compatible; cbb-schedule-check/1.0)"}
SITES = Path(__file__).resolve().parent.parent / "data/team_sites.csv"


def season_label(sid: int) -> str:
    return f"{sid - 1}-{str(sid)[2:]}"


def schedule_urls(site: str, sid: int) -> list[tuple[str, str]]:
    """(platform, url) candidates in the order tried."""
    lab = season_label(sid)
    return [
        ("sidearm", f"https://{site}/sports/mens-basketball/schedule/{lab}"),
        ("presto", f"https://{site}/sports/mbkb/{lab}/schedule"),
        ("sidearm", f"https://{site}/sports/mens-basketball/schedule"),
    ]


def team_sites() -> dict[str, str]:
    with open(SITES, newline="") as fh:
        return {r["slug"]: r["site"] for r in csv.DictReader(fh)}


def fetch(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, str(e)


# ---- time zones ----------------------------------------------------------------
STATE_TZ = {
    **{s: "America/New_York" for s in "CT DE DC FL GA IN KY ME MD MA MI NH NJ NY NC OH PA RI SC VT VA WV".split()},
    **{s: "America/Chicago" for s in "AL AR IL IA KS LA MN MS MO NE ND OK SD TN TX WI".split()},
    **{s: "America/Denver" for s in "CO ID MT NM UT WY".split()},
    **{s: "America/Los_Angeles" for s in "CA NV OR WA".split()},
    "AZ": "America/Phoenix", "AK": "America/Anchorage", "HI": "Pacific/Honolulu",
    "PR": "America/Puerto_Rico",
}
CITY_TZ = {   # split states: cities off their state's main zone
    **{f"{c}, TN": "America/New_York" for c in ("Knoxville", "Chattanooga", "Johnson City",
       "Jefferson City", "Cleveland", "Harrogate", "Greeneville", "Bristol", "Athens",
       "Maryville", "Collegedale", "Tusculum", "Kingsport", "Morristown", "Elizabethton")},
    **{f"{c}, KY": "America/Chicago" for c in ("Bowling Green", "Owensboro", "Murray",
       "Paducah", "Hopkinsville", "Madisonville")},
    **{f"{c}, IN": "America/Chicago" for c in ("Evansville", "Hammond", "Gary", "Whiting")},
    **{f"{c}, FL": "America/Chicago" for c in ("Pensacola", "Panama City")},
    **{f"{c}, NE": "America/Denver" for c in ("Chadron", "Scottsbluff")},
    **{f"{c}, SD": "America/Denver" for c in ("Spearfish", "Rapid City")},
    **{f"{c}, ND": "America/Denver" for c in ("Dickinson",)},
    **{f"{c}, TX": "America/Denver" for c in ("El Paso",)},
    **{f"{c}, ID": "America/Los_Angeles" for c in ("Lewiston", "Moscow", "Coeur d'Alene")},
    **{f"{c}, MI": "America/Chicago" for c in ("Ironwood", "Menominee")},
}


def zone_for(town: str | None) -> str | None:
    if not town:
        return None
    if town in CITY_TZ:
        return CITY_TZ[town]
    return STATE_TZ.get(town.rsplit(",", 1)[-1].strip())


# ---- schedule pages ---------------------------------------------------------------
def parse_events(body: str) -> list[dict]:
    """Schedule events from a page's schema.org data: {date, time or None, home, name}.
    Sidearm names games '<School> Vs <Opponent>' (home) or '<School> At <Opponent>' (away);
    a 00:00 start means the time isn't set."""
    import json
    import re
    out = []
    for b in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', body, re.S):
        try:
            d = json.loads(b)
        except ValueError:
            continue
        items = d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []
        for it in items:
            if not isinstance(it, dict) or not it.get("startDate"):
                continue
            name = it.get("name") or ""
            m = re.match(r"(\d{4}-\d{2}-\d{2})(?:T(\d{2}):(\d{2}))?", it["startDate"])
            if not m:
                continue
            hh, mm = m.group(2), m.group(3)
            home = bool(re.search(r"\bvs\.?\b", name, re.I)) and not re.search(r"\bat\b", name, re.I)
            out.append({"date": m.group(1), "name": name.strip(), "home": home,
                        "time": None if not hh or (hh == "00" and mm == "00") else f"{hh}:{mm}"})
    return out


def school_page(site: str, sid: int) -> tuple[str | None, list[dict]]:
    for plat, url in schedule_urls(site, sid):
        code, body = fetch(url)
        if code == 200 and len(body) > 5000:
            ev = parse_events(body)
            if ev:
                return url, ev
    return None, []


def check(conn, sid: int, today, days: int = 3, workers: int = 8, apply: bool = True,
          log=print) -> dict:
    """Compare ncaa.com tip times for upcoming D2/D3 home games with the home team's own
    schedule page; store each comparison in tip_checks and (apply) let school times win."""
    import concurrent.futures as cf
    import datetime as dt
    from zoneinfo import ZoneInfo
    from .names import team_towns
    sites = team_sites()
    towns = team_towns(conn)
    end = today + dt.timedelta(days=days)
    games = conn.execute(
        """SELECT g.game_id, g.date, g.home_id, g.tipoff_utc, t.slug FROM games g
           JOIN teams t ON t.team_id=g.home_id
           JOIN team_seasons ts ON ts.team_id=g.home_id AND ts.season_id=g.season_id
           WHERE g.season_id=? AND g.date BETWEEN ? AND ? AND g.status='scheduled'
             AND COALESCE(g.neutral,0)=0 AND ts.division IN ('d2','d3')""",
        (sid, today.isoformat(), end.isoformat())).fetchall()
    by_team = {}
    for g in games:
        by_team.setdefault(g["slug"], []).append(g)
    todo = {s: sites[s] for s in by_team if s in sites}
    pages = {}
    with cf.ThreadPoolExecutor(workers) as ex:
        for slug, res in zip(todo, ex.map(lambda s: school_page(todo[s], sid), todo)):
            pages[slug] = res
    stats = {"games": len(games), "teams": len(by_team), "with_site": len(todo),
             "pages": sum(1 for u, _ in pages.values() if u), "matched": 0, "tba": 0,
             "agree": 0, "differ": 0}
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    diffs = []
    for slug, (url, events) in pages.items():
        if not url:
            continue
        zone = zone_for(towns.get(by_team[slug][0]["home_id"]))
        if not zone:
            continue
        for g in by_team[slug]:
            same_day = [e for e in events if e["date"] == g["date"] and e["home"]]
            if len(same_day) != 1:
                continue
            e = same_day[0]
            stats["matched"] += 1
            if not e["time"]:
                stats["tba"] += 1
                continue
            local = dt.datetime.fromisoformat(f"{g['date']}T{e['time']}").replace(tzinfo=ZoneInfo(zone))
            school_utc = local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            ncaa = g["tipoff_utc"]
            gap = None
            if ncaa:
                gap = abs((dt.datetime.fromisoformat(ncaa.replace("Z", "+00:00")) -
                           local.astimezone(dt.timezone.utc)).total_seconds()) / 60
            differs = gap is None or gap >= 15
            stats["differ" if differs else "agree"] += 1
            if differs:
                diffs.append((g["date"], slug, ncaa, school_utc, e["time"], zone))
            conn.execute(
                """INSERT INTO tip_checks (game_id, ncaa_utc, school_utc, school_local, zone, url,
                     differs, checked_at) VALUES (?,?,?,?,?,?,?,?)
                   ON CONFLICT(game_id) DO UPDATE SET ncaa_utc=excluded.ncaa_utc,
                     school_utc=excluded.school_utc, school_local=excluded.school_local,
                     zone=excluded.zone, url=excluded.url, differs=excluded.differs,
                     checked_at=excluded.checked_at""",
                (g["game_id"], ncaa, school_utc, e["time"], zone, url, int(differs), now))
    conn.commit()
    if apply:
        apply_overrides(conn)
    log(f"tip times: {stats}")
    for d in diffs[:25]:
        log(f"  tip differs {d[0]} {d[1]}: ncaa {d[2]} vs school {d[4]} {d[5]} = {d[3]}")
    return stats


def apply_overrides(conn) -> int:
    """Re-apply school tip times after ingest (which rewrites tipoff_utc from ncaa.com)."""
    cur = conn.execute(
        """UPDATE games SET tipoff_utc = (SELECT school_utc FROM tip_checks t
             WHERE t.game_id=games.game_id)
           WHERE status='scheduled' AND game_id IN (SELECT game_id FROM tip_checks WHERE differs=1)""")
    conn.commit()
    return cur.rowcount


def cmd_check(args) -> int:
    import datetime as dt
    from . import config, db
    conn = db.connect(args.db)
    today = dt.date.fromisoformat(args.today) if args.today else config.today_et()
    check(conn, config.season_for(today), today, days=args.days, apply=not args.dry_run)
    return 0


def describe(slug: str, body: str) -> None:
    """Print what a schedule page offers (development aid: artifacts aren't reachable)."""
    import json
    import re
    blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', body, re.S)
    print(f"  {slug}: {len(blocks)} ld+json blocks")
    shown = 0
    for b in blocks:
        try:
            d = json.loads(b)
        except ValueError:
            print("   (unparseable ld+json)", b[:200].replace("\n", " "))
            continue
        items = d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []
        for it in items:
            if isinstance(it, dict) and "Event" in str(it.get("@type")) and shown < 3:
                print("   EVENT", json.dumps(it)[:700])
                shown += 1
    for m in list(re.finditer(r"schedule-game-time|game-time|data-game-time", body))[:2]:
        print("   HTML", re.sub(r"\s+", " ", body[max(0, m.start() - 300):m.start() + 400]))


def cmd_sample(args) -> int:
    sites = team_sites()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for slug in args.teams.split(","):
        site = sites.get(slug)
        if not site:
            print(f"{slug}: no site")
            continue
        for plat, url in schedule_urls(site, args.season):
            code, body = fetch(url)
            print(f"{slug}: {code} {len(body):>8} {url}")
            if code == 200 and len(body) > 5000:
                (out / f"{slug}--{plat}.html").write_text(body)
                describe(slug, body)
                break
            time.sleep(0.5)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sample")
    p.add_argument("--teams", required=True)
    p.add_argument("--season", type=int, default=2027)
    p.add_argument("--out", default="work/tips")
    p.set_defaults(fn=cmd_sample)
    p = sub.add_parser("check")
    p.add_argument("--db", default="work/cbb.sqlite")
    p.add_argument("--days", type=int, default=3)
    p.add_argument("--today")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_check)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
