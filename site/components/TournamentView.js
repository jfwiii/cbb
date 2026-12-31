"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { f1, fmtDate, odds, pct0, signed, useData } from "@/lib/data";
import { Loading, TeamLink } from "@/components/ui";
import OptimizerView from "@/components/OptimizerView";
import { optimizerOpen } from "@/lib/calendar.mjs";
import { blurb, facts } from "@/lib/matchup.mjs";

const COLORS = ["#60a5fa", "#34d399", "#f87171", "#c084fc", "#f59e0b", "#22d3ee", "#f472b6", "#a3e635"];
const TABS = [["odds", "Team Probabilities"], ["bracket", "Full Bracket"], ["paths", "Path Analysis"], ["tv", "TV Guide"], ["pool", "Bracket Optimizer"]];
const FACTORS = [["efg", "eFG%", 1], ["tov", "TOV%", -1], ["orb", "ORB%", 1], ["ftr", "FTr", 1]];
export const seasonName = (y) => `${y - 1}–${String(y).slice(2)}`;
export const clock = (t) => {
  if (!t) return null;
  const [h, m] = t.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"} ET`;
};

/** The chosen stage as one object: who has played what, everyone's odds, and who is where. */
export function useStage(d, stage, news) {
  return useMemo(() => {
    if (!d) return null;
    const over = stage >= d.stages.length;                 // every result in
    const s = d.stages[Math.min(stage, d.stages.length - 1)];
    const v = news && s.news ? s.news : s;
    const byPos = Object.fromEntries(d.games.map((g) => [g.pos, g]));
    const last = d.games.reduce((a, g) => (g.pos > a.pos ? g : a));
    const n = d.rounds.length;
    const shown = (g) => g.won != null && (over || s.short === "Now" || g.round < s.round);
    let odds_ = v.odds, out = new Set(s.out);
    if (over) {
      odds_ = d.teams.map(() => Array(n).fill(0));
      for (const g of d.games) for (const t of g.teams || []) for (let r = 0; r < g.round; r++) odds_[t][r] = 1;
      odds_[last.won] = Array(n).fill(1);
      out = new Set(d.teams.map((_, i) => i).filter((i) => i !== last.won));
    }
    const known = (g) => g.teams && (g.round <= s.round || over || g.slots.every(([k]) => k === "t"));
    const reach = (t, r) => (r <= d.first_round ? 1 : odds_[t][r - 1]);
    // every team that could fill a slot, then the likeliest of them
    const pool = (g, i) => {
      if (known(g)) return [g.teams[i]];
      const [k, x] = g.slots[i];
      if (k === "t") return [x];
      if (k === "w") return shown(byPos[x]) ? [byPos[x].won] : [...pool(byPos[x], 0), ...pool(byPos[x], 1)];
      const eight = d.games.filter((q) => q.round === g.round - 1).map((q) => best([...pool(q, 0), ...pool(q, 1)], g.round));
      return [eight.sort((a, b) => s.em[b] - s.em[a])[x]];
    };
    const best = (ts, r) => ts.reduce((a, b) => (reach(b, r) > reach(a, r) ? b : a));
    const slot = (g, i) => {
      if (known(g)) return { t: g.teams[i], sure: true };
      const t = best(pool(g, i), g.round);
      return { t, sure: reach(t, g.round) >= 1, p: reach(t, g.round) };
    };
    return { s, over, em: v.em, odds: odds_, paths: v.paths, pathEm: v.path_em, out, shown, known, slot, last, news: news && !!s.news,
             win: (g) => (news && s.news && g.p_news != null ? { p: g.p_news, pred: g.pred_news } : { p: g.p, pred: g.pred }) };
  }, [d, stage, news]);
}

export default function TournamentView({ div }) {
  const idx = useData("tournament/index.json");
  const seasons = idx.data?.[div] || [];
  const [season, setSeason] = useState(null);
  const yr = season ?? seasons[0];
  const state = useData(yr ? `tournament/${div}-${yr}.json` : null);
  const d = state.data?.season === yr ? state.data : null;
  const [stage, setStage] = useState(0);
  const [picked, setTab] = useState("odds");
  const canPool = div === "d1" && optimizerOpen();
  const tab = picked === "pool" && !canPool ? "odds" : picked;
  const [region, setRegion] = useState("");
  const [news, setNews] = useState(true);
  // the season, tab and stage live in the address, so Back from a matchup returns to the same place
  const [start, setStart] = useState(null);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    if (Number(q.get("season"))) setSeason(Number(q.get("season")));
    if (TABS.some(([k]) => k === q.get("tab")) && (q.get("tab") !== "pool" || canPool)) setTab(q.get("tab"));
    setStart({ stage: q.get("stage") });
  }, [div]);
  useEffect(() => {
    if (!d || !start) return;
    setRegion("");
    const want = start.stage == null ? NaN : Number(start.stage);
    setStage(want >= 0 && want < d.stages.length + (d.finished ? 1 : 0) ? want : d.finished ? 0 : d.stages.length - 1);
    if (start.stage != null) setStart({ stage: null });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [d, !start]);
  useEffect(() => {
    if (!d || !start || start.stage != null) return;
    const q = new URLSearchParams();
    if (yr !== seasons[0]) q.set("season", yr);
    if (tab !== "odds") q.set("tab", tab);
    if (stage !== (d.finished ? 0 : d.stages.length - 1)) q.set("stage", stage);
    window.history.replaceState(window.history.state, "", `${window.location.pathname}${q.size ? `?${q}` : ""}`);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [d, start, tab, stage, yr]);
  const v = useStage(d, stage, news);
  const color = (r) => COLORS[Math.max(0, d.regions.indexOf(r)) % COLORS.length];
  const regionName = (r) => (d.tops?.[r] ? `${d.tops[r]}'s region` : r);
  const link = (a, b) => `/tournament/matchup/?div=${div}&season=${yr}&a=${d.teams[a].slug}&b=${d.teams[b].slug}${v.news || !v.s.news ? "" : "&news=0"}&stage=${stage}`;
  const ctx = { d, v, div, color, regionName, region, link, current: yr === seasons[0] };
  const pool = tab === "pool";
  const stages = d ? [...d.stages.map((s) => s.short), ...(d.finished ? ["Final results"] : [])] : [];
  return (
    <>
      <div className="sh">
        <div className="st">NCAA Tournament{d ? ` · ${div.toUpperCase()} ${d.season}` : ""}</div>
        {d ? <div className="sd">{d.projected
          ? `Projected field of ${d.teams.length}: the bracket if the season went as our simulations expect, from games through ${fmtDate(d.stages[0].ratings_through)}. The real bracket replaces it on Selection Sunday.`
          : d.finished ? `Replay of the ${d.season} tournament. Pick a stage to see the odds as they stood then, using only results up to that point.`
          : "Odds update every night. Each finished round keeps its own page of odds."}</div> : null}
      </div>
      <div className="tbl-ctrl">
        <span className="vtog"><Link href="/tournament/" className={div === "d1" ? "on" : ""}>D1</Link><Link href="/tournament/d2/" className={div === "d2" ? "on" : ""}>D2</Link></span>
        {seasons.length > 1 ? (
          <select className="tsel" value={yr} aria-label="Season" onChange={(e) => setSeason(Number(e.target.value))}>
            {seasons.map((y) => <option key={y} value={y}>{seasonName(y)}</option>)}
          </select>) : null}
        {v?.s.news && !v.over ? (
          <span className="fbtns" role="group" aria-label="Lineup news">
            <button className={`fb ${news ? "on" : ""}`} aria-pressed={news} onClick={() => setNews(true)}>With lineup news</button>
            <button className={`fb ${news ? "" : "on"}`} aria-pressed={!news} onClick={() => setNews(false)}>Without</button>
          </span>) : null}
      </div>
      <Loading state={idx.data && !seasons.length ? { error: { message: "No bracket yet" } } : d ? { data: d } : { loading: !state.error && !idx.error, error: state.error || idx.error }}>
        {() => (d && v ? (
          <>
            {stages.length > 1 && !pool ? (
              <div className="tbl-ctrl"><span className="lbl">Stage</span><span className="fbtns">
                {stages.map((s, i) => <button key={s} className={`fb ${i === stage ? "on" : ""}`} aria-pressed={i === stage} onClick={() => setStage(i)}>{s}</button>)}
              </span></div>) : null}
            {v.news && !v.over ? <News {...ctx} /> : null}
            <div className="ttabs" role="tablist">
              {TABS.filter(([k]) => k !== "pool" || canPool).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={`tab ${tab === k ? "active" : ""}`} onClick={() => setTab(k)}>{l}</button>)}
            </div>
            {pool ? null : <div className="tbl-ctrl"><span className="fbtns">
              {["", ...d.regions].map((r) => (
                <button key={r} className={`fb ${region === r ? "on" : ""}`} aria-pressed={region === r} onClick={() => setRegion(r)}>
                  {r ? <><i className="rdot" style={{ background: color(r) }} />{regionName(r)}</> : "All regions"}
                </button>))}
            </span></div>}
            {pool ? <OptimizerView {...ctx} /> : tab === "odds" ? <Odds {...ctx} /> : tab === "bracket" ? <Bracket {...ctx} /> : tab === "paths" ? <Paths {...ctx} /> : <Guide {...ctx} />}
            <Method d={d} div={div} />
          </>) : null)}
      </Loading>
    </>
  );
}

function News({ d, v }) {
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Lineup news in these odds</h3>
      <ul className="gone">
        {Object.entries(v.s.adjust).flatMap(([t, a]) => a.players.map((p) => (
          <li key={t + p.name}><b>{p.name}</b>, {d.teams[t].name}: {p.status} <span className="muted">· {signed(p.pts)} points a game · {p.source === "official" ? "official report" : `reported by ${p.source}`}</span></li>)))}
      </ul>
    </div>
  );
}

export const Team = ({ d, t, color }) => {
  const x = d.teams[t];
  return <span className="tteam"><span className="tseed" style={{ borderColor: color(x.region) }}>{x.seed}</span><TeamLink slug={x.slug} name={x.name} /></span>;
};

function Odds({ d, v, color, regionName, region }) {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState(["title", -1]);
  const cols = d.rounds.map((r, i) => [i, r]).filter(([i]) => i > d.first_round);
  const n = d.rounds.length;
  const val = (i, k) => (k === "title" ? v.odds[i][n - 1] : k === "name" ? d.teams[i].name : k === "seed" ? -d.teams[i].seed : k === "em" ? v.em[i]
    : k === "site" ? d.teams[i].site : v.odds[i][k - 1]);
  const rank = useMemo(() => {
    const o = d.teams.map((_, i) => i).sort((a, b) => v.odds[b][n - 1] - v.odds[a][n - 1] || v.odds[b].reduce((x, y) => x + y) - v.odds[a].reduce((x, y) => x + y));
    return Object.fromEntries(o.map((t, i) => [t, i + 1]));
  }, [d, v, n]);
  const rows = d.teams.map((_, i) => i)
    .filter((i) => (!region || d.teams[i].region === region) && d.teams[i].name.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => { const x = val(a, sort[0]), y = val(b, sort[0]); return (x < y ? -1 : x > y ? 1 : 0) * sort[1] || rank[a] - rank[b]; });
  const blended = !!d.weights;
  const H = ({ k, children, cls = "", title }) => (
    <th className={`${cls} ${sort[0] === k ? "sorted" : ""}`} title={title} onClick={() => setSort([k, sort[0] === k ? -sort[1] : k === "name" ? 1 : -1])}>{children}</th>);
  const top = Math.max(...v.odds.map((o) => o[n - 1]), 0.01);
  return (
    <>
      <div className="tbl-ctrl"><input className="tsearch" placeholder="Search team…" aria-label="Search team" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      <div className="tw"><table>
        <thead><tr>
          <th title="Rank by title chance">#</th><H k="name" cls="tl">Team</H><H k="seed" cls="tl">Region</H><th>Record</th>
          <H k="em" title={blended ? "Blend of KenPom, Torvik, Massey and our rating: points per 100 possessions against an average team" : "Our rating: points per 100 possessions against an average team"}>{blended ? "Composite" : "AdjEM"}</H>
          {blended ? <H k="site" title="This site's own rating, for comparison">Our AdjEM</H> : null}
          {cols.map(([i, r]) => <H key={r.key} k={i} title={`Chance of reaching the ${r.name}`}>{r.short}</H>)}
          <H k="title" cls="tl" title="Chance of winning the tournament">Title</H>
        </tr></thead>
        <tbody>{rows.map((i) => {
          const t = d.teams[i], out = v.out.has(i);
          return (
            <tr key={t.slug} className={out ? "tout" : ""}>
              <td className="rkcell">{rank[i]}</td>
              <td className="name sticky"><Team d={d} t={i} color={color} /></td>
              <td className="tl"><i className="rdot" style={{ background: color(t.region) }} />{regionName(t.region)}</td>
              <td>{t.rec}</td><td className="eff">{f1(v.em[i])}</td>{blended ? <td>{f1(t.site)}</td> : null}
              {cols.map(([k, r]) => { const p = v.odds[i][k - 1]; return <td key={r.key} style={{ backgroundColor: p > 0 ? `rgba(96,165,250,${(0.04 + 0.42 * p).toFixed(2)})` : undefined }}>{odds(p)}</td>; })}
              <td className="tl"><span className="tbar"><i style={{ width: `${(100 * v.odds[i][n - 1]) / top}%` }} /></span>{p1(v.odds[i][n - 1])}</td>
            </tr>);
        })}</tbody>
      </table></div>
      {d.projected && d.first_out.length ? <div className="legend">
        {d.last_in.length ? <>Last at-large teams in: {d.last_in.map((t) => t.name).join(", ")}. </> : null}
        {d.last_in.length ? "First" : "Next"} teams out: {d.first_out.map((t) => t.name).join(", ")}.</div> : null}
    </>
  );
}
const p1 = (x) => (x <= 0 ? "0%" : x < 0.001 ? "<0.1%" : x >= 1 ? "100%" : `${(100 * x).toFixed(1)}%`);

function Game({ g, d, v, color, link }) {
  const done = v.shown(g), w = v.win(g), sure = v.known(g);
  return (
    <div className="bg">
      {[0, 1].map((i) => {
        const s = v.slot(g, i), won = done && g.won === g.teams[i];
        const right = done ? g.score?.[i] : sure ? pct0(i ? 1 - w.p : w.p) : s.sure ? "" : odds(s.p);
        return (
          <div key={i} className={`bt2 ${won ? "won" : done ? "lost" : ""} ${s.sure ? "" : "maybe"}`} title={s.sure ? undefined : `Likeliest team here: ${odds(s.p)}`}>
            <Team d={d} t={s.t} color={color} /><b>{right}</b>
          </div>);
      })}
      {sure ? <Link className="bmore" href={link(g.teams[0], g.teams[1])}>Matchup →</Link> : null}
    </div>
  );
}

function Bracket({ d, v, color, regionName, region, link }) {
  const national = d.games.filter((g) => !g.region && g.round > d.first_round + 1);
  const opening = d.rounds[0].key === "open" ? d.games.filter((g) => g.round === 0) : [];
  const start = opening.length ? 1 : 0;
  const by = (gs) => [...new Set(gs.map((g) => g.round))].sort((a, b) => a - b);
  const Cols = ({ gs }) => (
    <div className="bwrap"><div className="bcols">{by(gs).map((r) => (
      <div key={r} className="bcol"><div className="lbl">{d.rounds[r].name}{d.rounds[r].when ? <span className="muted"> {d.rounds[r].when}</span> : null}</div>
        <div className="bstack">{gs.filter((g) => g.round === r).map((g) => <Game key={g.pos} {...{ g, d, v, color, link }} />)}</div></div>))}</div></div>);
  const inRegion = (g) => !region || g.teams?.some((t) => d.teams[t].region === region) || g.slots.some(([k, x]) => k === "t" && d.teams[x].region === region);
  return (
    <>
      <div className="legend" style={{ marginBottom: 10 }}>A set matchup shows each team's chance to win it. Teams in italics are the likeliest to get that far, with the chance they do.</div>
      {opening.filter(inRegion).length ? <><div className="h2">{d.rounds[0].name}</div><div className="bgrid">{opening.filter(inRegion).map((g) => <Game key={g.pos} {...{ g, d, v, color, link }} />)}</div></> : null}
      {d.regions.filter((r) => !region || r === region).map((r) => (
        <section key={r}><div className="h2"><i className="rdot" style={{ background: color(r) }} />{regionName(r)}</div>
          <Cols gs={d.games.filter((g) => g.region === r && g.round >= start)} /></section>))}
      {!region ? <section><div className="h2">{d.div === "d1" ? "Final Four" : "Elite Eight"}</div><Cols gs={national} /></section> : null}
    </>
  );
}

function Paths({ d, v, color, regionName, region }) {
  const [sort, setSort] = useState("seed");
  const [seed, setSeed] = useState("");
  const alive = d.teams.map((_, i) => i).filter((i) => !v.out.has(i));
  const bySeed = {};
  d.teams.forEach((t, i) => { if (v.pathEm[i] != null) (bySeed[t.seed] ||= []).push(v.pathEm[i]); });
  const avg = (s) => (bySeed[s] ? bySeed[s].reduce((a, b) => a + b) / bySeed[s].length : null);
  const n = d.rounds.length;
  const key = { seed: (i) => d.teams[i].seed - v.odds[i][n - 1], hard: (i) => -(v.pathEm[i] ?? -99), easy: (i) => v.pathEm[i] ?? 99, em: (i) => -v.em[i] }[sort];
  const rows = alive.filter((i) => (!region || d.teams[i].region === region) && (!seed || d.teams[i].seed === Number(seed))).sort((a, b) => key(a) - key(b));
  if (v.over) return <div className="disc">The tournament is over. Pick an earlier stage to see the paths ahead.</div>;
  return (
    <>
      <div className="tbl-ctrl">
        <select className="tsel" value={seed} aria-label="Seed" onChange={(e) => setSeed(e.target.value)}>
          <option value="">All seeds</option>{[...new Set(d.teams.map((t) => t.seed))].sort((a, b) => a - b).map((s) => <option key={s} value={s}>No. {s} seeds</option>)}
        </select>
        <select className="tsel" value={sort} aria-label="Sort" onChange={(e) => setSort(e.target.value)}>
          <option value="seed">Sort: seed</option><option value="hard">Sort: hardest path</option><option value="easy">Sort: easiest path</option><option value="em">Sort: best team</option>
        </select>
      </div>
      <div className="legend" style={{ marginBottom: 10 }}>Path strength is the average rating of the opponents a team is likely to face through {d.div === "d1" ? "the national semifinal" : "its regional final"}, weighted by how likely each one is. Higher is harder.</div>
      <div className="pgrid">{rows.map((i) => {
        const t = d.teams[i], ahead = v.paths[i].filter((x) => x[0] >= v.s.round);
        const diff = v.pathEm[i] == null ? null : v.pathEm[i] - avg(t.seed);
        const worst = ahead.length ? ahead.reduce((a, b) => (b[3] < a[3] ? b : a)) : null;
        return (
          <div key={t.slug} className="panel">
            <h3><Team d={d} t={i} color={color} /> <span className="muted">{regionName(t.region)} · {t.rec}</span></h3>
            <div className="pline">
              <span><span className="lbl">Title</span> <b>{p1(v.odds[i][n - 1])}</b></span>
              {v.pathEm[i] != null ? <span><span className="lbl">Path strength</span> <b>{f1(v.pathEm[i])}</b></span> : null}
              {diff != null && bySeed[t.seed].length > 1 ? <span className="muted">{Math.abs(diff) < 0.3 ? `typical for a No. ${t.seed} seed` : `${f1(Math.abs(diff))} ${diff > 0 ? "harder" : "easier"} than the average No. ${t.seed} seed`}</span> : null}
            </div>
            {worst ? <div className="psum">Toughest likely game: {d.teams[worst[1]].name} in the {d.rounds[worst[0]].name}, {odds(Math.min(worst[3], 0.999))} to win.</div> : null}
            <div className="pboxes">{ahead.map(([r, o, share, win, o2, share2]) => (
              <div key={r} className="pbox"><div className="lbl">{d.rounds[r].name}</div>
                <div><b>{d.teams[o].seed} {d.teams[o].name}</b></div>
                <div className="muted">{share >= 1 ? "set" : `${odds(share)} likely`} · {odds(Math.min(win, 0.999))} to win</div>
                {o2 != null && share < 1 ? <div className="muted">or {d.teams[o2].seed} {d.teams[o2].name} ({odds(share2)})</div> : null}
              </div>))}</div>
          </div>);
      })}</div>
    </>
  );
}

function Guide({ d, v, div, color, region, current, link }) {
  const [day, setDay] = useState("");
  const [hide, setHide] = useState(true);
  const list = d.games.filter((g) => v.known(g) && (!region || g.teams.some((t) => d.teams[t].region === region)))
    .sort((a, b) => (a.date || "").localeCompare(b.date || "") || (a.time || "99").localeCompare(b.time || "99") || a.pos - b.pos);
  const prof = useData(`tournament/teams/${div}-${d.season}.json`).data;
  // written for the whole list in order, so cards don't repeat each other's phrases
  const notes = useMemo(() => {
    if (!prof) return {};
    const used = {}, out = {};
    for (const g of d.games.filter((x) => x.teams)) {
      const t = g.teams.map((i) => d.teams[i]), P = t.map((x) => prof.teams[x.slug]);
      if (P.every(Boolean)) out[g.pos] = blurb(facts(prof, t, P, { ...v.win(g), poss: g.poss }, div.toUpperCase(), v.news ? g.teams.map((i) => v.s.adjust[i]) : []), used, t[0].slug + t[1].slug);
    }
    return out;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [d, prof, div, v.news, v.s]);
  const undone = list.filter((g) => !v.shown(g));
  const use = hide && undone.length ? undone : list;
  const groups = [...new Set(use.map((g) => g.date || `r${g.round}`))];
  const name = (k) => (k[0] === "r" ? d.rounds[Number(k.slice(1))].name : fmtDate(k));
  const pick = groups.includes(day) ? day : "";
  return (
    <>
      <div className="tbl-ctrl">
        {groups.length > 1 ? <span className="fbtns">{["", ...groups].map((k) => <button key={k} className={`fb ${pick === k ? "on" : ""}`} aria-pressed={pick === k} onClick={() => setDay(k)}>{k ? name(k) : "All"}</button>)}</span> : null}
        {undone.length && undone.length < list.length ? <button className={`fb ${hide ? "on" : ""}`} aria-pressed={hide} onClick={() => setHide(!hide)}>Hide completed</button> : null}
      </div>
      {d.projected ? <div className="disc">Projected matchups. Tip times, TV and sites appear here once the real bracket is out.</div> : null}
      <div className="pgrid">{use.filter((g) => !pick || (g.date || `r${g.round}`) === pick).map((g) => {
        const done = v.shown(g), [a, b] = g.teams, w = v.win(g), avg = d.avg;
        const A = d.teams[a], B = d.teams[b];
        return (
          <div key={g.pos} className="panel">
            <div className="lbl">{[g.region && !d.projected ? g.region : null, d.rounds[g.round].name, g.date ? fmtDate(g.date) : null, clock(g.time), g.tv].filter(Boolean).join(" · ")}</div>
            {g.venue ? <div className="muted tvsite">{g.venue}</div> : null}
            {[[a, w.p, 0], [b, 1 - w.p, 1]].map(([t, p, i]) => (
              <div key={t} className={`tvrow ${done ? (g.won === t ? "won" : "lost") : ""}`}>
                <Team d={d} t={t} color={color} /><span className="muted">{d.teams[t].rec} · {f1(v.em[t])}</span>
                <b>{done ? g.score?.[i] : pct0(p)}</b></div>))}
            <div className="muted tvsite">{done ? `Our pick was ${w.p >= 0.5 ? A.name : B.name}, ${pct0(Math.max(w.p, 1 - w.p))}` : `Projected ${A.name} ${Math.round(w.pred[0])}, ${B.name} ${Math.round(w.pred[1])} · ${Math.round(g.poss)} possessions`}</div>
            {A.f && B.f ? <>
              {notes[g.pos] ? <div className="psum">{notes[g.pos]}</div> : null}
              <div className="tw"><table className="ff"><thead><tr><th className="tl">Offense vs. defense</th>{FACTORS.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
                <tbody>{[[A, B], [B, A]].map(([x, y]) => (
                  <tr key={x.slug}><td className="tl tvo">{x.name}</td>{FACTORS.map(([k, , s]) => {
                    const e = x.f.off[k] + y.f.def[k] - avg[k], good = (e - avg[k]) * Math.sign(s);
                    return <td key={k} title={`${x.name} offense ${f1(x.f.off[k])}, ${y.name} defense ${f1(y.f.def[k])}, average ${f1(avg[k])}`}>{f1(e)}<span className={good > 0 ? "tup" : "tdn"}>{signed(e - avg[k])}</span></td>;
                  })}</tr>))}</tbody></table></div></> : null}
            <div className="tvlinks"><Link className="tlink" href={link(a, b)}>Full matchup →</Link>{g.id && current ? <Link className="tlink" href={`/game/?id=${g.id}`}>Game page →</Link> : null}</div>
          </div>);
      })}</div>
      <div className="legend">Factor numbers are what to expect in this matchup, next to the difference from the division average. Orange helps that offense and blue helps the defense.</div>
    </>
  );
}

function Method({ d, div }) {
  const w = d.weights;
  return (
    <details className="tmeth"><summary>How this works</summary>
      <div className="sd">
        <p>We play the bracket out {d.sims.toLocaleString()} times. Win chances come from the gap in ratings, the expected pace and how far real results stray from predictions.{div === "d2" ? " No. 1 seeds get a home edge in their regional, and the last eight are reseeded by rating." : ""}</p>
        <p>{w ? `Ratings blend KenPom (${pct0(w.kenpom || 0)}), Torvik (${pct0(w.torvik || 0)}), our own (${pct0(w.site || 0)}) and Massey (${pct0(w.massey || 0)}), set on Selection Sunday and moved by our rating's changes after each round.` : `These odds use only our own ratings. ${d.projected ? "A blend with other systems is planned for the real bracket." : ""}`}</p>
        {d.projected ? <p>The projected field takes each conference's likeliest champion and the best at-large candidates. Seeds follow projected wins above what a bubble team would have{div === "d1" ? ", with a small nudge for rating" : ""}. Ratings will move before Selection Sunday, so the simulation widens the range of outcomes to match past seasons.</p> : null}
        <p>Lineup news, when there is any, counts at half of a player's estimated value: in three seasons of games, teammates made up the rest.</p>
      </div>
    </details>
  );
}
