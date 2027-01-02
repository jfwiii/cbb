"""Where to watch D2 and D3 games that aren't on TV: the home school's stream.

data/streams.csv is kept by hand and checked before each season. A row without a team is the
conference's stream; a team's row fills in its own page, and its own name and cost if they differ.
Some conferences have only school rows. "link on X's schedule": the school's links change every game.
Cost is free, paid or blank (not confirmed). Sources: reports/phase5/watch-links.md.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

LIST = Path(__file__).resolve().parent.parent / "data/streams.csv"


@lru_cache(maxsize=1)
def streams() -> dict[tuple[str, str], dict]:
    with open(LIST, newline="") as fh:
        return {(r["conf_id"], r["team"]): r for r in csv.DictReader(fh)}


def stream_for(home: dict, tv: str | None, neutral, tourney: str | None) -> dict | None:
    """{name, url, cost} for a game at `home` (slug, conf_id, division), or None: on TV, at a neutral
    site, in the NCAA tournament, or nobody listed. Conference tournaments can be sold separately, so
    they never say free."""
    if tv or neutral or home.get("division") not in ("d2", "d3") or (tourney or "").startswith("NCAA"):
        return None
    conf = streams().get((home.get("conf_id"), ""))
    own = streams().get((home.get("conf_id"), home.get("slug")))
    if not (conf or own):
        return None
    r = own if own and own["name"] else {**(conf or {}), "url": (own or conf)["url"]}
    cost = r["cost"] or None
    return {"name": r["name"], "url": r["url"], "cost": None if tourney and cost == "free" else cost}
