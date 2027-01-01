"""Display names: conference full/short names (data/conferences.csv) and team home towns
(the most common city among a team's home games, from ncaa.com venue strings)."""
from __future__ import annotations

import collections
import csv
import sqlite3
from functools import lru_cache
from pathlib import Path

CONF_FILE = Path(__file__).resolve().parent.parent / "data/conferences.csv"


@lru_cache(maxsize=1)
def conferences() -> dict[str, dict]:
    if not CONF_FILE.exists():
        return {}
    with open(CONF_FILE, newline="") as fh:
        return {r["conf_id"]: {"short": r["short"], "name": r["name"], "mid": r.get("mid") or None,
                               "region": r.get("region") or None}
                for r in csv.DictReader(fh)}


def conf_short(conf_id: str | None) -> str | None:
    if not conf_id:
        return None
    return conferences().get(conf_id, {}).get("short") or conf_id.upper()


def conf_name(conf_id: str | None) -> str | None:
    if not conf_id:
        return None
    return conferences().get(conf_id, {}).get("name") or conf_id.upper()


def conf_mid(conf_id: str | None) -> str | None:
    """Middle-length name for tables ("Mid-America IAA"); the full name when it's short."""
    c = conferences().get(conf_id or "", {})
    return c.get("mid") or c.get("name")


def conf_region(conf_id: str | None) -> str | None:
    """NCAA region shared by the whole conference (every D2 one, and all in D3 but the UAA and C2C)."""
    return conferences().get(conf_id or "", {}).get("region")


@lru_cache(maxsize=1)
def _team_regions() -> dict[str, str]:
    with open(CONF_FILE.parent / "team_regions.csv", newline="") as fh:
        return {r["slug"]: r["region"] for r in csv.DictReader(fh)}


def team_region(slug: str | None, conf_id: str | None) -> str | None:
    """A team's NCAA region. D3 follows the prechampionship manual; the UAA, C2C and independents
    are split school by school (data/team_regions.csv)."""
    return _team_regions().get(slug or "") or conf_region(conf_id)


def team_towns(conn: sqlite3.Connection) -> dict[int, str]:
    """{team_id: 'City, ST'} from venues of non-neutral home games (venue = 'Arena, City, ST')."""
    counts = collections.defaultdict(collections.Counter)
    for r in conn.execute("SELECT home_id, venue FROM games WHERE venue IS NOT NULL "
                          "AND COALESCE(neutral, 0) = 0 AND status = 'final'"):
        parts = [p.strip() for p in r[1].split(",")]
        if len(parts) >= 3 and len(parts[-1]) == 2:
            counts[r[0]][f"{parts[-2]}, {parts[-1]}"] += 1
    return {t: c.most_common(1)[0][0] for t, c in counts.items()}
