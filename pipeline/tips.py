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
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
