"""Play-by-play parser and box-score reconciliation (DESIGN.md, Phase 5).

ncaa.com serves one normalized text vocabulary for every division ("X makes two point
layup (Y assists)", "Subbing in for Team-Player", ...), but the feed has quirks the parser
has to undo:

  * Most plays appear twice: plain, then again with the assist or steal attached; misses
    reappear with the name run into the verb ("Isaiah Mosesmisses three point jump shot").
  * The team on an event isn't reliable: fouls and stolen turnovers sit under the other
    team. Players are placed on a team by matching names to the game's box-score rosters.
  * Every rebound is labelled "defensive"; offensive ones are recovered from whose shot
    was missed.
  * Made free throws aren't listed (misses are); they're inferred from score changes that
    no field goal explains.

Points always come from the running score, which is reliable. A game reconciles when the
final score and both teams' FGM and 3PM match the box score, and FGA and 3PA are within one
(the feed drops the occasional missed shot and rebound, mostly putback attempts; rebounds
therefore always come from the box score).

    python -m pipeline.pbp --db work/cbb.sqlite --bundles DIR [--season 2026] [--out report.json]
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import math
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

PERIOD_SEC = {1: 1200, 2: 1200}          # men's halves; overtimes are 5 minutes
OT_SEC = 300

SHOT_RE = re.compile(
    r"^(?P<who>.+?) (?P<res>makes|misses) (?P<pts>two|three) point "
    r"(?P<kind>[a-z][a-z \-]*?)(?: \((?P<ast>.+?) assists\))?$")
FT_RE = re.compile(r"^(?P<who>.+?) (?P<res>makes|misses) (?P<kind>regular|technical|flagrant|"
                   r"[a-z]+) free throw(?: (?P<n>\d) of (?P<of>\d))?")
REB_RE = re.compile(r"^(?P<who>.+?) (?P<kind>offensive|defensive|deadball|dead ball)? ?rebound")
TOV_RE = re.compile(r"^(?P<who>.+?) turnover(?: \((?P<kind>[^)]*)\))?(?: \((?P<stl>.+?) steals\))?")
FOUL_RE = re.compile(r"^(?P<who>.+?) (?P<kind>personal|shooting|offensive|technical|flagrant[ \d]*|"
                     r"loose ball|[a-z ]+?) foul(?: \((?P<drawn>.+?) draws the foul\))?")
BLK_RE = re.compile(r"^(?P<who>.+?) blocks (?P<shooter>.+?)'s? (?P<pts>two|three) point "
                    r"?(?P<kind>[a-z][a-z \-]*)?")
SUB_RE = re.compile(r"^Subbing (?P<dir>in|out) for (?P<rest>.+)$")
# Second format (2024-25 and 2025-26 at times): "Layup MISSED by Pepperdine's Danilo Dozic".
BY_RE = re.compile(r"^(?P<act>[A-Za-z0-9 ]+?)(?P<miss> MISSED)?\s+by (?P<rest>.+)$")
BY_SHOTS = {"jumper": (2, "jumper"), "2 pointer": (2, "jumper"), "3 pointer": (3, "three"),
            "layup": (2, "rim"), "slam dunk": (2, "rim"), "dunk": (2, "rim"),
            "tip in": (2, "rim"), "tip-in": (2, "rim"), "hook shot": (2, "jumper"),
            "alley oop": (2, "rim")}
DEAD_BALL_RE = re.compile(r"gets a rebound from a dead ball", re.I)
JUMP_RE = re.compile(r"^(?P<a>.+?) vs (?P<b>.+?) \((?P<team>.+?) gains possess?ion\)")
GLUED_RE = re.compile(r"(?<=[A-Za-z.'\)])(makes|misses) ")        # "Mosesmisses" -> "Moses misses"
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def loose_key(name: str) -> str:
    """Key without generational suffixes, which feeds include or drop at random."""
    name = name.strip()
    if "," in name and name.count(",") == 1:
        last, first = name.split(",")
        name = f"{first} {last}"
    words = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in name.replace(".", " ").split()]
    return "".join(w for w in words if w and w not in SUFFIXES)


def last_key(name: str) -> str:
    words = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in name.replace(",", " , ").split()]
    if "," in words:                         # LAST,FIRST
        words = words[:words.index(",")]
    words = [w for w in words if w and w not in SUFFIXES and w != ","]
    return words[-1] if words else ""

RIM = ("layup", "dunk", "tip", "alley", "putback", "finger roll")


def by_player(rest: str) -> str:
    """'Northern Colo.'s Ariik Mawien' / 'Pepperdine 's Danilo Dozic' -> the player's name."""
    i = rest.rfind("'s ")
    return rest[i + 3:].strip() if i >= 0 else rest.strip()


def shot_zone(pts: str, kind: str) -> str:
    if pts == "three":
        return "three"
    return "rim" if any(k in kind for k in RIM) else "jumper"


def key(name: str) -> str:
    """Comparable player key: 'LAST,FIRST' is flipped, then letters/digits only."""
    name = name.strip()
    if "," in name and name.count(",") == 1:
        last, first = name.split(",")
        name = f"{first} {last}"
    return re.sub(r"[^a-z0-9]", "", name.lower())


def clock_sec(clock: str) -> int | None:
    m = re.match(r"^(\d+):(\d+)", clock or "")
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


@dataclass
class Roster:
    """Players of one team in one game, from the box score."""
    side: str
    team_id: int
    players: dict = field(default_factory=dict)       # key -> player_id
    starters: set = field(default_factory=set)        # player ids
    by_last: dict = field(default_factory=dict)       # last-name key -> [player ids]
    seo: set = field(default_factory=set)             # ncaa.com slugs for this team
    loose: dict = field(default_factory=dict)          # key without suffix -> player_id

    def add(self, pid: int, name: str, starter: bool):
        self.players[key(name)] = pid
        self.loose[loose_key(name)] = pid
        self.by_last.setdefault(last_key(name), []).append(pid)
        if starter:
            self.starters.add(pid)

    def find(self, name: str, last_name_ok: bool = False) -> int | None:
        k = key(name)
        if k in self.players:
            return self.players[k]
        lk = loose_key(name)                      # "Dennis Johnson III" vs "Dennis Johnson"
        if lk in self.loose:
            return self.loose[lk]
        if last_name_ok:                          # nicknames: "Cam Palesse" vs "Cameron Palesse"
            ids = self.by_last.get(last_key(name), [])
            if len(ids) == 1:
                return ids[0]
        return None


def rosters_for(conn: sqlite3.Connection, game_id: int) -> dict[str, Roster] | None:
    g = conn.execute("SELECT home_id, away_id FROM games WHERE game_id=?", (game_id,)).fetchone()
    if not g:
        return None
    out = {"home": Roster("home", g[0]), "away": Roster("away", g[1])}
    for r in conn.execute(
            """SELECT b.team_id, b.player_id, p.name, b.starter FROM player_game_box b
               JOIN players p USING (player_id) WHERE b.game_id=?""", (game_id,)):
        side = "home" if r[0] == g[0] else "away"
        out[side].add(r[1], r[2], bool(r[3]))
    for side in out:
        out[side].seo = {r[0] for r in conn.execute(
            "SELECT source_key FROM team_aliases WHERE source='ncaa' AND team_id=?",
            (out[side].team_id,))}
    return out


def flipped(pbp: dict, rosters: dict[str, Roster]) -> bool:
    """True when the feed's home team is our away team (it happens, mostly at neutral sites)."""
    for t in pbp.get("teams") or []:
        if t.get("isHome") and t.get("seoname"):
            return t["seoname"] in rosters["away"].seo and t["seoname"] not in rosters["home"].seo
    return False


def _events(pbp: dict, flip: bool = False):
    """Flatten periods into (period, clock_sec, elapsed_sec, home_score, away_score, is_home,
    text) with glued names repaired."""
    elapsed_base = 0
    for per in pbp.get("periods") or []:
        n = per.get("periodNumber") or 1
        length = PERIOD_SEC.get(n, OT_SEC)
        for e in per.get("playbyplayStats") or []:
            text = (e.get("eventDescription") or e.get("homeText") or e.get("visitorText") or "").strip()
            glued = bool(re.search(r"[A-Za-z.')](makes|misses) ", text))
            text = GLUED_RE.sub(r" \1 ", text).replace("  ", " ")
            cs = clock_sec(e.get("clock"))
            hs, vs, is_home = e.get("homeScore"), e.get("visitorScore"), bool(e.get("isHome"))
            if flip:
                hs, vs, is_home = vs, hs, not is_home
            yield (n, cs, elapsed_base + (length - cs if cs is not None else 0),
                   hs, vs, is_home, text, glued)
        elapsed_base += length


def parse_game(pbp: dict, rosters: dict[str, Roster]) -> dict:
    """Structured events and per-team totals for one game."""
    side_of = {}
    for side, r in rosters.items():
        for pid in r.players.values():
            side_of[pid] = side

    def who(name: str, fallback: str | None):
        if name.lower().startswith("team"):
            return fallback, None
        for side in ("home", "away"):
            pid = rosters[side].find(name)
            if pid is not None:
                return side, pid
        # last name alone, only if it's unique across both rosters
        hits = [(s, rosters[s].find(name, last_name_ok=True)) for s in ("home", "away")]
        hits = [(s, p) for s, p in hits if p is not None]
        if len(hits) == 1:
            return hits[0]
        return fallback, None

    ev = []
    unknown = collections.Counter()
    seen = {}                                    # dedupe key -> index in ev
    last_miss_side = None
    dead_ball = False      # the last miss was a free throw with more to come: no live rebound
    n_reb = n_shot = 0     # a repeat only counts as a duplicate with no rebound/shot between
    flip = flipped(pbp, rosters)
    all_text = " ".join(e.get("eventDescription") or "" for per in pbp.get("periods") or []
                        for e in per.get("playbyplayStats") or [])
    # Feeds that label offensive rebounds get believed; the current one labels every
    # rebound "defensive", so offensive ones are inferred from the last miss.
    trust_reb_labels = bool(re.search(r"offensive rebound", all_text, re.I))
    for n, cs, el, hs, vs, is_home, text, glued in _events(pbp, flip):
        col = "home" if is_home else "away"
        base = {"period": n, "clock": cs, "elapsed": el, "home_score": hs, "away_score": vs,
                "raw": text}
        if DEAD_BALL_RE.search(text):
            last_miss_side, dead_ball = None, False
            continue
        m = BY_RE.match(text)
        if m and ("'s " in m["rest"]):
            act = re.sub(r"\s+", " ", m["act"].strip().lower())
            missed = bool(m["miss"])
            name = by_player(m["rest"])
            side, pid = who(name, col)
            # this format repeats some plays too; a repeat of the same play by the same player in
            # the same second is a copy (misses only if no rebound came between)
            k = ("by", n, cs, act, key(name), missed, n_reb if missed else 0)
            if k in seen and act not in ("assist", "steal"):
                continue
            seen[k] = len(ev)
            team_part = m["rest"][:m["rest"].rfind("'s ")].strip() if "'s " in m["rest"] else ""
            if act in BY_SHOTS and pid is None and key(name) == key(team_part):
                continue      # a shot credited to the team itself: box scores leave it out
            if act in BY_SHOTS:
                pts, zone = BY_SHOTS[act]
                if act == "jumper":
                    # "Jumper" covers 2s and 3s: makes get their value from the score below,
                    # misses stay unknown
                    pts, zone = None, "jumper_or_three"
                ev.append({**base, "type": "shot", "side": side, "player_id": pid,
                           "made": not missed, "pts": pts, "zone": zone, "kind": act,
                           "assist": None, "by_format": True})
                n_shot += 1
                dead_ball = False
                if missed:
                    last_miss_side = side
            elif act == "free throw":
                ev.append({**base, "type": "ft", "side": side, "player_id": pid,
                           "made": not missed, "kind": "regular"})
                if missed:
                    last_miss_side = side
            elif act in ("offensive rebound", "defensive rebound"):
                ev.append({**base, "type": "reb", "side": side, "player_id": pid,
                           "offensive": act.startswith("offensive"), "team_reb": pid is None,
                           "dead_ball": False})
                n_reb += 1
                last_miss_side = None
            elif act == "assist":                 # credit the latest make by that team
                for prev in reversed(ev[-6:]):
                    if prev["type"] == "shot" and prev["made"] and prev["side"] == side:
                        prev["assist"] = pid
                        break
            elif act == "steal":
                for prev in reversed(ev[-4:]):
                    if prev["type"] == "tov":
                        prev["steal"] = pid
                        break
            elif act == "block":
                ev.append({**base, "type": "block", "side": side, "player_id": pid})
            elif act in ("turnover", "offensive turnover"):
                ev.append({**base, "type": "tov", "side": side, "player_id": pid,
                           "kind": act, "steal": None})
            elif act.endswith("foul"):
                ev.append({**base, "type": "foul", "side": side, "player_id": pid,
                           "kind": act.replace(" foul", ""), "drawn": None})
            else:
                unknown[f"by:{act}"] += 1
            continue
        m = SHOT_RE.match(text)
        if m:
            side, pid = who(m["who"], col)
            # The feed's second copy of a play has the name glued on ("Mosesmisses ..."):
            # drop it when its plain twin is here, keep it when the twin is missing.
            twin = ("twin", n, cs, key(m["who"]), m["res"], m["pts"])
            if glued and twin in seen:
                continue
            # Two makes by one player in one second can't happen; two misses can (putback
            # attempts), but only with a rebound in between.
            k = ("shot", n, cs, key(m["who"]), m["res"], m["pts"],
                 n_reb if m["res"] == "misses" else 0)
            rec = {**base, "type": "shot", "side": side, "player_id": pid,
                   "made": m["res"] == "makes", "pts": 3 if m["pts"] == "three" else 2,
                   "zone": shot_zone(m["pts"], m["kind"]), "kind": m["kind"],
                   "assist": who(m["ast"], side)[1] if m["ast"] else None}
            if k in seen:                        # duplicate: keep the richer copy
                if rec["assist"] and not ev[seen[k]]["assist"]:
                    ev[seen[k]]["assist"] = rec["assist"]
                continue
            seen[k] = len(ev)
            seen[twin] = len(ev)
            ev.append(rec)
            n_shot += 1
            dead_ball = False
            if not rec["made"]:
                last_miss_side = side
            continue
        m = FT_RE.match(text)
        if m:
            side, pid = who(m["who"], col)
            k = ("ft", n, cs, key(m["who"]), m["res"], m["n"], m["of"])
            if k in seen:
                continue
            seen[k] = len(ev)
            ev.append({**base, "type": "ft", "side": side, "player_id": pid,
                       "made": m["res"] == "makes", "kind": m["kind"]})
            if m["res"] == "misses":
                last_miss_side = side
                dead_ball = bool(m["n"] and m["of"] and m["n"] != m["of"])
            continue
        m = BLK_RE.match(text)
        if m:
            side, pid = who(m["who"], None)
            ev.append({**base, "type": "block", "side": side, "player_id": pid})
            # Some feeds log a blocked shot only as the block: add the miss if it's absent.
            ssd, spid = who(m["shooter"], None)
            kind = (m["kind"] or "").strip()
            twin = ("twin", n, cs, key(m["shooter"]), "misses", m["pts"])
            if twin not in seen and ssd is not None:
                seen[twin] = len(ev)
                seen[("shot", n, cs, key(m["shooter"]), "misses", m["pts"], n_reb)] = len(ev)
                ev.append({**base, "type": "shot", "side": ssd, "player_id": spid, "made": False,
                           "pts": 3 if m["pts"] == "three" else 2,
                           "zone": shot_zone(m["pts"], kind), "kind": kind, "assist": None,
                           "from_block": True})
                n_shot += 1
                last_miss_side = ssd
                dead_ball = False
            continue
        m = REB_RE.match(text)
        if m and "foul" not in text:
            side, pid = who(m["who"], col)
            k = ("reb", n, cs, key(m["who"]), n_shot)
            if k in seen:
                continue
            seen[k] = len(ev)
            if trust_reb_labels and m["kind"] in ("offensive", "defensive"):
                off = m["kind"] == "offensive"
            else:
                off = side is not None and side == last_miss_side
            ev.append({**base, "type": "reb", "side": side, "player_id": pid,
                       "offensive": off, "team_reb": pid is None, "dead_ball": dead_ball})
            n_reb += 1
            last_miss_side = None
            dead_ball = False
            continue
        m = TOV_RE.match(text)
        if m:
            side, pid = who(m["who"], None)
            if side is None:   # "Team turnover": the steal column is unreliable; use the event's
                side = col
            k = ("tov", n, cs, key(m["who"]))
            stl = who(m["stl"], None)[1] if m["stl"] else None
            if k in seen:
                if stl and not ev[seen[k]]["steal"]:
                    ev[seen[k]]["steal"] = stl
                continue
            seen[k] = len(ev)
            ev.append({**base, "type": "tov", "side": side, "player_id": pid,
                       "kind": (m["kind"] or "").strip(), "steal": stl})
            continue
        m = FOUL_RE.match(text)
        if m:
            side, pid = who(m["who"], None)
            ev.append({**base, "type": "foul", "side": side, "player_id": pid,
                       "kind": m["kind"].strip(),
                       "drawn": who(m["drawn"], None)[1] if m["drawn"] else None})
            continue
        m = SUB_RE.match(text)
        if m:
            rest = m["rest"]
            side, pid = None, None
            # "Team Name-Player Name": either part may contain hyphens, so try every split
            # and keep the first tail that names a player in the box score.
            cuts = [i for i, ch in enumerate(rest) if ch == "-"]
            for i in cuts:
                tail = rest[i + 1:].strip()
                for s in ("home", "away"):
                    found = rosters[s].find(tail)
                    if found is not None:
                        side, pid = s, found
                        break
                if pid is not None:
                    break
            ev.append({**base, "type": "sub", "side": side, "player_id": pid,
                       "dir": m["dir"]})
            continue
        if JUMP_RE.match(text):
            ev.append({**base, "type": "jump"})
            continue
        low = text.lower()
        if "timeout" in low:
            ev.append({**base, "type": "timeout"})
        elif low.startswith("end of") or low.startswith("start of"):
            ev.append({**base, "type": "period"})
        else:
            unknown[re.sub(r"[A-Z][\w'.\-]*", "N", text)[:60]] += 1
    # Some feeds put the visitors' score in homeScore. Check which score rises when a player
    # we know is on the home team makes a basket, and swap the columns if they disagree.
    agree = disagree = 0
    prev = (0, 0)
    for e in ev:
        if e["home_score"] is None:
            continue
        cur = (e["home_score"], e["away_score"])
        if e["type"] == "shot" and e["made"] and e["player_id"] and e["side"]:
            dh, da = cur[0] - prev[0], cur[1] - prev[1]
            if (e["side"] == "home" and dh > 0) or (e["side"] == "away" and da > 0):
                agree += 1
            elif (e["side"] == "home" and da > 0) or (e["side"] == "away" and dh > 0):
                disagree += 1
        prev = cur
    score_swap = disagree > agree
    if score_swap:
        for e in ev:
            e["home_score"], e["away_score"] = e["away_score"], e["home_score"]
    # A made basket by someone missing from the box score: the team whose score rose made it.
    # The same score change gives an ambiguous "Jumper" its value.
    prev = (0, 0)
    for e in ev:
        if e["home_score"] is None:
            continue
        cur = (e["home_score"], e["away_score"])
        if e["type"] == "shot" and e["made"]:
            dh, da = cur[0] - prev[0], cur[1] - prev[1]
            if e["player_id"] is None:
                if dh > 0 and da == 0:
                    e["side"] = "home"
                elif da > 0 and dh == 0:
                    e["side"] = "away"
            if e["pts"] is None:
                rise = dh if e["side"] == "home" else da
                e["pts"] = rise if rise in (2, 3) else 2
                e["zone"] = "three" if e["pts"] == 3 else "jumper"
        prev = cur
    fmt = "by" if any(e.get("by_format") for e in ev) else "makes"
    return {"events": ev, "unknown": unknown, "flipped": flip, "score_swap": score_swap,
            "format": fmt,
            "totals": totals(ev, pbp, flip != score_swap)}


def totals(ev: list[dict], pbp: dict, flip: bool = False) -> dict:
    t = {s: collections.Counter() for s in ("home", "away")}
    for e in ev:
        s = e.get("side")
        if s not in t:
            continue
        if e["type"] == "shot":
            t[s]["fga"] += 1
            t[s]["fgm"] += e["made"]
            if e["pts"] is None:
                t[s]["unknown_value_a"] += 1
                continue
            if e["pts"] == 3:
                t[s]["tpa"] += 1
                t[s]["tpm"] += e["made"]
            t[s][f"{e['zone']}_a"] += 1
            t[s][f"{e['zone']}_m"] += e["made"]
            t[s]["ast"] += bool(e["made"] and e["assist"])
        elif e["type"] == "ft":
            t[s]["ftm_listed"] += e["made"]
            t[s]["ft_missed"] += not e["made"]
        elif e["type"] == "reb" and not e["dead_ball"]:
            kind = "oreb" if e["offensive"] else "dreb"
            t[s][kind] += 1                       # team totals include team rebounds
            if not e["team_reb"]:
                t[s][f"{kind}_players"] += 1
        elif e["type"] == "tov":
            t[s]["tov"] += 1
    final = final_score(pbp)
    if flip:
        final = {"home": final["away"], "away": final["home"]}
    for s in ("home", "away"):
        pts = final[s]
        if pts is not None:
            fg_pts = 2 * (t[s]["fgm"] - t[s]["tpm"]) + 3 * t[s]["tpm"]
            t[s]["pts"] = pts
            t[s]["ftm"] = pts - fg_pts           # made free throws aren't listed
            t[s]["fta"] = t[s]["ftm"] + t[s]["ft_missed"]
    return t


def final_score(pbp: dict) -> dict:
    h = a = None
    for per in pbp.get("periods") or []:
        for e in per.get("playbyplayStats") or []:
            if e.get("homeScore") is not None:
                h, a = e["homeScore"], e["visitorScore"]
    return {"home": h, "away": a}


def period_starters(ev: list[dict], rosters: dict[str, Roster]) -> dict:
    """{period: {side: set(player ids)}} on the floor at the start of each period. Anyone who
    does something (or is subbed out) before being subbed in started the period; short sets are
    topped up from the previous period's closing five, then from the box-score starters."""
    first = collections.defaultdict(lambda: {"home": {}, "away": {}})
    for e in ev:
        pid, side = e.get("player_id"), e.get("side")
        if pid is None or side not in ("home", "away"):
            continue
        seen = first[e["period"]][side]
        if pid not in seen:
            seen[pid] = not (e["type"] == "sub" and e["dir"] == "in")
    out = {}
    closing = {s: set(r.starters) for s, r in rosters.items()}
    for per in sorted({e["period"] for e in ev}):
        out[per] = {}
        for side in ("home", "away"):
            seen = first[per][side]
            on = {p for p, started in seen.items() if started}
            for pool in (closing[side], rosters[side].starters):
                for p in pool:
                    if len(on) >= 5:
                        break
                    if seen.get(p, True):        # not subbed in first this period
                        on.add(p)
            out[per][side] = on
        # replay the period to get its closing lineup
        cur = {s: set(v) for s, v in out[per].items()}
        for e in ev:
            if e["period"] == per and e["type"] == "sub" and e["side"] in cur and e["player_id"]:
                (cur[e["side"]].add if e["dir"] == "in" else cur[e["side"]].discard)(e["player_id"])
        closing = cur
    return out


def lineup_check(ev: list[dict], rosters: dict[str, Roster]) -> float | None:
    """Share of game time with exactly five players on the floor for both teams, replaying
    substitutions from each period's starters. None without substitution events."""
    subs = [e for e in ev if e["type"] == "sub"]
    if not subs:
        return None
    if any(e["player_id"] is None for e in subs):
        return 0.0                               # a substitution names someone not in the box
    starters = period_starters(ev, rosters)
    good = total = 0
    on, cur_per, last = None, None, None
    for e in ev:
        if e["period"] != cur_per:
            cur_per = e["period"]
            on = {s: set(v) for s, v in starters[cur_per].items()}
            last = e["elapsed"]
        dt = (e["elapsed"] or 0) - (last or 0)
        if dt > 0:
            total += dt
            good += dt * all(len(v) == 5 for v in on.values())
            last = e["elapsed"]
        if e["type"] == "sub" and e["side"] in on:
            (on[e["side"]].add if e["dir"] == "in" else on[e["side"]].discard)(e["player_id"])
    return good / total if total else None


def box_totals(conn, game_id: int) -> dict:
    g = conn.execute("SELECT home_id, away_id FROM games WHERE game_id=?", (game_id,)).fetchone()
    out = {}
    for r in conn.execute("SELECT * FROM team_game_box WHERE game_id=?", (game_id,)):
        out["home" if r["team_id"] == g[0] else "away"] = dict(r)
    # player-line sums: box team totals and player lines disagree in a fair share of
    # D2/D3 games, so a team reconciles if it matches either
    for r in conn.execute(
            """SELECT team_id, SUM(fgm) fgm, SUM(fga) fga, SUM(tpm) tpm, SUM(tpa) tpa,
                      SUM(pts) pts FROM player_game_box WHERE game_id=? GROUP BY team_id""",
            (game_id,)):
        side = "home" if r["team_id"] == g[0] else "away"
        if side in out:
            out[side]["players_sum"] = dict(r)
    return out


CHECK = ("pts", "fgm", "fga", "tpm", "tpa")
EXACT = ("pts", "fgm", "tpm")      # attempts may be off by one: the feed drops the odd miss


def reconcile(t: dict, box: dict, fmt: str = "makes") -> dict:
    """Per-stat differences (pbp - box) for both teams, and whether the game reconciles."""
    diffs = {}
    for s in ("home", "away"):
        b = box.get(s)
        if not b:
            return {"ok": False, "reason": "no box"}
        for k in CHECK + ("ftm", "fta", "oreb", "dreb", "tov", "ast"):
            if b.get(k) is not None:
                diffs[f"{s}_{k}"] = t[s].get(k, 0) - b[k]
        for k in ("oreb", "dreb"):
            if b.get(k) is not None:
                diffs[f"{s}_{k}_players"] = t[s].get(f"{k}_players", 0) - b[k]
    within = ("fga",) if fmt == "by" else ("fga", "tpa")   # missed "Jumper"s: 2 or 3 unknown

    def team_ok(s, ref):
        if not ref:
            return False
        if any(t[s].get(k, 0) != ref.get(k) for k in EXACT if k != "pts"):
            return False
        if t[s].get("pts") != box[s].get("pts"):      # points: always the final score
            return False
        return all(abs(t[s].get(k, 0) - (ref.get(k) or 0)) <= 1 for k in within)

    ok = all(team_ok(s, box[s]) or team_ok(s, box[s].get("players_sum"))
             for s in ("home", "away"))
    return {"ok": ok, "diffs": diffs}


def iter_bundles(paths):
    for p in paths:
        with gzip.open(p) as fh:
            for line in fh:
                yield json.loads(line)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="work/cbb.sqlite")
    ap.add_argument("--bundles", required=True, help="directory of pbp-<date>.jsonl.gz files")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    div_of = {}
    complete = {r[0] for r in conn.execute(
        "SELECT game_id FROM game_quality WHERE player_box_complete=1")}
    for r in conn.execute("""SELECT g.game_id, g.season_id, ts.division FROM games g
                             JOIN team_seasons ts ON ts.team_id=g.home_id
                             AND ts.season_id=g.season_id"""):
        div_of[r[0]] = (r[1], r[2])
    stats = collections.defaultdict(lambda: collections.Counter())
    diffs = collections.defaultdict(lambda: collections.Counter())
    unknown = collections.Counter()
    lineups = collections.defaultdict(list)
    for rec in iter_bundles(sorted(Path(args.bundles).glob("pbp-*.jsonl.gz"))):
        gid = rec["game_id"]
        sid, div = div_of.get(gid, (None, None))
        if div not in ("d1", "d2", "d3"):
            continue
        grp = (sid, div)
        rosters = rosters_for(conn, gid)
        if not rosters:
            continue
        res = parse_game(rec["pbp"], rosters)
        unknown.update(res["unknown"])
        rc = reconcile(res["totals"], box_totals(conn, gid), res["format"])
        stats[grp]["games"] += 1
        stats[grp]["reconciled"] += rc["ok"]
        for k, v in (rc.get("diffs") or {}).items():
            stat = k.split("_", 1)[1]
            diffs[(grp, stat)]["exact" if v == 0 else "within1" if abs(v) == 1 else "off"] += 1
        lc = lineup_check(res["events"], rosters)
        if lc is not None:
            lineups[grp].append(lc)
            if gid in complete:
                lineups[(grp, "complete")].append(lc)
    report = {}
    for grp in sorted(stats, key=str):
        s = stats[grp]
        lu = lineups[grp]
        report[f"{grp[0]} {grp[1]}"] = {
            "games": s["games"], "reconciled_pct": round(100 * s["reconciled"] / s["games"], 1),
            "lineups_clean_pct": round(100 * sum(x >= 0.99 for x in lu) / len(lu), 1) if lu else None,
            "lineups_clean_pct_complete_box": round(
                100 * sum(x >= 0.99 for x in lineups[(grp, "complete")]) /
                len(lineups[(grp, "complete")]), 1) if lineups[(grp, "complete")] else None,
            "complete_box_games": len(lineups[(grp, "complete")]),
            "stat_exact_pct": {st: round(100 * c["exact"] / max(sum(c.values()), 1), 1)
                               for (g, st), c in diffs.items() if g == grp}}
    report["unknown_patterns"] = unknown.most_common(25)
    txt = json.dumps(report, indent=1)
    if args.out:
        Path(args.out).write_text(txt)
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())


# --------------------------------------------------------------------------- #
# Summaries stored in the database (pbp_game, pbp_team_game, pbp_player_game)
# --------------------------------------------------------------------------- #
TRANSITION_SEC = 8          # a shot within 8 s of winning the ball (defensive rebound, steal)
LINEUP_OK = 0.99            # on/off uses games with 5 + 5 on the floor this share of the time

# Garbage time: the game is decided once the lead reaches garbage_lead(seconds left) in the
# second half. Recorded for reference only: the Phase 5 backtest (reports/phase5) found that
# trimming garbage time from the ratings made predictions worse under every rule tried.
def garbage_lead(left_sec: int) -> float | None:
    return GARBAGE_BASE + GARBAGE_PER_MIN * min(left_sec, 1200) / 60


GARBAGE_BASE, GARBAGE_PER_MIN = 15.0, 1.0


def timeline(ev: list[dict]) -> tuple[list, int]:
    tl, last, nper = [], None, 2
    for e in ev:
        if e["home_score"] is None:
            continue
        nper = max(nper, e["period"])
        cur = (e["home_score"], e["away_score"])
        if cur != last:
            tl.append([e["elapsed"], cur[0], cur[1], e["period"]])
            last = cur
    return tl, 2400 + 300 * (nper - 2)


def garbage_start(tl: list) -> int | None:
    for el, h, a, per in tl:
        if per == 2 and abs(h - a) >= garbage_lead(2400 - el):
            return el
    return None


# In-game win probability for the home team (Excitement's Drama): the margin plus the pregame
# spread for the time left, over a normal with sd WP_SIGMA per 40 minutes. Fitted on 2024-25
# and 2025-26 timelines (244k game states): sd 16, spread x1.5, home -1 point; calibration
# within 0.015 in every tenth.
WP_SIGMA, WP_SPREAD_K, WP_OFFSET = 16.0, 1.5, -1.0


def win_prob(margin: float, left_sec: float, spread: float) -> float:
    if left_sec <= 0:
        return 1.0 if margin > 0 else 0.0 if margin < 0 else 0.5
    frac = left_sec / 2400
    z = (margin + (WP_SPREAD_K * spread + WP_OFFSET) * frac) / (WP_SIGMA * math.sqrt(frac))
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def clean_timeline(tl: list) -> list:
    """Drop score states that go backwards (the feed repeats plays with stale scores, about a
    quarter of games) and keep the clock from running backwards."""
    out, ph, pa, pel = [], 0, 0, 0
    for el, h, a, per in tl:
        if h < ph or a < pa or (h, a) == (ph, pa):
            continue
        pel = max(pel, el)
        out.append([pel, h, a, per])
        ph, pa = h, a
    return out


RUN_PTS = 10                # a run: this many unanswered points


def excitement_stats(ev: list[dict], tl: list, total: int, spread: float) -> dict:
    """Raw inputs for the post-game Excitement rating (pipeline/excitement.py).

    wp_swing: total movement of the home win probability, pregame to final (sum of |change|
    between scoring plays); lead_changes; runs of RUN_PTS+ unanswered points and the longest;
    made dunks."""
    tl = clean_timeline(tl)
    p_prev, swing = win_prob(0, 2400, spread), 0.0
    lead_changes, leader = 0, 0
    runs, max_run, run_side, run_pts = 0, 0, 0, 0
    last = (0, 0)
    for el, h, a, per in tl:
        left = (2400 - el) if per <= 2 else (total - el)
        p = win_prob(h - a, max(left, 0), spread)
        swing += abs(p - p_prev)
        p_prev = p
        sgn = (h > a) - (h < a)
        if sgn and leader and sgn != leader:
            lead_changes += 1
        if sgn:
            leader = sgn
        dh, da = h - last[0], a - last[1]
        side = 1 if dh > 0 and da == 0 else -1 if da > 0 and dh == 0 else 0
        if side and side == run_side:
            run_pts += dh + da
        else:
            if run_pts >= RUN_PTS:
                runs += 1
            run_side, run_pts = side, (dh + da if side else 0)
        max_run = max(max_run, run_pts)
        last = (h, a)
    if run_pts >= RUN_PTS:
        runs += 1
    if tl:
        h, a = tl[-1][1], tl[-1][2]
        swing += abs((1.0 if h > a else 0.0 if h < a else 0.5) - p_prev)
    dunks = sum(1 for e in ev if e["type"] == "shot" and e["made"] and "dunk" in (e.get("kind") or ""))
    return {"wp_swing": round(swing, 4), "lead_changes": lead_changes, "runs": runs,
            "max_run": max_run, "dunks": dunks}


def stints(ev: list[dict], rosters: dict[str, Roster]) -> dict:
    """{player_id: [sec_on, team_pts_for, team_pts_against]} replaying substitutions."""
    starters = period_starters(ev, rosters)
    out = collections.defaultdict(lambda: [0, 0, 0])
    side_of = {pid: s for s, r in rosters.items() for pid in r.players.values()}
    on, cur_per, last_t, last_score = None, None, None, (0, 0)
    for e in ev:
        if e["period"] != cur_per:
            cur_per = e["period"]
            on = {s: set(v) for s, v in starters[cur_per].items()}
            last_t = e["elapsed"]
        dt = (e["elapsed"] or 0) - (last_t or 0)
        if dt > 0:
            for s in on:
                for pid in on[s]:
                    out[pid][0] += dt
            last_t = e["elapsed"]
        if e["home_score"] is not None:
            score = (e["home_score"], e["away_score"])
            dh, da = score[0] - last_score[0], score[1] - last_score[1]
            if dh or da:
                for s, (pf, pa) in (("home", (dh, da)), ("away", (da, dh))):
                    for pid in on.get(s, ()):
                        out[pid][1] += pf
                        out[pid][2] += pa
            last_score = score
        if e["type"] == "sub" and e["side"] in on and e["player_id"]:
            (on[e["side"]].add if e["dir"] == "in" else on[e["side"]].discard)(e["player_id"])
    return {pid: v for pid, v in out.items() if pid in side_of}


def zone_counts(ev: list[dict]) -> tuple[dict, dict]:
    """Per-team and per-player shot-zone, transition and drawn-foul counts."""
    blank = lambda: collections.Counter()  # noqa: E731
    team = {"home": blank(), "away": blank()}
    player = collections.defaultdict(blank)
    won_ball = {"home": None, "away": None}       # elapsed time the side last won the ball
    for e in ev:
        s = e.get("side")
        if e["type"] == "reb" and s in won_ball and not e.get("offensive") and not e.get("dead_ball"):
            won_ball[s] = e["elapsed"]
        elif e["type"] == "tov" and s in won_ball:
            other = "away" if s == "home" else "home"
            if e.get("steal"):
                won_ball[other] = e["elapsed"]
        elif e["type"] == "foul" and e.get("drawn"):
            player[e["drawn"]]["fd"] += 1
            for side in team:
                if s and side != s:
                    team[side]["fd"] += 1
        elif e["type"] == "shot" and s in team:
            z = e["zone"] if e["pts"] is not None else "unknown"
            if z == "jumper_or_three":
                z = "unknown"
            for c in (team[s], player[e["player_id"]] if e["player_id"] else None):
                if c is None:
                    continue
                c[f"{z}_a"] += 1
                if e["made"]:
                    c[f"{z}_m"] += 1
            wb = won_ball[s]
            if wb is not None and 0 <= e["elapsed"] - wb <= TRANSITION_SEC:
                team[s]["trans_a"] += 1
                if e["made"]:
                    team[s]["trans_m"] += 1
                    team[s]["trans_pts"] += e["pts"] or 2
            won_ball[s] = None                      # the possession's first shot only
    return team, player


def store_game(conn: sqlite3.Connection, game_id: int, pbp: dict) -> dict | None:
    """Parse one game's raw play-by-play and store its summaries. Returns the parse result."""
    rosters = rosters_for(conn, game_id)
    if not rosters or not (rosters["home"].players or rosters["away"].players):
        return None
    res = parse_game(pbp, rosters)
    box = box_totals(conn, game_id)
    rc = reconcile(res["totals"], box, res["format"]) if len(box) == 2 else {"ok": False}
    lshare = lineup_check(res["events"], rosters)
    tl, total = timeline(res["events"])
    pts_ok = len(box) == 2 and all(res["totals"][s].get("pts") == box[s]["pts"] for s in box)
    fd_known = any(e["type"] == "foul" and e.get("drawn") for e in res["events"])
    ex = {}
    if pts_ok:
        r = conn.execute("SELECT home_pts - away_pts FROM predictions WHERE game_id=? "
                         "ORDER BY created_at DESC LIMIT 1", (game_id,)).fetchone()
        ex = excitement_stats(res["events"], tl, total, r[0] if r and r[0] is not None else 0.0)
    conn.execute(
        """INSERT OR REPLACE INTO pbp_game (game_id, format, reconciled, lineup_share, fd_known,
             total_sec, garbage_sec, timeline, wp_swing, lead_changes, runs, max_run, dunks)
             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (game_id, res["format"], int(rc["ok"]), lshare, int(fd_known), total,
         garbage_start(tl) if pts_ok else None,
         None,    # timelines aren't kept (37 MB a season)
         *(ex.get(k) for k in ("wp_swing", "lead_changes", "runs", "max_run", "dunks"))))
    conn.execute("DELETE FROM pbp_team_game WHERE game_id=?", (game_id,))
    conn.execute("DELETE FROM pbp_player_game WHERE game_id=?", (game_id,))
    if not rc["ok"]:
        return res
    team, player = zone_counts(res["events"])
    Z = ("rim_a", "rim_m", "jumper_a", "jumper_m", "three_a", "three_m", "unknown_a")
    for side, r in rosters.items():
        c = team[side]
        conn.execute(
            f"INSERT INTO pbp_team_game (game_id, team_id, {', '.join(Z)}, trans_a, trans_m, "
            f"trans_pts, fd) VALUES ({','.join('?' * (len(Z) + 6))})",
            (game_id, r.team_id, *(c[k] for k in Z), c["trans_a"], c["trans_m"], c["trans_pts"],
             c["fd"] if fd_known else None))
    on = stints(res["events"], rosters) if lshare is not None and lshare >= LINEUP_OK else {}
    for side, r in rosters.items():
        for pid in set(r.players.values()):
            c = player.get(pid, collections.Counter())
            st = on.get(pid)
            conn.execute(
                f"INSERT OR REPLACE INTO pbp_player_game (game_id, player_id, team_id, {', '.join(Z)}, "
                f"fd, sec_on, on_pf, on_pa) VALUES ({','.join('?' * (len(Z) + 7))})",
                (game_id, pid, r.team_id, *(c[k] for k in Z), c["fd"] if fd_known else None,
                 *(st if st else (None, None, None))))
    return res


def store_raw(conn, items) -> collections.Counter:
    """items: (game_id, raw JSON bytes or dict). Stores summaries; returns counts."""
    n = collections.Counter()
    for game_id, raw in items:
        pbp = json.loads(raw) if isinstance(raw, (bytes, str)) else raw
        res = store_game(conn, game_id, pbp)
        n["games"] += 1
        if res is not None:
            n["parsed"] += 1
    conn.commit()
    return n


def load_bundles(conn, paths, log=print) -> collections.Counter:
    """Parse archived bundles (pbp-<date>.jsonl.gz) into the summary tables."""
    total = collections.Counter()
    for p in paths:
        items = [(rec["game_id"], rec["pbp"]) for rec in iter_bundles([p])]
        total.update(store_raw(conn, items))
    log(f"play-by-play summaries: {total['parsed']} of {total['games']} games parsed")
    return total
