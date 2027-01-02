"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { addDays, byRegion, fmtDate, lastNight, onNow, pct0, stillOn, tipET, todayET, useData } from "@/lib/data";
import { feedCovers, liveLine, liveOdds, useLive, useLiveExcitement } from "@/lib/live";
import { ConfName, DivPill, Loading, Seed, Stream, Tags, TeamLink, QUALITY_T, playedQuality } from "@/components/ui";
import Why from "@/components/Why";
import { playedWhy, qualityWhy, stakesWhy, stylePlayedWhy, styleWhy } from "@/lib/why.mjs";

const n100 = (v) => (v == null ? "—" : Math.round(100 * v));
const val = (v) => (v == null ? "—" : v);

function TeamLine({ s, won }) {
  return (
    <div className="gteam">
      <DivPill div={s.div} />
      <span className={`tm ${won ? "win" : ""}`}><Seed n={s.seed} /><TeamLink slug={s.slug} div={s.div} name={s.name} /></span>
      <span className="meta">{s.rk ? `#${s.rk} · ` : ""}{s.w}-{s.l}{s.conf ? <> · <ConfName short={s.conf_short} name={s.conf_name} mid={s.conf_mid} conf={s.conf} /></> : ""}{s.town ? <span className="gtown">{s.town}</span> : null}</span>
    </div>
  );
}

// Every block is five rows of the same height (heading, column labels, away, home, third
// line), so the numbers line up with the teams when the blocks sit side by side.
function Postgame({ g }) {
  const e = g.excitement, b = g.box;
  const eff = (k) => b?.[k] || [];
  const rate = (k) => ({ className: "v", title: b ? `${g[k].name}: points per 100 possessions` : undefined });
  const pctTitle = "Percentile within the division this season: ORtg among all team-games, possessions as pace per 40 minutes";
  return (
    <div className="gblk gpost">
      <span className="hd">Postgame</span><span className="hd lnk"><Link href={`/game/?id=${g.id}`}>Result ›</Link></span>
      <span title="The Watch Score formula with what actually happened: Quality and Style as played, Stakes from before the game">Excitement</span><span className="v exc">{val(e?.excitement)}</span>
      <span className="sub c2 l2">Ratings</span><span className="sub v" title={pctTitle}>Pct</span>
      <span title={QUALITY_T}>Quality</span><span className="v"><Why title="Quality" lines={playedWhy(e)}>{val(playedQuality(e))}</Why></span>
      <span className="l2">ORtg</span><span {...rate("away")}>{val(eff("away")[0]?.toFixed(1))}</span><span className="v dim" title={pctTitle}>{val(eff("away")[1])}</span>
      <span title="Pace, efficiency, threes, dunks and transition">Style</span><span className="v"><Why title="Style" lines={stylePlayedWhy(e, b)}>{val(e?.style)}</Why></span>
      <span className="l2">ORtg</span><span {...rate("home")}>{val(eff("home")[0]?.toFixed(1))}</span><span className="v dim" title={pctTitle}>{val(eff("home")[1])}</span>
      <span title="How much the result could move conference title, NCAA tournament and top-seed chances, from before the game">Stakes</span><span className="v"><Why title="Stakes, before the game" lines={e?.stakes == null ? [] : stakesWhy(g, g.components)}>{val(e?.stakes)}</Why></span>
      <span className="l2" title="Possessions per team">Poss</span><span className="v">{val(b?.poss?.toFixed(1))}</span><span className="v dim" title={pctTitle}>{val(b?.poss_pct)}</span>
    </div>
  );
}

const LIVE_EXC = "Where the game's Excitement is heading, from the play-by-play so far: the final number if the rest goes as expected from here. Updates every two minutes";

function LiveExcitement({ g, e, over }) {
  return (
    <div className="gblk glive" title={over ? "From the play-by-play; the overnight update makes it official" : LIVE_EXC}>
      <span className="hd c2">{over ? "Just ended" : "Live"}</span>
      <span>Excitement</span><span className="v exc">{e.excitement}</span>
      <span>Quality</span><span className="v"><Why title="Quality" lines={playedWhy(e, !over)}>{playedQuality(e)}</Why></span>
      <span>Style</span><span className="v"><Why title="Style" lines={stylePlayedWhy(e, null, !over)}>{e.style}</Why></span>
      <span>Stakes</span><span className="v"><Why title="Stakes, before the game" lines={stakesWhy(g, g.components)}>{e.stakes}</Why></span>
    </div>
  );
}

function Pregame({ g, final }) {
  const c = g.components || {};
  const fav = g.home_win_prob == null ? null : g.home_win_prob >= 0.5 ? [g.home, g.home_win_prob] : [g.away, 1 - g.home_win_prob];
  return (
    <div className="gblk gpre">
      <span className="hd">Pregame</span><span className="hd lnk">{final ? null : <Link href={`/game/?id=${g.id}`}>Matchup ›</Link>}</span>
      <span className="sub">Watch Score</span><span className="v watch">{g.watch == null ? "—" : Math.round(g.watch)}</span><span className="sub proj">Projection</span>
      <span title="How likely a close game is, weighted toward two good teams">Quality</span><span className="v"><Why title="Quality" lines={qualityWhy(g, c)}>{n100(c.close_good)}</Why></span>
      <span className="proj" title={fav?.[0].name}>{fav ? fav[0].name : g.crossover ? "Crossover" : "—"}</span>
      <span title="How fast and high-scoring the game should be, plus a little for a contrast of styles">Style</span><span className="v"><Why title="Style" lines={styleWhy(g, c)}>{n100(c.style)}</Why></span>
      <span className="proj">{fav ? pct0(fav[1]) : g.crossover ? "records only" : ""}</span>
      <span title="How much the result could move conference title, NCAA tournament and top-seed chances">Stakes</span><span className="v"><Why title="Stakes" lines={stakesWhy(g, c)}>{n100(c.stakes)}</Why></span>
      <span className="proj">{g.poss ? `${Math.round(g.poss)} poss` : ""}</span>
    </div>
  );
}

/** Games worth switching to right now, best first. */
function SwitchNow({ games, rank }) {
  const [all, setAll] = useState(false);
  if (!games.length) return null;
  const sorted = [...games].sort((a, b) => rank(b) - rank(a));
  return (
    <div className="switchnow">
      <div className="sw-h" title="8 minutes or less left, or overtime, and the trailing team still has at least a 20% chance. Scores run a minute or two behind.">Switch to {games.length > 1 ? "these" : "this"} now</div>
      {sorted.slice(0, all ? undefined : 5).map((g) => (
        <div key={g.id} className="sw-r"><a href={`#g${g.id}`}>
          <span className="onnow">● {g._line.label}</span>
          <span className="sw-t"><Seed n={g.away.seed} />{g.away.name} <b>{g._line.away}</b> · <Seed n={g.home.seed} />{g.home.name} <b>{g._line.home}</b></span>
          <span className="sw-m">{[g.tv, liveOdds(g, g._line)].filter(Boolean).join(" · ")}</span>
        </a>{g.tv ? null : <Stream s={g.stream} />}</div>
      ))}
      {sorted.length > 5 ? <button className="fb" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${sorted.length}`}</button> : null}
    </div>
  );
}

function WatchCard({ g, date, live, line, always, onExc }) {
  const final = g.status === "final";
  const L = line && line.state !== "pre" ? line : null;      // live or just finished
  const over = final || L?.state === "final";
  const [card, exc] = useLiveExcitement(g, final ? null : L, always);
  const rating = exc?.excitement;
  useEffect(() => { if (rating != null) onExc(g.id, rating); }, [g.id, rating, onExc]);
  const pts_ = (s) => (L ? L[s === g.home ? "home" : "away"] : s.pts);
  const won = (s, o) => over && pts_(s) != null && pts_(o) != null && pts_(s) > pts_(o);
  const pts = (s, o) => over || L ? <span className={`gpts ${won(s, o) ? "win" : ""}`}>{pts_(s)}</span>
    : <span className="gpts muted" title="Projected score">{s.pred != null ? Math.round(s.pred) : ""}</span>;
  const when = final ? "FINAL" : L ? (L.state === "final" ? L.label : <span className="onnow">● {L.label}</span>) : g.status === "live" ? "LIVE" : ["postponed", "canceled"].includes(g.status) ? g.status.toUpperCase() : tipET(g.tip, date);
  return (
    <div className={`gcard ${line?.close ? "gclose" : ""}`} id={`g${g.id}`} ref={card}>
      <div className="gblk gmain">
        <div className="gwhen">{when}
          {!over && !L && g.status !== "live" && g.tip_src === "school" ? <span title="Time from the home team's schedule page (ncaa.com lists a different time)" style={{ color: "var(--gold)" }}>*</span> : null}
          {over ? "" : g.tv ? ` · ${g.tv}` : <Stream s={g.stream} pre=" · " />}
          {live && !line ? <span className="onnow" title="Probably on now, going by the tip time (no live score for this game)"> · ● ON NOW</span> : null}</div>
        <div className="gnote">{[g.tourney, g.neutral && !g.tourney?.startsWith("NCAA") ? "(neutral)" : "", L?.state === "live" ? liveOdds(g, L) : ""].filter(Boolean).join(" · ")}</div>
        {pts(g.away, g.home)}<TeamLine s={g.away} won={won(g.away, g.home)} />
        {pts(g.home, g.away)}<TeamLine s={g.home} won={won(g.home, g.away)} />
        <span /><Tags tags={g.tags} max={3} />
      </div>
      {final ? <Postgame g={g} /> : exc ? <LiveExcitement g={g} e={exc} over={over} /> : null}
      <Pregame g={g} final={final} />
    </div>
  );
}

export default function Tonight() {
  const params = useSearchParams();
  const router = useRouter();
  const asked = params.get("date");
  const [div, setDiv] = useState("all");
  const [minScore, setMin] = useState(0);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const i = setInterval(() => setNow(Date.now()), 60000); return () => clearInterval(i); }, []);
  // The day the page opens on: today in ET, but after midnight still last night until its last
  // game ends (5 AM at the latest). A page already showing last night stays there until then, so
  // it doesn't jump to a new day the moment a game ends. null while finding out.
  const today = todayET(now), late = lastNight(now);
  const [held, setHeld] = useState(null);
  const slateDay = !late ? today : held === late || held === today ? held : null;
  const date = asked || slateDay || late;
  const [live, setLive] = useState(false);
  const [sort, setSort] = useState("exc");      // for On now
  const got = useData(`tonight/${date}.json`);
  const state = got.data && got.data.date !== date ? { data: null, error: null, loading: true } : got;
  const current = feedCovers(date, now);
  const feed = useLive(useMemo(() => (current ? (state.data?.games || []).map((g) => ({ ...g, _date: date })) : []),
    [current, state.data, date]), now);
  const deciding = !asked && !slateDay;
  const [waited, setWaited] = useState(false);
  useEffect(() => {
    setWaited(false);
    if (!deciding || !state.data) return undefined;
    const i = setTimeout(() => setWaited(true), 5000);
    return () => clearTimeout(i);
  }, [deciding, state.data]);
  useEffect(() => {
    if (asked) setHeld(null);
    else if (slateDay) setHeld(slateDay);
    else if (state.error) setHeld(today);
    else if (state.data) {
      const on = stillOn(state.data, feed, now, waited);
      if (on != null) setHeld(on ? late : today);
    }
  }, [asked, slateDay, state.data, state.error, feed, now, waited, today, late]);
  const go = (d) => router.push(d === slateDay ? "/" : `/?date=${d}`);

  return (
    <>
      <div className="sh">
        <div className="st">{!asked || asked === slateDay ? "Today's Games" : "Games"}</div>
        <div className="sd">Ranked by {current && live && sort === "exc" ? <Link href="/methodology/#live-excitement">live Excitement</Link> : <Link href="/methodology/#watch-score">Watch Score</Link>}</div>
      </div>
      <div className="datenav">
        <button className="fb" onClick={() => go(addDays(date, -1))}>◀ Prev</button>
        <span className="day">{deciding ? "\u00a0" : fmtDate(date, { weekday: "long", month: "short", day: "numeric" })}</span>
        <button className="fb" onClick={() => go(addDays(date, 1))}>Next ▶</button>
        {asked && asked !== slateDay ? <button className="fb" onClick={() => router.push("/")}>Today</button> : null}
        <span className="spacer" />
        {current ? <button className={`fb ${live ? "on" : ""}`} onClick={() => setLive(!live)} title="Games being played right now">● On now</button> : null}
        <div className="fbtns">
          {["all", "d1", "d2", "d3"].map((d) => (
            <button key={d} className={`fb ${div === d ? "on" : ""}`} onClick={() => setDiv(d)}>{d === "all" ? "ALL" : d.toUpperCase()}</button>
          ))}
        </div>
        <label className="lbl" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          Min {minScore}
          <input type="range" min="0" max="80" step="5" value={minScore} onChange={(e) => setMin(+e.target.value)} />
        </label>
      </div>
      <Loading state={deciding ? { data: null, error: null, loading: true } : state.error ? { ...state, error: { message: "No slate published for this date yet (the slate covers 3 days back to 7 days ahead)" } } : state}>
        {(data) => <Slate data={data} div={div} minScore={minScore} live={current && live} now={now} feed={feed} sort={sort} setSort={setSort} />}
      </Loading>
    </>
  );
}

function Slate({ data, div, minScore, live, now, feed, sort, setSort }) {
  const [conf, setConf] = useState("");
  const [region, setRegion] = useState("");
  useEffect(() => { setConf(""); setRegion(""); }, [div]);
  // teams in the chosen division on this date: their conferences and (D2) regions
  const sides = useMemo(() => data.games.flatMap((g) => [g.home, g.away]).filter((s) => s.div === div), [data, div]);
  const regions = useMemo(() => [...new Set(sides.map((s) => s.region).filter(Boolean))].sort(byRegion), [sides]);
  const confs = useMemo(() => {
    const m = new Map(sides.filter((s) => s.conf && (!region || s.region === region))
      .map((s) => [s.conf, s.conf_short || s.conf.toUpperCase()]));
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [sides, region]);
  const match = (s) => s.div === div && (!region || s.region === region) && (!conf || s.conf === conf);
  const all = useMemo(() => data.games.map((g) => {
    const line = liveLine(feed, g, data.date, now);
    return { ...g, _date: data.date, _line: line, _live: line ? line.state === "live" : onNow(g, data.date, now) };
  }), [data, now, feed]);
  const inDiv = (g) => (div === "all" || g.home.div === div || g.away.div === div) &&
    (div === "all" || (!region && !conf) || match(g.home) || match(g.away)) && (minScore === 0 || (g.watch ?? -1) >= minScore);
  // Live Excitement by game. Answers arrive one by one; collecting them for a moment keeps the
  // cards from reshuffling with each.
  const [exc, setExc] = useState({});
  const wait = useRef(null), got = useRef({});
  const onExc = useCallback((id, v) => {
    got.current[id] = v;
    wait.current ??= setTimeout(() => { wait.current = null; setExc({ ...got.current }); }, 1500);
  }, []);
  useEffect(() => () => clearTimeout(wait.current), []);
  // The Watch Score, on the same scale, stands in when a game has no rating: its first five minutes, or gaps in the play-by-play.
  const rank = (g) => (sort === "exc" ? exc[g.id] : null) ?? g.watch ?? -1;
  const games = useMemo(() => {
    const on = all.filter((g) => (!live || g._live) && inDiv(g));
    return live ? on.sort((a, b) => rank(b) - rank(a)) : on;
  }, [all, live, div, minScore, region, conf, exc, sort]);
  const hot = all.filter((g) => g._line?.close && inDiv(g));
  return (
    <>
      <SwitchNow games={hot} rank={rank} />
      {div !== "all" && (confs.length || regions.length) ? (
        <div className="tbl-ctrl" style={{ marginTop: -4 }}>
          {regions.length ? (
            <select className="tsel" value={region} onChange={(e) => { setRegion(e.target.value); setConf(""); }} title="NCAA region">
              <option value="">All regions</option>{regions.map((r) => <option key={r}>{r}</option>)}
            </select>
          ) : null}
          <select className="tsel" value={conf} onChange={(e) => setConf(e.target.value)}>
            <option value="">All conferences</option>{confs.map(([c, l]) => <option key={c} value={c}>{l}</option>)}
          </select>
          <span className="lbl">{games.length} game{games.length === 1 ? "" : "s"}</span>
        </div>
      ) : null}
      {live ? <div className="lbl" style={{ marginBottom: 8, display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}><span>{games.length ? `${games.length} game${games.length === 1 ? "" : "s"} on now` : "Nothing on right now"}{feed ? "" : ", going by tip times (live scores aren't loading)"}</span>
        <span className="fbtns" style={{ marginLeft: "auto" }}>{[["exc", "Live Excitement", "Where each game's Excitement is heading. Games without a live rating go by their Watch Score"], ["watch", "Watch Score", "The pregame ranking"]].map(([k, l, t]) => (
          <button key={k} className={`fb ${sort === k ? "on" : ""}`} title={t} aria-pressed={sort === k} onClick={() => setSort(k)}>{l}</button>))}</span></div> : null}
      {games.length ? <div className="cards">{games.map((g) => <WatchCard key={g.id} g={g} date={g._date} live={g._live} line={g._line} always={live && sort === "exc"} onExc={onExc} />)}</div> : live ? null : <div className="disc">No games match.</div>}
    </>
  );
}
