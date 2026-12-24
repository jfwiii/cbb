"""Tournament composite: hand-saved KenPom, Massey and Torvik ratings blended with the site's own.

    python -m pipeline.composite --date 2027-03-14 --kenpom private/kenpom.mhtml \\
        --massey private/massey.mhtml --torvik private/2027_team_results_daily.zip

KenPom and Massey turn away automated requests and Torvik's robots.txt bars automated reading, so
a person saves each page in a browser ("Save page as", single file or HTML; text copied from the
page also works). Nothing here fetches anything. The saved tables stay in /private/ (ignored by
git); only the blend is written to data/composite/.

Each source is put on the same scale (the site's AdjEM: points per 100 possessions against an
average division team) by matching its mean and spread over the teams they share, then averaged.
Massey uses its power rating, not its rank. D2 uses Massey and the site only.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import email
import email.utils
import html
import io
import json
import re
import sqlite3
import statistics
import sys
import zipfile
from pathlib import Path

# D1 weights were fitted on 2021-2026: reports/phase4/tournament-weights.md
WEIGHTS = {"d1": {"kenpom": 0.35, "torvik": 0.25, "site": 0.25, "massey": 0.15},
           "d2": {"massey": 0.50, "site": 0.50}}
MIN_MATCHED = 0.97          # share of the division each source must cover
ALIASES = Path(__file__).resolve().parent.parent / "data" / "rating_aliases.csv"
_NUM = re.compile(r"^[+\-]?(\d+\.?\d*|\.\d+)$")


def key(name: str) -> str:
    s = html.unescape(name).lower().replace("&", " and ").replace("'", "").replace("’", "").replace(".", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\bstate\b", "st", s).strip()


def load(raw: bytes) -> tuple[str, str]:
    """A saved page's text, and the UTC date it was saved (single-file .mhtml only, else "")."""
    if re.search(rb"^content-type:\s*multipart/related", raw[:4000], re.I | re.M):
        msg = email.message_from_bytes(raw)
        page = next(p for p in msg.walk() if p.get_content_type() == "text/html")   # the rest are ads
        saved = email.utils.parsedate_to_datetime(msg["Date"]) if msg["Date"] else None
        return (page.get_payload(decode=True).decode("utf-8", "replace"),
                saved.astimezone(dt.timezone.utc).date().isoformat() if saved else "")
    return raw.decode("utf-8-sig", "replace"), ""


def rows(text: str) -> list[list[str]]:
    """Table rows as cells, from saved HTML, pasted text (tabs) or CSV. A line break marks a new
    block inside an HTML cell."""
    if re.search(r"<t[dr][\s>]", text, re.I):
        out = []
        for tr in re.findall(r"<tr[\s>].*?(?=<tr[\s>]|</table|\Z)", text, re.I | re.S):
            cells = re.findall(r"<t[dh][^>]*>(.*?)(?=<t[dh][\s>]|</t[dhr]>|\Z)", tr, re.I | re.S)
            out.append(["\n".join(" ".join(html.unescape(re.sub(r"<[^>]+>", " ", b)).split())
                                  for b in re.split(r"<div[^>]*>|<br\s*/?>", c, flags=re.I)).strip()
                        for c in cells])
        return out
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if sum("\t" in ln for ln in lines) > len(lines) / 4:
        return [[c.strip() for c in ln.split("\t")] for ln in lines]
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO("\n".join(lines)))]


def num(s: str) -> float | None:
    s = s.strip().replace("−", "-")
    return float(s) if _NUM.match(s) else None


def read_kenpom(text: str) -> dict[str, float]:
    """{team name: net rating} from the front-page table: Rk, Team, Conf, W-L, Net, ORtg, rank, DRtg, ..."""
    out = {}
    for r in rows(text):
        if len(r) < 8 or not r[0].isdigit() or not re.match(r"^\d+-\d+$", r[3]):
            continue
        net, o, d = num(r[4]), num(r[5]), num(r[7])
        if None in (net, o, d):
            continue
        if abs(net - (o - d)) > 0.25:
            raise ValueError(f"KenPom columns don't add up for {r[1]}: {net} vs {o} - {d}")
        out[re.sub(r"\s*\d+\*?$|\*$", "", r[1]).strip()] = net      # tournament seed after the name
    return out


def read_massey(text: str) -> dict[str, float]:
    """{team name: power rating}. The columns are found by their headings (Team, Pwr)."""
    out, t, p = {}, None, None
    for r in rows(text):
        low = [c.lower() for c in r]
        pwr = next((i for i, c in enumerate(low) if re.match(r"^(pwr|power)\b", c)), None)
        if "team" in low and pwr is not None:
            t, p = low.index("team"), pwr
            continue
        if t is None or len(r) <= max(t, p):
            continue
        v = re.findall(r"[+\-]?\d+\.\d+", r[p])          # the rank may share the cell
        name = r[t].split("\n")[0]                        # the conference is on the next line
        if v and name:
            out[name] = float(v[0])
    return out


def read_torvik(raw: bytes, date: str) -> tuple[dict[str, float], str]:
    """{team name: AdjO - AdjD} from the season's daily file, as of `date`, and the date used."""
    if raw[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(raw))
        raw = z.read(next(n for n in z.namelist() if n.endswith(".csv")))
    want, best, out = date.replace("-", ""), "", {}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if r["date"] > want or r["date"] < best:
            continue
        if r["date"] > best:
            best, out = r["date"], {}
        out[r["team"]] = float(r["adjoe"]) - float(r["adjde"])
    return out, f"{best[:4]}-{best[4:6]}-{best[6:]}" if best else ""


class Names:
    """Matches a rating site's team names to team ids."""

    def __init__(self, conn: sqlite3.Connection, season: int, div: str):
        self.ids, seen = {}, {}
        slugs = {}
        for t, slug, name, full in conn.execute(
                "SELECT t.team_id, slug, t.name, full_name FROM teams t JOIN team_seasons s USING (team_id) "
                "WHERE season_id=? AND division=?", (season, div)):
            slugs[slug] = t
            for n in {key(name), key(full or name), key(slug)}:
                seen.setdefault(n, set()).add(t)
        self.ids = {n: next(iter(s)) for n, s in seen.items() if len(s) == 1}
        self.teams = set(slugs.values())
        if ALIASES.exists():
            with open(ALIASES, newline="") as fh:
                self.ids.update({key(r["name"]): slugs[r["slug"]] for r in csv.DictReader(fh) if r["slug"] in slugs})

    def match(self, source: str, got: dict[str, float]) -> dict[int, float]:
        out, by, missing = {}, {}, []
        for n, v in got.items():
            t = self.ids.get(key(n))
            if t is None:
                missing.append(n)
            elif t in out:
                raise ValueError(f"{source}: {by[t]!r} and {n!r} both match team {t}")
            else:
                out[t], by[t] = v, n
        if len(out) < MIN_MATCHED * len(self.teams):
            raise ValueError(f"{source}: only {len(out)} of {len(self.teams)} teams matched; "
                             f"unmatched names: {sorted(missing)[:40]}")
        if missing:
            print(f"{source}: no match for {sorted(missing)} (add them to data/rating_aliases.csv)", file=sys.stderr)
        return out


def blend(sources: dict[str, dict[int, float]], site: dict[int, float], weights: dict[str, float]) -> dict[int, float]:
    """Weighted average on the site's scale. A team missing from a source uses the others' weights."""
    scaled = {}
    for name, got in {**sources, "site": site}.items():
        if not weights.get(name):
            continue
        both = sorted(got.keys() & site.keys())
        a, b = [got[t] for t in both], [site[t] for t in both]
        k = statistics.pstdev(b) / statistics.pstdev(a)
        ma, mb = statistics.fmean(a), statistics.fmean(b)
        scaled[name] = {t: mb + k * (v - ma) for t, v in got.items()}
    out = {}
    for t in site:
        have = [(weights[n], s[t]) for n, s in scaled.items() if t in s]
        if have:
            out[t] = sum(w * v for w, v in have) / sum(w for w, _ in have)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", default="data/cbb.sqlite")
    ap.add_argument("--div", default="d1", choices=sorted(WEIGHTS))
    ap.add_argument("--date", required=True, help="ratings through this date")
    for s in ("kenpom", "massey", "torvik"):
        ap.add_argument(f"--{s}", type=Path)
    ap.add_argument("--weights", help='for example "kenpom=50,massey=25,torvik=25"')
    ap.add_argument("--out", type=Path, default=Path("data/composite"))
    a = ap.parse_args(argv)
    w = dict(WEIGHTS[a.div])
    if a.weights:
        w = {k.strip(): float(v) for k, v in (x.split("=") for x in a.weights.split(","))}
        if set(w) - {"kenpom", "massey", "torvik", "site"}:
            ap.error(f"unknown source in {sorted(w)}")
    total = sum(w.values())
    w = {k: v / total for k, v in w.items() if v}
    absent = [s for s in w if s != "site" and not getattr(a, s)]
    if absent:
        ap.error(f"weights use {absent} but no file was given")
    conn = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    d = dt.date.fromisoformat(a.date)
    names = Names(conn, d.year + (d.month > 8), a.div)
    day = conn.execute("SELECT max(date) FROM ratings_daily WHERE date<=?", (a.date,)).fetchone()[0]
    site = {t: em for t, em in conn.execute("SELECT team_id, adj_em FROM ratings_daily WHERE date=?", (day,))
            if t in names.teams and em is not None}
    if not site or (d - dt.date.fromisoformat(day)).days > 3:
        raise ValueError(f"the site's latest ratings are from {day}")
    got, as_of = {}, {"site": day}
    for s in ("kenpom", "massey"):
        if s in w:
            text, saved = load(getattr(a, s).read_bytes())
            if saved and not 0 <= (dt.date.fromisoformat(saved) - d).days <= 5:
                raise ValueError(f"the {s} page was saved on {saved}, not just after {a.date}")
            as_of[s] = f"saved {saved}" if saved else "save date unknown"
            got[s] = names.match(s, {"kenpom": read_kenpom, "massey": read_massey}[s](text))
    if "torvik" in w:
        t, as_of["torvik"] = read_torvik(a.torvik.read_bytes(), a.date)
        if not t or (d - dt.date.fromisoformat(as_of["torvik"])).days > 3:
            raise ValueError(f"the Torvik file's latest ratings are from {as_of['torvik'] or 'after ' + a.date}")
        got["torvik"] = names.match("torvik", t)
    out = blend(got, site, w)
    slug = dict(conn.execute("SELECT team_id, slug FROM teams"))
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"{a.div}-{a.date}.json"
    path.write_text(json.dumps({"div": a.div, "date": a.date, "weights": w, "as_of": as_of, "ratings": {
        slug[t]: round(v, 2) for t, v in sorted(out.items(), key=lambda x: -x[1])}}, indent=0) + "\n")
    print(f"{path}: {len(out)} teams, " + ", ".join(f"{k} {v:.1%}" for k, v in w.items()))
    for s, r in got.items():        # a wrong file or date shows up here
        both = r.keys() & site.keys()
        print(f"  {s}: {len(r)} teams, correlation with the site "
              f"{statistics.correlation([r[t] for t in both], [site[t] for t in both]):.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
