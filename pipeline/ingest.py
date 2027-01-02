"""Ingest ncaa.com scoreboards, game details, box scores and raw PBP into SQLite."""
from __future__ import annotations

import collections
import datetime as dt
import gzip
import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import conf_tourney, config, crosswalk, espn
from .fetch import Fetcher
from .ncaa import (NcaaClient, conf_name, conf_seo, game_status, name_key, parse_boxscore,
                   pbp_summary, possessions, team_key, tipoff_utc, to_int)


PBP_FAIL_LIMIT = 25
# Believable possessions per 40 minutes, both teams' average. Teams that press all game really do
# reach 125; the limit was 95 until January 2027 and left their games out (reports/phase5/data-issues.md).
PACE = (50, 130)
RECHECK_DAYS = 7        # how often games with open issues are asked for again


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class RunState:
    allow_new_teams: bool = False
    unmatched: dict = field(default_factory=dict)          # slug -> sample game
    auto_added: list = field(default_factory=list)
    new_teams: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    finals: collections.Counter = field(default_factory=collections.Counter)    # per div
    with_box: collections.Counter = field(default_factory=collections.Counter)  # per div
    pbp_bundles: dict = field(default_factory=lambda: collections.defaultdict(list))
    touched_seasons: set = field(default_factory=set)
    pbp_fail_streak: int = 0
    pbp_off: bool = False   # set after a long run of failures (ncaa.com's old-season archive)
    games_seen: int = 0
    u_finals: int = 0     # unique final games (crossovers counted once)
    u_box: int = 0


# --------------------------------------------------------------------------- #
def ensure_season(conn, sid: int):
    a, b = config.season_bounds(sid)
    conn.execute("INSERT OR IGNORE INTO seasons (season_id, start_date, end_date) VALUES (?,?,?)",
                 (sid, a.isoformat(), b.isoformat()))


def ingest_date(conn: sqlite3.Connection, client: NcaaClient, d: dt.date, st: RunState,
                details: bool = True) -> None:
    """Scoreboards for all divisions on one date, then every game on them."""
    listed: dict[str, dict] = {}
    complete = True
    for div in config.DIVISIONS:
        status, games = client.scoreboard(div, d)
        if status not in (200, 404):
            complete = False
            st.errors.append(f"{d} {div} scoreboard HTTP {status}")
            continue
        for g in games:
            rec = listed.setdefault(str(g["gameID"]), {"g": g, "divs": []})
            if div not in rec["divs"]:
                rec["divs"].append(div)

    seen_ids = []
    for gid, rec in listed.items():
        try:
            if ingest_game(conn, client, d, gid, rec["g"], rec["divs"], st, details):
                seen_ids.append(gid)
        except Exception as e:  # keep the run going; report it
            st.errors.append(f"{d} game {gid}: {type(e).__name__}: {e}")
    st.games_seen += len(listed)

    # Games we had on this date that no scoreboard lists any more (dropped / moved
    # without a new date) are marked missing, so they don't linger as 'scheduled'.
    if complete:
        q = "UPDATE games SET status='missing', updated_at=? WHERE listed_date=? AND source='ncaa' " \
            "AND status IN ('scheduled','live')"
        args = [now_utc(), d.isoformat()]
        if seen_ids:
            q += f" AND source_game_id NOT IN ({','.join('?' * len(seen_ids))})"
            args += seen_ids
        conn.execute(q, args)
    fix_dates(conn, d)
    conn.commit()


def fix_dates(conn: sqlite3.Connection, listed: dt.date | None = None) -> int:
    """Put late-night games on the evening they belong to. ncaa.com files a game under the
    Eastern calendar date of its tip, so a 7 PM tip in Honolulu (midnight ET) or 9:30 PM in
    Las Vegas (12:30 AM ET) lands on the next day's scoreboard. ncaa.com also uses midnight
    in the home team's zone for a time it doesn't know, so an exact 12:00 AM ET counts as a
    real tip only when that is evening for the home team, or ESPN has the finished game (it
    lists D1 finals with true times). enrich_espn handles neutral sites by ESPN's date.
    Returns the number of games moved."""
    from .names import team_towns
    from .tips import zone_for
    towns = None
    moved = 0
    q = ("SELECT game_id, date, listed_date, tipoff_utc, home_id, status, espn_id FROM games "
         "WHERE source='ncaa' AND listed_date IS NOT NULL")
    args = ()
    if listed:
        q, args = q + " AND listed_date=?", (listed.isoformat(),)
    for g in conn.execute(q, args).fetchall():
        tip = small_hours(g["tipoff_utc"], g["listed_date"])
        if tip is None:
            date = g["listed_date"]
        else:
            if towns is None:
                towns = team_towns(conn)
            zone = zone_for(towns.get(g["home_id"])) or ""
            west = zone in ("Pacific/Honolulu", "America/Anchorage", "America/Los_Angeles",
                            "America/Denver", "America/Phoenix")
            if (0, 0) < tip < (1, 0) or (tip == (0, 0) and (
                    west or (g["status"] == "final" and g["espn_id"]))):
                date = (dt.date.fromisoformat(g["listed_date"]) - dt.timedelta(days=1)).isoformat()
            else:
                date = g["date"]        # unknown time, or already placed by ESPN's date
        if date != g["date"]:
            conn.execute("UPDATE games SET date=? WHERE game_id=?", (date, g["game_id"]))
            moved += 1
    return moved


def small_hours(tip_utc: str | None, day: str) -> tuple[int, int] | None:
    """(hour, minute) ET of a tip before 4 AM on the given ET date, else None."""
    if not tip_utc:
        return None
    t = dt.datetime.fromisoformat(tip_utc.replace("Z", "+00:00")).astimezone(config.ET)
    return (t.hour, t.minute) if t.date().isoformat() == day and t.hour < 4 else None


def ingest_game(conn, client: NcaaClient, d: dt.date, gid: str, g: dict, divs: list,
                st: RunState, details: bool, bundle: str | None = None) -> bool:
    """bundle: the play-by-play archive file's name, when it isn't the day's own (recheck)."""
    status = game_status(g)
    ids = {}
    for side in ("home", "away"):
        names = g[side]["names"]
        tid, how = crosswalk.resolve_ncaa(conn, names, conf_seo(g[side]), st.allow_new_teams)
        key = team_key(names)
        if tid is None:
            st.unmatched.setdefault(key, f'{d} {g.get("title", gid)}')
        elif how == "auto-non-ncaa":
            st.auto_added.append(key)
        elif how == "new":
            st.new_teams.append(key)
        ids[side] = tid
    if None in ids.values():
        return False

    sid = config.season_for(d)
    ensure_season(conn, sid)
    st.touched_seasons.add(sid)
    hs, as_ = to_int(g["home"].get("score")), to_int(g["away"].get("score"))
    if status not in ("final", "live"):
        hs = as_ = None
    game_type = "ncaa" if g.get("bracketId") else "regular"
    conn.execute(
        """INSERT INTO games (season_id, date, listed_date, tipoff_utc, home_id, away_id, game_type, status,
             home_score, away_score, broadcast, listed_in, home_seed, away_seed, source,
             source_game_id, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ncaa',?,?)
           ON CONFLICT(source, source_game_id) DO UPDATE SET
             season_id=excluded.season_id,
             date=CASE WHEN games.listed_date=excluded.listed_date THEN games.date
                       ELSE excluded.date END,
             listed_date=excluded.listed_date, tipoff_utc=excluded.tipoff_utc,
             home_id=excluded.home_id, away_id=excluded.away_id, game_type=excluded.game_type,
             status=excluded.status, home_score=excluded.home_score,
             away_score=excluded.away_score,
             broadcast=COALESCE(excluded.broadcast, games.broadcast),
             listed_in=excluded.listed_in, home_seed=excluded.home_seed,
             away_seed=excluded.away_seed, updated_at=excluded.updated_at""",
        (sid, d.isoformat(), d.isoformat(), tipoff_utc(g), ids["home"], ids["away"], game_type, status,
         hs, as_, (g.get("network") or None), "|".join(sorted(divs)),
         to_int(g["home"].get("seed")), to_int(g["away"].get("seed")), gid, now_utc()))
    game_id = conn.execute("SELECT game_id FROM games WHERE source='ncaa' AND source_game_id=?",
                           (gid,)).fetchone()[0]

    if status != "final" or not details:
        return True

    st.u_finals += 1
    for div in divs:
        st.finals[div] += 1

    # Sides, not slugs, link the scoreboard to game details and boxes (a few non-NCAA
    # opponents have no slug on ncaa.com).
    seo_to_id = {"home": ids["home"], "away": ids["away"]}
    conf_by_seo = {"home": (conf_seo(g["home"]), conf_name(g["home"])),
                   "away": (conf_seo(g["away"]), conf_name(g["away"]))}

    # --- game details: per-team division, linescores (OT), venue ---------------
    num_ot = None
    cs, contest = client.contest(gid)
    if contest:
        ls = contest.get("linescores") or []
        if ls:
            num_ot = max(0, len(ls) - 2)
        loc = contest.get("location") or {}
        venue = ", ".join(x for x in (loc.get("venue"), loc.get("city"), loc.get("stateUsps")) if x)
        conn.execute("UPDATE games SET venue=?, num_ot=COALESCE(?, num_ot) WHERE game_id=?",
                     (venue or None, num_ot, game_id))
        for t in contest.get("teams") or []:
            side = "home" if t.get("isHome") else "away"
            tid = seo_to_id[side]
            # ncaa.com labels a few non-members with other numbers (e.g. 4); only 1-3 are NCAA.
            div = f"d{t['division']}" if t.get("division") in (1, 2, 3) else "non-ncaa"
            cseo, cname = conf_by_seo[side]
            if div != "non-ncaa" and cseo:
                conn.execute(
                    """INSERT INTO conferences (conf_id, season_id, division, name)
                       VALUES (?,?,?,?) ON CONFLICT(conf_id, season_id) DO UPDATE SET
                       name=COALESCE(conferences.name, excluded.name)""",
                    (cseo, sid, div, cname or None))
            conn.execute(
                """INSERT INTO team_seasons (team_id, season_id, division, conf_id)
                   VALUES (?,?,?,?) ON CONFLICT(team_id, season_id) DO UPDATE SET
                   division=excluded.division, conf_id=COALESCE(excluded.conf_id, team_seasons.conf_id)""",
                (tid, sid, div, cseo or None))
            if div != "non-ncaa":
                conn.execute("UPDATE teams SET kind='ncaa' WHERE team_id=? AND kind!='ncaa'", (tid,))
            if t.get("teamId"):
                conn.execute("INSERT OR IGNORE INTO team_aliases (source, source_key, team_id, origin) "
                             "VALUES ('ncaa_id', ?, ?, 'contest')", (str(t["teamId"]), tid))
            if t.get("color"):
                conn.execute("UPDATE teams SET color=? WHERE team_id=? AND color IS NULL",
                             (t["color"], tid))
    else:
        st.errors.append(f"{d} game {gid}: contest HTTP {cs}")

    # --- box score --------------------------------------------------------------
    bs, box = client.boxscore(gid)
    parsed = parse_boxscore(box) if bs == 200 else {}
    if bs != 200:
        st.errors.append(f"{d} game {gid}: boxscore HTTP {bs}")
        if conn.execute("SELECT 1 FROM team_game_box WHERE game_id=?", (game_id,)).fetchone():
            st.u_box += 1                       # an error now mustn't wipe a box score we already have
            for div in divs:
                st.with_box[div] += 1
            return True
    minutes = 40 + 5 * (num_ot or 0)
    conn.execute("DELETE FROM team_game_box WHERE game_id=?", (game_id,))
    conn.execute("DELETE FROM player_game_box WHERE game_id=?", (game_id,))
    team_lines = {}
    player_ok = []
    for seo, tid in seo_to_id.items():
        p = parsed.get(seo)
        if not p or not p["team"]:
            continue
        b = p["team"]
        team_lines[tid] = b
        opp = ids["away"] if tid == ids["home"] else ids["home"]
        conn.execute(
            """INSERT INTO team_game_box (game_id, team_id, opp_id, fgm, fga, tpm, tpa, ftm, fta,
                 oreb, dreb, ast, stl, blk, tov, pf, pts, minutes, poss)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (game_id, tid, opp, b["fgm"], b["fga"], b["tpm"], b["tpa"], b["ftm"], b["fta"],
             b["oreb"], b["dreb"], b["ast"], b["stl"], b["blk"], b["tov"], b["pf"], b["pts"],
             minutes, possessions(b)))
        psum = 0
        for pl in p["players"]:
            nk = name_key(pl["first"], pl["last"])
            if not nk:
                continue
            row = conn.execute("SELECT player_id FROM player_seasons WHERE team_id=? AND "
                               "season_id=? AND name_key=?", (tid, sid, nk)).fetchone()
            if row:
                pid = row[0]
                conn.execute(
                    """UPDATE player_seasons SET jersey=COALESCE(NULLIF(?,''), jersey),
                       class=COALESCE(NULLIF(?,''), class), position=COALESCE(NULLIF(?,''), position)
                       WHERE player_id=? AND team_id=? AND season_id=?""",
                    (pl["jersey"], pl["class"], pl["position"], pid, tid, sid))
            else:
                pid = conn.execute("INSERT INTO players (name) VALUES (?)",
                                   (f'{pl["first"]} {pl["last"]}'.strip(),)).lastrowid
                conn.execute(
                    "INSERT INTO player_seasons (player_id, team_id, season_id, name_key, jersey, "
                    "class, position) VALUES (?,?,?,?,?,?,?)",
                    (pid, tid, sid, nk, pl["jersey"] or None, pl["class"] or None,
                     pl["position"] or None))
            conn.execute(
                """INSERT OR REPLACE INTO player_game_box (game_id, player_id, team_id, starter,
                     minutes, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, ast, stl, blk, tov, pf, pts)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (game_id, pid, tid, pl["starter"], pl["minutes"], pl["fgm"], pl["fga"], pl["tpm"],
                 pl["tpa"], pl["ftm"], pl["fta"], pl["oreb"], pl["dreb"], pl["ast"], pl["stl"],
                 pl["blk"], pl["tov"], pl["pf"], pl["pts"]))
            psum += pl["pts"] or 0
        player_ok.append(bool(p["players"]) and psum == b["pts"])

    has_box = len(team_lines) == 2
    if has_box:
        st.u_box += 1
        for div in divs:
            st.with_box[div] += 1

    # --- raw play-by-play (archived, parsed in Phase 5) ----------------------------
    # ncaa.com answers 502 for whole seasons of archived play-by-play (2023-24); after a long
    # streak of failures, stop asking for the rest of this run instead of retrying every game.
    if st.pbp_off:
        ps, pbp, raw = None, None, None
    else:
        ps, pbp, raw = client.pbp(gid)
        st.pbp_fail_streak = 0 if ps == 200 else st.pbp_fail_streak + 1
        if st.pbp_fail_streak >= PBP_FAIL_LIMIT:
            st.pbp_off = True
            st.errors.append(f"{d}: play-by-play failed {PBP_FAIL_LIMIT} games in a row; "
                             f"skipping it for the rest of this run")
    summ = pbp_summary(pbp) if ps == 200 else {"events": 0, "periods": 0, "has_subs": False}
    if ps == 200 and raw and summ["events"]:
        if num_ot is None and summ["periods"]:
            num_ot = max(0, summ["periods"] - 2)
            conn.execute("UPDATE games SET num_ot=? WHERE game_id=?", (num_ot, game_id))
        st.pbp_bundles[bundle or d.isoformat()].append((sid, gid, game_id, raw))
        conn.execute(
            """INSERT INTO pbp_raw_index (game_id, source, path, fetched_at, bytes, sha256, events)
               VALUES (?,?,?,?,?,?,?) ON CONFLICT(game_id) DO UPDATE SET path=excluded.path,
               fetched_at=excluded.fetched_at, bytes=excluded.bytes, sha256=excluded.sha256,
               events=excluded.events""",
            (game_id, "ncaa", f"release:pbp-{sid}/pbp-{bundle or d.isoformat()}.jsonl.gz", now_utc(),
             len(raw), hashlib.sha256(raw).hexdigest(), summ["events"]))
    # One game's missing play-by-play isn't a run error: ncaa.com lacks some feeds for good
    # (they answer 502 on every try). It shows in game_quality ("no play-by-play") and in the
    # run's HTTP counts; a run of failures still errors above.

    # --- validation -----------------------------------------------------------------
    issues = []
    totals = has_box and team_lines[ids["home"]]["pts"] == hs and team_lines[ids["away"]]["pts"] == as_
    if not has_box:
        issues.append("missing team box")
    elif not totals:
        issues.append("box totals != final score")
    poss_ok = None
    if has_box:
        pv = [possessions(b) for b in team_lines.values()]
        if None not in pv:
            per40 = (sum(pv) / 2) * 40 / minutes
            poss_ok = PACE[0] <= per40 <= PACE[1]
            if not poss_ok:
                issues.append(f"possessions/40 = {per40:.1f}")
    pcomplete = has_box and len(player_ok) == 2 and all(player_ok)
    if has_box and not pcomplete:
        issues.append("player box incomplete")
    if not summ["events"]:
        issues.append("no play-by-play")
    conn.execute(
        """INSERT INTO game_quality (game_id, has_box, box_totals_match, player_box_complete,
             poss_ok, has_pbp, pbp_has_subs, issues) VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(game_id) DO UPDATE SET has_box=excluded.has_box,
             box_totals_match=excluded.box_totals_match,
             player_box_complete=excluded.player_box_complete, poss_ok=excluded.poss_ok,
             has_pbp=excluded.has_pbp, pbp_has_subs=excluded.pbp_has_subs,
             issues=excluded.issues""",
        (game_id, int(has_box), int(bool(totals)), int(pcomplete),
         None if poss_ok is None else int(poss_ok), int(summ["events"] > 0),
         int(summ["has_subs"]), "; ".join(issues) or None))
    return True


# --------------------------------------------------------------------------- #
def repair_jerseys(conn: sqlite3.Connection, client: NcaaClient, max_games: int = 1500,
                   log=print) -> int:
    """Fill in missing jersey numbers (mostly #0, which ncaa.com sends as the integer 0 and an
    older parser dropped) by re-reading one box score per player: each player's most recent
    game, deduplicated, since one box covers both rosters. Each player is tried once
    (kv 'jersey_checked'), so a number ncaa.com truly lacks isn't fetched every night."""
    row = conn.execute("SELECT value FROM kv WHERE key='jersey_checked'").fetchone()
    checked = set(json.loads(row[0])) if row else set()
    todo = conn.execute(
        """SELECT ps.player_id, ps.team_id, ps.season_id, ps.name_key,
                  (SELECT g.source_game_id FROM player_game_box b JOIN games g USING (game_id)
                   WHERE b.player_id=ps.player_id AND b.team_id=ps.team_id AND g.source='ncaa'
                   AND g.season_id=ps.season_id ORDER BY g.date DESC LIMIT 1) AS gid
           FROM player_seasons ps WHERE ps.jersey IS NULL
           ORDER BY ps.season_id DESC""").fetchall()
    todo = [r for r in todo if r["gid"] and f'{r["player_id"]}:{r["season_id"]}' not in checked]
    games = list(dict.fromkeys(r["gid"] for r in todo))[:max_games]
    fixed = 0
    for gid in games:
        bs, box = client.boxscore(gid)
        if bs != 200:
            continue
        g = conn.execute("SELECT home_id, away_id, season_id FROM games WHERE source='ncaa' AND "
                         "source_game_id=?", (gid,)).fetchone()
        for side, p in parse_boxscore(box).items():
            tid = g["home_id"] if side == "home" else g["away_id"]
            for pl in p["players"]:
                if pl["jersey"] == "":
                    continue
                cur = conn.execute(
                    "UPDATE player_seasons SET jersey=? WHERE team_id=? AND season_id=? AND "
                    "name_key=? AND jersey IS NULL",
                    (pl["jersey"], tid, g["season_id"], name_key(pl["first"], pl["last"])))
                fixed += cur.rowcount
    done = set(games)
    checked |= {f'{r["player_id"]}:{r["season_id"]}' for r in todo if r["gid"] in done}
    conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES ('jersey_checked', ?)",
                 (json.dumps(sorted(checked)),))
    conn.commit()
    log(f"jersey repair: {len(games)} box scores re-read, {fixed} numbers filled, "
        f"{max(0, len(dict.fromkeys(r['gid'] for r in todo)) - len(games))} games left")
    return fixed


def _problems(box: dict, hs, as_, minutes: float, events: int) -> set[str]:
    """What keeps a final off the clean list, for a parsed box: the checks ingest_game makes."""
    lines = [(box.get(s) or {}).get("team") for s in ("home", "away")]
    out = set() if events else {"no play-by-play"}
    if not all(lines):
        return out | {"missing team box"}
    if (lines[0]["pts"], lines[1]["pts"]) != (hs, as_):
        out.add("box totals != final score")
    pv = [possessions(b) for b in lines]
    if None in pv or not PACE[0] <= sum(pv) / 2 * 40 / minutes <= PACE[1]:
        out.add("possessions/40")
    return out


def recheck(conn: sqlite3.Connection, client: NcaaClient, st: RunState, today: dt.date, sid: int,
            log=lambda m: None) -> dict | None:
    """Once a week, ask ncaa.com again about this season's games that are past the nightly window
    and still have an open issue or never got a final score. A game is stored again only if
    something got better, so a worse answer or an error can't replace what we have."""
    last = conn.execute("SELECT value FROM kv WHERE key='issues_rechecked'").fetchone()
    if last and (today - dt.date.fromisoformat(last[0])).days < RECHECK_DAYS:
        return None
    edge = (today - dt.timedelta(days=config.REFETCH_DAYS)).isoformat()
    todo = conn.execute(
        """SELECT g.game_id, g.source_game_id gid, g.listed_date, g.listed_in, g.status, g.num_ot, q.*
           FROM games g LEFT JOIN game_quality q USING (game_id)
           WHERE g.season_id=? AND g.source='ncaa' AND g.listed_date<? AND (g.status IN ('scheduled','live')
             OR (g.status='final' AND (COALESCE(q.ok_for_ratings,0)=0 OR COALESCE(q.has_pbp,0)=0)
                 AND COALESCE(q.is_duplicate,0)=0))
           ORDER BY g.listed_date, g.game_id""", (sid, edge)).fetchall()
    boards, n = {}, {"games": len(todo), "fixed": 0, "late": 0, "dropped": 0}
    for r in todo:
        d, divs, g, heard = dt.date.fromisoformat(r["listed_date"]), (r["listed_in"] or "").split("|"), None, True
        for div in divs:
            if (div, d) not in boards:
                status, games = client.scoreboard(div, d)
                boards[div, d] = {str(x["gameID"]): x for x in games} if status in (200, 404) else None
            heard &= boards[div, d] is not None
            g = g or (boards[div, d] or {}).get(r["gid"])
        try:
            if g is None:
                if heard and r["status"] != "final":        # no longer listed: it wasn't played that day
                    conn.execute("UPDATE games SET status='missing', updated_at=? WHERE game_id=?", (now_utc(), r["game_id"]))
                    n["dropped"] += 1
                continue
            if game_status(g) != "final":
                continue
            if r["status"] == "final":
                old = {k for k, bad in (("missing team box", not r["has_box"]), ("no play-by-play", not r["has_pbp"]),
                                        ("box totals != final score", r["has_box"] and not r["box_totals_match"]),
                                        ("possessions/40", r["has_box"] and not r["poss_ok"])) if bad}
                bs, box = client.boxscore(r["gid"])
                if bs != 200:
                    continue
                ps, pbp, _ = client.pbp(r["gid"])
                new = _problems(parse_boxscore(box), to_int(g["home"].get("score")), to_int(g["away"].get("score")),
                                40 + 5 * (r["num_ot"] or 0), pbp_summary(pbp)["events"] if ps == 200 else 0)
                if not new < old:
                    continue
            if ingest_game(conn, client, d, r["gid"], g, divs, st, True, bundle=f"{d}r{today:%m%d}"):
                n["fixed" if r["status"] == "final" else "late"] += 1
                fix_dates(conn, d)
        except Exception as e:
            st.errors.append(f"recheck {d} game {r['gid']}: {type(e).__name__}: {e}")
    conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES ('issues_rechecked', ?)", (today.isoformat(),))
    conn.commit()
    log(f"weekly recheck: {n['games']} games, {n['fixed']} fixed, {n['late']} late finals, {n['dropped']} no longer listed")
    return n


def drop_copies(conn: sqlite3.Connection, sid: int) -> int:
    """ncaa.com sometimes lists one game under two ids. Keep the better copy (a final, then the
    fuller data; between two unplayed ones the later tip, since ncaa.com's stray copies include
    women's start times) and mark the other missing. Finals with different scores are left alone:
    they stay flagged as duplicates."""
    pairs = conn.execute(
        """SELECT a.game_id ida, b.game_id idb, a.home_id=b.home_id same_side, a.status sa, b.status sb,
                  a.home_score ha, a.away_score aa, b.home_score hb, b.away_score ab, a.tipoff_utc ta, b.tipoff_utc tb,
                  COALESCE(qa.has_box,0)+COALESCE(qa.box_totals_match,0)+COALESCE(qa.player_box_complete,0)+COALESCE(qa.has_pbp,0) fa,
                  COALESCE(qb.has_box,0)+COALESCE(qb.box_totals_match,0)+COALESCE(qb.player_box_complete,0)+COALESCE(qb.has_pbp,0) fb
           FROM games a JOIN games b ON b.season_id=a.season_id AND b.date=a.date AND b.game_id>a.game_id
             AND ((b.home_id=a.home_id AND b.away_id=a.away_id) OR (b.home_id=a.away_id AND b.away_id=a.home_id))
           LEFT JOIN game_quality qa ON qa.game_id=a.game_id LEFT JOIN game_quality qb ON qb.game_id=b.game_id
           WHERE a.season_id=? AND a.status IN ('scheduled','live','final') AND b.status IN ('scheduled','live','final')
           ORDER BY a.game_id""", (sid,)).fetchall()
    n, gone = 0, set()
    for p in pairs:
        if gone & {p["ida"], p["idb"]}:
            continue
        if p["sa"] == p["sb"] == "final" and (p["ha"], p["aa"]) != ((p["hb"], p["ab"]) if p["same_side"] else (p["ab"], p["hb"])):
            continue
        rank = lambda s, full, tip: ({"final": 2, "live": 1}.get(s, 0), full, tip or "" if s == "scheduled" else "")  # noqa: E731
        drop = p["idb"] if rank(p["sa"], p["fa"], p["ta"]) >= rank(p["sb"], p["fb"], p["tb"]) else p["ida"]
        conn.execute("UPDATE games SET status='missing', updated_at=? WHERE game_id=?", (now_utc(), drop))
        gone.add(drop)
        n += 1
    return n


def finalize(conn: sqlite3.Connection, seasons: set[int]) -> None:
    """Derived flags that need every team's season row: crossover, is_conference,
    duplicates, ok_for_ratings.

    Also repairs finals that ncaa.com lists with a missing score (42 D2/D3 conference-
    tournament games in 2025). In those games the one listed score is not reliable either
    (e.g. Bowie St. @ Livingstone: scoreboard home 64 / away blank; box 68-64 Livingstone),
    so both scores come from the box totals when both team boxes exist."""
    for sid in seasons:
        conn.execute(
            """UPDATE games SET
                 home_score = (SELECT b.pts FROM team_game_box b
                               WHERE b.game_id = games.game_id AND b.team_id = games.home_id),
                 away_score = (SELECT b.pts FROM team_game_box b
                               WHERE b.game_id = games.game_id AND b.team_id = games.away_id)
               WHERE season_id=? AND status='final'
                 AND (home_score IS NULL OR away_score IS NULL)
                 AND (SELECT COUNT(*) FROM team_game_box b WHERE b.game_id = games.game_id
                        AND b.pts IS NOT NULL) = 2""", (sid,))
        conn.execute(
            """UPDATE game_quality SET box_totals_match = (
                 SELECT CASE WHEN game_quality.has_box = 1
                   AND bh.pts = g.home_score AND ba.pts = g.away_score THEN 1 ELSE 0 END
                 FROM games g
                 LEFT JOIN team_game_box bh ON bh.game_id=g.game_id AND bh.team_id=g.home_id
                 LEFT JOIN team_game_box ba ON ba.game_id=g.game_id AND ba.team_id=g.away_id
                 WHERE g.game_id = game_quality.game_id)
               WHERE game_id IN (SELECT game_id FROM games WHERE season_id=?)""", (sid,))
        conn.execute(
            """UPDATE game_quality SET issues = NULLIF(TRIM(REPLACE(REPLACE(issues,
                 'box totals != final score; ', ''), 'box totals != final score', ''), '; '), '')
               WHERE box_totals_match = 1 AND issues LIKE '%box totals%'
                 AND game_id IN (SELECT game_id FROM games WHERE season_id=?)""", (sid,))
        conn.execute(
            """UPDATE games SET
                 crossover = (SELECT CASE WHEN h.division IS NULL OR a.division IS NULL THEN NULL
                                          WHEN h.division != a.division OR h.division='non-ncaa'
                                          THEN 1 ELSE 0 END
                              FROM team_seasons h, team_seasons a
                              WHERE h.team_id=games.home_id AND h.season_id=games.season_id
                                AND a.team_id=games.away_id AND a.season_id=games.season_id),
                 is_conference = (SELECT CASE WHEN games.game_type='ncaa' THEN 0
                                            WHEN h.conf_id IS NOT NULL AND h.conf_id=a.conf_id
                                            AND h.division!='non-ncaa'
                                            AND h.conf_id NOT LIKE '%independent%'
                                            THEN 1 ELSE 0 END
                              FROM team_seasons h, team_seasons a
                              WHERE h.team_id=games.home_id AND h.season_id=games.season_id
                                AND a.team_id=games.away_id AND a.season_id=games.season_id)
               WHERE season_id=?""", (sid,))
        conf_tourney.tag(conn, sid)
        for q in conn.execute(                      # games checked under the old pace limit
                """SELECT q.game_id, q.issues, (SELECT AVG(b.poss) * 40 / MAX(b.minutes) FROM team_game_box b
                     WHERE b.game_id=q.game_id) pace FROM game_quality q JOIN games g USING (game_id)
                   WHERE g.season_id=? AND q.poss_ok=0""", (sid,)).fetchall():
            if q["pace"] and PACE[0] <= q["pace"] <= PACE[1]:
                left = "; ".join(x for x in (q["issues"] or "").split("; ") if x and not x.startswith("possessions/40"))
                conn.execute("UPDATE game_quality SET poss_ok=1, issues=? WHERE game_id=?", (left or None, q["game_id"]))
        drop_copies(conn, sid)
        conn.execute(
            """UPDATE game_quality SET is_duplicate = EXISTS (
                 SELECT 1 FROM games g1, games g2
                 WHERE g1.game_id=game_quality.game_id AND g2.game_id!=g1.game_id
                   AND g2.date=g1.date AND g2.status='final' AND g1.status!='missing'
                   AND MIN(g2.home_id,g2.away_id)=MIN(g1.home_id,g1.away_id)
                   AND MAX(g2.home_id,g2.away_id)=MAX(g1.home_id,g1.away_id))
               WHERE game_id IN (SELECT game_id FROM games WHERE season_id=?)""", (sid,))
        conn.execute(
            """UPDATE game_quality SET ok_for_ratings =
                 (has_box=1 AND box_totals_match=1 AND COALESCE(poss_ok,0)=1
                  AND COALESCE(is_duplicate,0)=0)
               WHERE game_id IN (SELECT game_id FROM games WHERE season_id=?)""", (sid,))
    conn.commit()


def _espn_team(conn, t: dict) -> int | None:
    """Our team for an ESPN competitor. An auto-learned alias whose names clearly disagree
    (a bad score pairing) is dropped so it can be relearned correctly."""
    row = conn.execute("SELECT team_id, origin FROM team_aliases WHERE source='espn' AND "
                       "source_key=?", (t["espn_id"],)).fetchone()
    if not row:
        return None
    if row[1] == "auto-score-pair" and t["names"] and not crosswalk.names_agree(
            t["names"], crosswalk.team_names_norm(conn, row[0])):
        conn.execute("DELETE FROM team_aliases WHERE source='espn' AND source_key=?",
                     (t["espn_id"],))
        return None
    return row[0]


def enrich_espn(conn: sqlite3.Connection, f: Fetcher, d: dt.date, st: RunState) -> None:
    """Pair ESPN D1 events with our games: by learned ESPN team aliases, else (finals) by a
    unique exact score on the same/adjacent date. Learns aliases; sets neutral + broadcast."""
    events = espn.scoreboard(f, d)
    if events is None:
        st.errors.append(f"{d} ESPN scoreboard unavailable")
        return
    days = [(d + dt.timedelta(days=k)).isoformat() for k in (0, -1, 1)]
    for ev in events:
        t0, t1 = ev["teams"]
        m0 = _espn_team(conn, t0)
        m1 = _espn_team(conn, t1)
        game = None
        if m0 and m1:
            for day in days:
                game = conn.execute(
                    "SELECT * FROM games WHERE date=? AND ((home_id=? AND away_id=?) OR "
                    "(home_id=? AND away_id=?)) AND status NOT IN ('missing','canceled')",
                    (day, m0, m1, m1, m0)).fetchone()
                if game:
                    break
        if game is None and ev["final"] and None not in (t0["score"], t1["score"]):
            key = sorted((t0["score"], t1["score"]))
            cands = conn.execute(
                f"SELECT * FROM games WHERE date IN (?,?,?) AND status='final' AND espn_id IS NULL "
                f"AND MIN(home_score,away_score)=? AND MAX(home_score,away_score)=?",
                (*days, *key)).fetchall()
            known = {m for m in (m0, m1) if m}
            cands = [c for c in cands if known <= {c["home_id"], c["away_id"]}]
            if len(cands) == 1 and t0["score"] != t1["score"]:
                game = cands[0]
                for t, m, other in ((t0, m0, m1), (t1, m1, m0)):
                    tid = game["home_id"] if t["score"] == game["home_score"] else game["away_id"]
                    # A same-score game on an adjacent date can be someone else's: learn the
                    # alias only when the other team is already known or the names agree.
                    if m is None and other is None and not crosswalk.names_agree(
                            t["names"], crosswalk.team_names_norm(conn, tid)):
                        continue
                    conn.execute("INSERT OR IGNORE INTO team_aliases (source, source_key, team_id, "
                                 "origin) VALUES ('espn', ?, ?, 'auto-score-pair')",
                                 (t["espn_id"], tid))
        if game is None:
            continue
        conn.execute("UPDATE games SET espn_id=?, neutral=?, broadcast=COALESCE(broadcast, ?) "
                     "WHERE game_id=?",
                     (ev["espn_id"], int(ev["neutral"]), ev["broadcast"], game["game_id"]))
        # A late tip at a neutral site (Las Vegas, Maui): ESPN's schedule date is the evening
        # it's played, ncaa.com's is the next day.
        if (game["listed_date"] == (d + dt.timedelta(days=1)).isoformat()
                and small_hours(game["tipoff_utc"], game["listed_date"])):
            conn.execute("UPDATE games SET date=? WHERE game_id=?", (d.isoformat(), game["game_id"]))
    conn.commit()


def write_pbp_bundles(st: RunState, out_dir: Path) -> list[Path]:
    """One gzipped JSON-lines file per date: {"game_id", "source_game_id", "pbp"}."""
    paths = []
    for day, items in st.pbp_bundles.items():
        sid = items[0][0]
        p = out_dir / str(sid) / f"pbp-{day}.jsonl.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(p, "wb") as fh:
            for _, gid, game_id, raw in sorted(items, key=lambda x: x[1]):
                fh.write(b'{"game_id":%d,"source":"ncaa","source_game_id":"%s","pbp":'
                         % (game_id, gid.encode()))
                fh.write(raw.strip())
                fh.write(b"}\n")
        paths.append(p)
    return paths


def coverage(st: RunState) -> dict:
    return {div: {"finals": st.finals[div], "with_box": st.with_box[div],
                  "pct": round(st.with_box[div] / st.finals[div], 4) if st.finals[div] else None}
            for div in config.DIVISIONS}
