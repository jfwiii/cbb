"""Keeps the Methodology page in step with the code (owner's rule, January 2, 2027).

Three checks:
  1. Numbers: every number in FACTS is read from the code and has to appear in that entry on the page.
  2. Reread: when the code behind an entry changes, or the entry's own text does, the entry is flagged
     until someone rereads the two together and records it.
  3. Coverage: every entry names its code, and every file in pipeline/ and site/lib/ is either behind an
     entry or listed in NOT_DESCRIBED, so a new feature can't go in without a decision.

  python -m tools.methodology                     what needs attention (exit code 1 if anything does)
  python -m tools.methodology reviewed "BPM" ...  record entries as reread ("all" for every flagged one)

Record an entry only after rereading it against the change. tests/test_methodology.py runs the same
checks, and .github/workflows/tests.yml runs them on every push.
"""
from __future__ import annotations

import ast
import hashlib
import html
import io
import json
import re
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "site/app/methodology/page.js"
LOG = Path(__file__).with_name("methodology_reviewed.json")

# Entry -> the code (or report) it describes. "file.py:a,b" means only those functions or constants.
SOURCES = {
    "Watch links": ["pipeline/streams.py", "data/streams.csv"],
    "How accurate is it?": ["reports/phase3/backtest.md"],
    "Team ratings": ["pipeline/ratings.py:fit,division_games,_solve"],
    "Luck and schedule": ["pipeline/ratings.py:compute_luck_sos"],
    "Last season's role": ["pipeline/ratings.py:Params,keep_for,prior_for"],
    "Home court": ["pipeline/ratings.py:Params,fit,predict"],
    "Game predictions": ["pipeline/ratings.py:predict,phi,write_predictions"],
    "Four factors": ["pipeline/factors.py"],
    "Season projection": ["pipeline/season_sim.py"],
    "Tournament odds": ["pipeline/bids.py", "pipeline/conf_tourney.py", "reports/phase4/tournament-odds.md"],
    "The projected bracket": ["pipeline/tournament.py:SEED_WEIGHT,project,_project_d2"],
    "Bracket simulation": ["pipeline/tournament.py:SIMS,DRIFT,simulate,model,build"],
    "The ratings blend": ["pipeline/composite.py:WEIGHTS,blend", "pipeline/tournament.py:composite",
                          "reports/phase4/tournament-weights.md"],
    "Lineup news in the tournament": ["pipeline/availability.py"],
    "Bracket Optimizer": ["site/lib/pool.mjs", "site/lib/pool.worker.mjs", "site/lib/calendar.mjs"],
    "Seeds": ["pipeline/seeds.py"],
    "Watch Score": ["pipeline/watch.py", "site/lib/quality.mjs", "site/lib/why.mjs"],
    "Excitement": ["pipeline/excitement.py", "site/lib/quality.mjs"],
    "Live scores": ["site/lib/live.js", "site/lib/feed.mjs", "site/netlify/functions/live.mjs"],
    "Live Excitement": ["site/lib/excite.mjs", "site/lib/live.js", "reports/phase5/live-excitement.md"],
    "BPM": ["pipeline/bpm.py"],
    "ORtg, usage and TS%": ["pipeline/players.py:oliver,season_players"],
    "Shot types and on-court numbers": ["pipeline/pbp.py", "pipeline/pbp_season.py"],
    "Opponent-adjusted player stats": ["pipeline/opp_adjust.py", "reports/phase5/opponent-adjusted.md"],
    "Missing players": ["pipeline/absences.py", "reports/phase5/absences.md"],
    "Where the data comes from": ["pipeline/espn.py", "pipeline/tips.py", "site/netlify/functions/dispatch-pipeline.mjs"],
    "Checking the box scores": ["pipeline/ingest.py:PACE,RECHECK_DAYS,ingest_game,recheck,drop_copies,finalize"],
    "How we test it": ["pipeline/backtest.py", "reports/phase3/backtest.md", "reports/phase4/blowouts-recency.md",
                       "reports/phase5/garbage-time.md", "reports/phase5/absences.md"],
}

# Plumbing and wording that the page has no reason to cover.
NOT_DESCRIBED = {
    "pipeline/__init__.py", "pipeline/__main__.py", "pipeline/config.py", "pipeline/crosswalk.py", "pipeline/db.py",
    "pipeline/fetch.py", "pipeline/names.py", "pipeline/ncaa.py", "pipeline/publish.py", "pipeline/team_names.py",
    "pipeline/conferences.py", "pipeline/glossary.py", "pipeline/profiles.py",
    "pipeline/site_data.py", "site/lib/clock.mjs", "site/lib/data.js", "site/lib/matchup.mjs",
}


def facts() -> list[tuple[str, str]]:
    """(entry, text that has to be in it), built from the values the code uses."""
    from pipeline import (absences, availability, bids, bpm, composite, excitement, opp_adjust, pbp, ratings,
                          season_sim, tournament, watch)
    P, pc = ratings.Params(), lambda x: f"{round(100 * x)}%"
    js = lambda f, pat: float(re.search(pat, (ROOT / f).read_text()).group(1))
    month = lambda md: f"{'January February March April'.split()[int(md[:2]) - 1]} {int(md[3:])}"
    L = dict(bids.LABELS)
    half = {0.5: "half"}[availability.SHARE]
    quarter = {0.25: "quarter"}
    fifth = {0.2: "fifth"}[watch.EXTREME_SHARE]
    alive, late = js("site/lib/live.js", r"ALIVE = ([\d.]+)"), js("site/lib/live.js", r"LATE = (\d+)")
    w = composite.WEIGHTS["d1"]
    season = f"{excitement.REF_SEASON - 1}–{excitement.REF_SEASON % 100}"
    backtest = (ROOT / "reports/phase3/backtest.md").read_text()
    cells = lambda row: [float(x.strip(" %").replace(",", "")) for x in            # the all-divisions table comes first
                         re.search(row + r" \|(.+?)\|\n", backtest).group(1).split("|")]
    ours, last, home = cells("Tuned model"), cells("Baseline: last season.s final ratings"), cells("Baseline: home court only")
    bins = {k: (float(n.replace(",", "")), float(a)) for k, n, a in
            re.findall(r"\| (\d+-\d+)% \| ([\d,]+) \| [\d.]+% \| ([\d.]+)%", backtest)}
    (n1, up), (n2, down) = bins["70-80"], bins["20-30"]                 # home favorites, and road ones
    out = [
        ("How accurate is it?", f"winner in {ours[5]:.0f}% of games"),
        ("How accurate is it?", f"home team would have gotten {home[5]:.0f}%"),
        ("How accurate is it?", f"final ratings, {last[5]:.0f}%"),
        ("How accurate is it?", f"Off by about {ours[1]:.0f} points"),
        ("How accurate is it?", f"missed by {home[1]:.0f}."),
        ("How accurate is it?", f"70–80% chance won about {(n1 * up + n2 * (100 - down)) / (n1 + n2):.0f}% of the time"),
        ("Last season's role", f"starts from {pc(P.prior_keep)} of last season's"),
        ("Game predictions", f"shrink the gap by {pc(1 - P.conf_scale)}"),
        ("Season projection", f"{season_sim.SIMS:,} times"),
        ("Tournament odds", f"Lock {pc(L['lock'])} or more"),
        ("Tournament odds", f"Near-Lock {round(100 * L['near'])}–{pc(L['lock'])}"),
        ("Tournament odds", f"Solidly In {round(100 * L['solid'])}–{pc(L['near'])}"),
        ("Tournament odds", f"On the Bubble {round(100 * L['bubble'])}–{pc(L['solid'])}"),
        ("Tournament odds", f"Outside Looking In {round(100 * L['outside'])}–{pc(L['bubble'])}"),
        ("Tournament odds", f"Must Win Conference Tournament Under {pc(L['outside'])}"),
        *[("Tournament odds", f"{month(bids.SELECTION[d])} in {d.upper()}") for d in ("d1", "d2", "d3")],
        ("Bracket simulation", f"{tournament.SIMS:,} times"),
        *[("The ratings blend", f"{n} {pc(w[k])}") for n, k in
          (("KenPom", "kenpom"), ("Torvik", "torvik"), ("Ours", "site"), ("Massey", "massey"))],
        ("Lineup news in the tournament", f"counts at {half} of"),
        ("Watch Score", f"Quality {pc(watch.W_CQ)}"), ("Watch Score", f"Style {pc(watch.W_X)}"),
        ("Watch Score", f"Stakes {pc(watch.W_S)}"),
        ("Watch Score", f"A {quarter[watch.Q_FLOOR]} of the closeness"),
        ("Watch Score", f"A {quarter[js('site/lib/quality.mjs', r'Q_FLOOR = ([0-9.]+)')]} of the closeness"),
        ("Watch Score", f"A {fifth} is for teams with"),
        ("Watch Score", f"move by {round(100 * watch.S_FULL_SWING)} points"),
        ("Watch Score", f"move by {js('site/lib/why.mjs', r'FULL = ([0-9.]+)'):.0f} points"),
        ("Watch Score", f"No. {bids.TOP['d1'] // 4} or better in D1, No. {bids.TOP['d2']} in the region in D2 and "
                        f"the top {bids.TOP['d3']} in D3"),
        ("Watch Score", f"A typical game is {watch.scaled(36):.0f}."),
        ("Watch Score", "set from games across the whole 2025–26 season"),
        ("Excitement", f"every game of {season}"),
        ("Live scores", f"when {late / 60:.0f} minutes or less"),
        ("Live scores", f"at least a {pc(alive)} chance"),
        ("Live Excitement", {300: "starting five minutes in"}[js("site/lib/live.js", r"SOON = (\d+)")]),
        ("BPM", f"a made 3 is +{bpm.OFF_VALUE['p3m']:.1f}, a turnover −{abs(bpm.OFF_VALUE['tov']):.1f}"),
        ("Shot types and on-court numbers", f"within {pbp.TRANSITION_SEC} seconds"),
        ("Missing players", f"averaging {absences.MIN_MPG} or more minutes"),
        ("Missing players", f"up to {absences.MAX_MISSED} in a row"),
        ("Missing players", f"within the last {({2: 'two'})[absences.BACK_FOR]} games after missing "
                            f"{({3: 'three'})[absences.BACK_MISSED]} or more"),
        ("The ratings blend", {0.5: "half ours and half Massey's"}[composite.WEIGHTS["d2"]["site"]]),
    ]
    return out


def claims() -> list[str]:
    """Statements that hold only while a setting stays where it is; returns the ones that don't."""
    from pipeline import glossary, ratings, watch
    P, bad = ratings.Params(), []
    if P.half_life_days < 365 or P.blowout_cap < 50:
        bad.append("Last season's role: says older games and blowouts count fully, and the settings now discount them")
    if P.hca_mode == "conf":
        bad.append("Home court: says the edge is the same for every team in a division")
    games = re.search(r"Tuned model \| ([\d,]+)", (ROOT / "reports/phase3/backtest.md").read_text()).group(1)
    if f"Based on {games} games" not in PAGE.read_text():
        bad.append(f"How accurate is it?: the backtest covers {games} games, and the entry doesn't say so")
    d = next(x[2] for x in glossary.GLOSSARY if x[0] == "Watch")
    for n, v in (("quality", watch.W_CQ), ("style", watch.W_X), ("stakes", watch.W_S)):
        if f"{round(100 * v)}% {n}" not in d:
            bad.append(f"Watch Score: the glossary's {n} share doesn't match the code")
    return bad


def entries(src: str | None = None) -> dict[str, str]:
    """Entry title -> its text as a reader sees it."""
    src = PAGE.read_text() if src is None else src
    parts = re.split(r'^    \["([^"]+)", (?=")', src.split("const SECTIONS = [", 1)[1].split("export default", 1)[0], flags=re.M)
    out = {}
    for title, body in zip(parts[1::2], parts[2::2]):
        body = re.sub(r"<Rows rows=\{\[(.*?)\]\} />",                            # tables
                      lambda m: re.sub(r'\["([^"]*)", "([^"]*)"\],?', r" \1 \2 ", m.group(1)), body)
        body = re.sub(r"\n  \](\]|, ).*", "", body, flags=re.S)                      # the next section's heading
        body = html.unescape(re.sub(r"</?[a-zA-Z]*[^<>]*?>", " ", body))
        out[title] = re.sub(r"\s+([.,:;])", r"\1", re.sub(r"\s+", " ", body)).replace("’", "'").strip()
    return out


def _python(path: Path, names: list[str]) -> str:
    """Code without comments, docstrings or layout; only the named pieces if any are given."""
    src = path.read_text()
    tree, lines = ast.parse(src), src.splitlines(keepends=True)
    drop = {(n.body[0].lineno, n.body[0].col_offset) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n) is not None}
    spans = None
    if names:
        found = {}
        for n in tree.body:
            ids = ([n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else
                   [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else [])
            found.update({i: (n.lineno, n.end_lineno) for i in ids})
        if set(names) - set(found):
            raise SystemExit(f"{path.name}: no {', '.join(sorted(set(names) - set(found)))} (update SOURCES in tools/methodology.py)")
        spans = [found[n] for n in names]
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    return " ".join(t.string for t in tokenize.generate_tokens(io.StringIO("".join(lines)).readline)
                    if t.type not in skip and t.start not in drop
                    and (spans is None or any(a <= t.start[0] <= b for a, b in spans)))


def _source(spec: str) -> str:
    name, _, only = spec.partition(":")
    path = ROOT / name
    if path.suffix == ".py":
        return _python(path, only.split(",") if only else [])
    text = path.read_text()
    if path.suffix in (".js", ".mjs"):
        text = re.sub(r"(^|\s)//.*", " ", re.sub(r"/\*.*?\*/", " ", text, flags=re.S), flags=re.M)
    return re.sub(r"\s+", " ", text)


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:12]


def current() -> dict[str, dict[str, str]]:
    page = entries()
    return {t: {"page": _hash(page[t]), **{s: _hash(_source(s)) for s in SOURCES[t]}} for t in SOURCES if t in page}


def reread(log: dict | None = None) -> dict[str, list[str]]:
    """Entry -> what changed since it was last reread."""
    log = json.loads(LOG.read_text()) if log is None and LOG.exists() else log or {}
    return {t: ch for t, now in current().items()
            if (ch := [k for k, v in now.items() if log.get(t, {}).get(k) != v] + [k for k in log.get(t, {}) if k not in now])}


def coverage() -> list[str]:
    page, out = entries(), []
    out += [f"{t}: on the page, but not in SOURCES" for t in page if t not in SOURCES]
    out += [f"{t}: in SOURCES, but not on the page" for t in SOURCES if t not in page]
    used = {s.partition(":")[0] for v in SOURCES.values() for s in v}
    files = {p.relative_to(ROOT).as_posix() for d, g in (("pipeline", "*.py"), ("site/lib", "*.*js"), ("site/lib", "*.js"))
             for p in (ROOT / d).glob(g)}
    out += [f"{f}: new file; describe it on the page or add it to NOT_DESCRIBED" for f in sorted(files - used - NOT_DESCRIBED)]
    out += [f"{f}: listed in NOT_DESCRIBED, but gone" for f in sorted(NOT_DESCRIBED - files)]
    return out


def numbers() -> list[str]:
    page = entries()
    return [f'{t}: the code says "{s}", and the page doesn\'t' for t, s in facts() if s not in page.get(t, "")] + claims()


def main(argv: list[str]) -> int:
    if argv[:1] == ["reviewed"]:
        flagged, now = reread(), current()
        names = list(flagged) if argv[1:] == ["all"] else argv[1:]
        if not names or set(names) - set(now):
            print("name entries as they appear on the page:", ", ".join(now))
            return 2
        log = json.loads(LOG.read_text()) if LOG.exists() else {}
        log.update({n: now[n] for n in names})
        LOG.write_text(json.dumps({t: log[t] for t in SOURCES if t in log}, indent=1) + "\n")
        print("recorded:", ", ".join(names))
        return 0
    problems = coverage() + numbers()
    flagged = reread()
    for p in problems:
        print("FIX    ", p)
    for t, ch in flagged.items():
        print(f"REREAD  {t}: changed since last reread: {', '.join('its text' if c == 'page' else c for c in ch)}")
    print(f"{len(entries())} entries, {len(facts())} numbers checked; {len(problems)} to fix, {len(flagged)} to reread")
    return 1 if problems or flagged else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
