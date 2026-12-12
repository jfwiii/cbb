"use client";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { addDays, fmtDate, onNow, pct0, tipET, todayET, useData } from "@/lib/data";
import { BetaBadge, ConfName, DivPill, Excite, Loading, Tags, TeamLink } from "@/components/ui";

function Bar({ label, v, title }) {
  return (
    <>
      <span title={title}>{label}</span>
      <span className="bt"><span className="bf" style={{ width: `${Math.round(100 * (v || 0))}%`, display: "block" }} /></span>
    </>
  );
}

function Side({ s, other, final }) {
  const won = final && s.pts != null && other.pts != null && s.pts > other.pts;
  return (
    <div className="row">
      <DivPill div={s.div} />
      <span className={`tm ${won ? "win" : ""}`}><TeamLink slug={s.slug} name={s.name} /></span>
      <span className="meta">{s.rk ? `#${s.rk} · ` : ""}{s.w}-{s.l}{s.conf ? <> · <ConfName short={s.conf_short} name={s.conf_name} mid={s.conf_mid} conf={s.conf} /></> : ""}{s.town ? <span className="town">{s.town}</span> : null}</span>
      <span className={`pts ${won ? "win" : ""}`}>{final ? s.pts : s.pred != null ? <span className="muted">{Math.round(s.pred)}</span> : ""}</span>
    </div>
  );
}

function WatchCard({ g, date, live }) {
  const final = g.status === "final";
  const c = g.components;
  const fav = g.home_win_prob == null ? null : g.home_win_prob >= 0.5 ? ["home", g.home_win_prob] : ["away", 1 - g.home_win_prob];
  return (
    <div className="wcard">
      <div className={`wscore ${g.watch == null ? "na" : ""}`} title="Watch Score">{g.watch == null ? "—" : Math.round(g.watch)}</div>
      <div className="wteams">
        <Side s={g.away} other={g.home} final={final} />
        <Side s={g.home} other={g.away} final={final} />
        <Tags tags={g.tags} max={3} />
      </div>
      <div className="wmeta">
        <span>{live ? <span className="onnow" title="Probably on now, going by the tip time (no live scores)">● ON NOW · </span> : null}{final ? "FINAL" : g.status === "live" ? "LIVE" : tipET(g.tip, date)}{!final && g.status !== "live" && g.tip_src === "school" ? <span title="Time from the home team's schedule page (ncaa.com lists a different time)" style={{ color: "var(--gold)" }}>*</span> : null}{g.tv ? ` · ${g.tv}` : ""}{g.neutral ? " · neutral" : ""}</span>
        {fav ? <span className="muted">{(fav[0] === "home" ? g.home : g.away).name} {pct0(fav[1])}{g.poss ? ` · ${Math.round(g.poss)} poss` : ""}</span> : g.crossover ? <span className="muted">Crossover · records only</span> : null}
        {final && g.excitement ? <span><Excite e={g.excitement} label /> <span className="muted" style={{ whiteSpace: "nowrap" }}>· Drama {g.excitement.drama} · Style {g.excitement.style}</span></span> : null}
        <Link href={`/game/?id=${g.id}`} className="tlink" style={{ color: "var(--gold)" }}>{final ? "Result ›" : "Matchup ›"}</Link>
        {c ? (
          <div className="bars">
            <Bar label="Quality" v={c.close_good} title="Quality: how likely a close game is, weighted toward two good teams" />
            <Bar label="Style" v={c.style} title="Style: how fast and high-scoring the game should be, from both teams' games so far, plus a little for a contrast of styles" />
            <Bar label="Stakes" v={c.stakes} />
          </div>
        ) : null}
      </div>
    </div>
  );
}

export default function Tonight() {
  const params = useSearchParams();
  const router = useRouter();
  const date = params.get("date") || todayET();
  const [div, setDiv] = useState("all");
  const [minScore, setMin] = useState(0);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const i = setInterval(() => setNow(Date.now()), 60000); return () => clearInterval(i); }, []);
  const isToday = date === todayET();
  const [live, setLive] = useState(false);
  const state = useData(`tonight/${date}.json`);
  // After midnight ET, last night's late games can still be on: read yesterday's slate too.
  const etHour = Number(new Date(now).toLocaleString("en-US", { timeZone: "America/New_York", hour: "numeric", hour12: false })) % 24;
  const prev = useData(isToday && live && etHour < 4 ? `tonight/${addDays(date, -1)}.json` : null);
  const go = (d) => router.push(d === todayET() ? "/" : `/?date=${d}`);

  return (
    <>
      <div className="sh">
        <div className="st">{date === todayET() ? "Today's Games" : "Games"}<BetaBadge title="Watch Score and Excitement are new: still being checked against results" /></div>
        <div className="sd">Every D1, D2 and D3 game ranked by Watch Score: quality, a close game between good teams (35%); style, how fast and high-scoring it should be (35%); and stakes (30%). Finals add Excitement, how the game actually played: drama and style, 50/50.</div>
      </div>
      <div className="datenav">
        <button className="fb" onClick={() => go(addDays(date, -1))}>◀ Prev</button>
        <span className="day">{fmtDate(date, { weekday: "long", month: "short", day: "numeric" })}</span>
        <button className="fb" onClick={() => go(addDays(date, 1))}>Next ▶</button>
        {date !== todayET() ? <button className="fb" onClick={() => go(todayET())}>Today</button> : null}
        <span className="spacer" />
        {isToday ? <button className={`fb ${live ? "on" : ""}`} onClick={() => setLive(!live)} title="Games probably being played right now, going by tip times">● On now</button> : null}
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
      <Loading state={state.error ? { ...state, error: { message: "No slate published for this date yet (the slate covers 3 days back to 7 days ahead)" } } : state}>
        {(data) => <Slate data={data} prev={prev.data} div={div} minScore={minScore} live={isToday && live} now={now} />}
      </Loading>
    </>
  );
}

function Slate({ data, prev, div, minScore, live, now }) {
  const [conf, setConf] = useState("");
  const [region, setRegion] = useState("");
  useEffect(() => { setConf(""); setRegion(""); }, [div]);
  // teams in the chosen division on this date: their conferences and (D2) regions
  const sides = useMemo(() => data.games.flatMap((g) => [g.home, g.away]).filter((s) => s.div === div), [data, div]);
  const regions = useMemo(() => [...new Set(sides.map((s) => s.region).filter(Boolean))].sort(), [sides]);
  const confs = useMemo(() => {
    const m = new Map(sides.filter((s) => s.conf && (!region || s.region === region))
      .map((s) => [s.conf, s.conf_short || s.conf.toUpperCase()]));
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [sides, region]);
  const match = (s) => s.div === div && (!region || s.region === region) && (!conf || s.conf === conf);
  const all = useMemo(() => {
    const tag = (d) => d ? d.games.map((g) => ({ ...g, _date: d.date, _live: onNow(g, d.date, now) })) : [];
    return [...tag(prev), ...tag(data)];
  }, [data, prev, now]);
  const games = useMemo(() => all.filter((g) =>
    (!live || g._live) && (live || g._date === data.date) &&
    (div === "all" || g.home.div === div || g.away.div === div) &&
    (div === "all" || (!region && !conf) || match(g.home) || match(g.away)) &&
    (minScore === 0 || (g.watch ?? -1) >= minScore)), [all, data, live, div, minScore, region, conf]);
  return (
    <>
      {div !== "all" && (confs.length || regions.length) ? (
        <div className="tbl-ctrl" style={{ marginTop: -4 }}>
          {regions.length ? (
            <select className="tsel" value={region} onChange={(e) => { setRegion(e.target.value); setConf(""); }} title="NCAA tournament region">
              <option value="">All regions</option>{regions.map((r) => <option key={r}>{r}</option>)}
            </select>
          ) : null}
          <select className="tsel" value={conf} onChange={(e) => setConf(e.target.value)}>
            <option value="">All conferences</option>{confs.map(([c, l]) => <option key={c} value={c}>{l}</option>)}
          </select>
          <span className="lbl">{games.length} game{games.length === 1 ? "" : "s"}</span>
        </div>
      ) : null}
      {live ? <div className="lbl" style={{ marginBottom: 8 }}>{games.length ? `${games.length} game${games.length === 1 ? "" : "s"} probably on now` : "Nothing on right now"}, going by tip times; no live scores.</div> : null}
      {games.length ? <div className="cards">{games.map((g) => <WatchCard key={g.id} g={g} date={g._date} live={g._live} />)}</div> : live ? null : <div className="disc">No games match.</div>}
    </>
  );
}
