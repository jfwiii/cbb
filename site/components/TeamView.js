"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import { f1, fmtDate, odds, pct0, signed, tipET, todayET, useData } from "@/lib/data";
import { Absences, CsvButton, DivPill, Excite, Loading, PercentileChip, Seed, Stat, TeamLink, Th, ValRank, excTitle } from "@/components/ui";
import { useLiveLines } from "@/lib/live";
import { FACTORS } from "@/components/FactorsView";
import PlayerTable from "@/components/PlayerTable";
import { ScatterChart, TrendChart, WinsChart } from "@/components/charts";

const TABS = ["Overview", "Four Factors", "Players", "Schedule"];

export default function TeamView({ slug }) {
  const state = useData(`teams/${slug}.json`);
  const [tab, setTab] = useState("Overview");
  const live = useLiveSchedule(state.data);
  return (
    <Loading state={live ? { ...state, data: live } : state}>
      {(d) => (
        <>
          <Header d={d} />
          <LiveGame d={d} />
          <div className="fbtns" style={{ margin: "6px 0 16px" }}>
            {TABS.map((t) => <button key={t} className={`fb ${tab === t ? "on" : ""}`} onClick={() => setTab(t)}>{t}</button>)}
          </div>
          {tab === "Overview" && <Overview d={d} />}
          {tab === "Four Factors" && <FactorsTab d={d} />}
          {tab === "Players" && <PlayerTable players={d.players} team={d.team} usageRef={d.usage_ref} />}
          {tab === "Schedule" && <Schedule d={d} />}
        </>
      )}
    </Loading>
  );
}

/** The team's data with today's live game attached to its schedule row as `live`, from the
 *  team's side: {state, label, us, them, wp, close}. */
function useLiveSchedule(d) {
  const name = d?.team.name;
  const games = useMemo(() => (d?.schedule || []).filter((g) => g.nid && g.home != null).map((g) => {
    const m = g.pred_margin, us = { name, pred: m == null ? null : m }, opp = { name: g.opp.name, pred: m == null ? null : 0 };
    return { id: g.id, nid: g.nid, date: g.date, tip: g.tip, status: g.status, home: g.home ? us : opp, away: g.home ? opp : us };
  }), [d, name]);
  const lines = useLiveLines(games);
  return useMemo(() => {
    if (!d || !Object.keys(lines).length) return d;
    return { ...d, schedule: d.schedule.map((g) => {
      const L = lines[g.id];
      return L ? { ...g, live: { ...L, us: g.home ? L.home : L.away, them: g.home ? L.away : L.home, wp: L.wp == null ? null : g.home ? L.wp : 1 - L.wp } } : g;
    }) };
  }, [d, lines]);
}

const over = (g) => g.status === "final" || g.live?.state === "final";
const winPct = (p) => (p > 0.99 && p < 1 ? ">99%" : p < 0.01 && p > 0 ? "<1%" : pct0(p));

/** Today's game while it's on (or just over), above the tabs. */
function LiveGame({ d }) {
  const g = d.schedule.find((x) => x.live);
  if (!g) return null;
  const L = g.live, on = L.state === "live";
  return (
    <Link href={`/game/?id=${g.id}`} className={`livegame ${L.close ? "close" : ""}`}>
      <span className={on ? "onnow" : ""}>{on ? "● " : ""}{L.label}</span>
      <span>{d.team.name} <b>{L.us}</b> {g.site === "A" ? "@" : g.site === "N" ? "vs" : "·"} {g.opp.name} <b>{L.them}</b></span>
      <span className="muted">{[on ? g.tv : "", on && L.wp != null ? `${d.team.name} ${winPct(L.wp)} to win` : "", L.close ? "close and late" : ""].filter(Boolean).join(" · ")}</span>
    </Link>
  );
}

function Header({ d }) {
  const r = d.ratings, t = d.team;
  const S = ({ k, v, rk, title }) => (
    <div className="stat" title={title}><div className="k">{k}</div><div className="v"><ValRank v={v} rk={rk} /></div></div>
  );
  return (
    <>
      <div className="thead">
        <span className="tname">{t.full_name || t.name}{t.nickname ? <span className="nick"> {t.nickname}</span> : null}</span>
        <DivPill div={t.div} />
        {t.conf ? <a className="conf tlink" href={`/${t.div}/conf/${t.conf}/`} title={t.conf_short}>{t.conf_name || t.conf.toUpperCase()}</a> : null}
        {t.town ? <span className="conf muted">{t.town}</span> : null}
      </div>
      <div className="strip">
        <div className="stat"><div className="k">Record</div><div className="v">{d.record.w}-{d.record.l}<span className="rk">{d.record.cw}-{d.record.cl} conf</span></div></div>
        {d.projection?.left ? <div className="stat" title={`Projected final regular-season record. 80% range: ${d.projection.lo}-${d.projection.games - d.projection.lo} to ${d.projection.hi}-${d.projection.games - d.projection.hi}`}><div className="k">Projected</div><div className="v">{Math.round(d.projection.proj_w)}-{d.projection.games - Math.round(d.projection.proj_w)}<span className="rk">{Math.round(d.projection.cproj_w)}-{Math.round(d.projection.cproj_w + d.projection.cproj_l) - Math.round(d.projection.cproj_w)} conf</span></div></div> : null}
        <div className="stat" title={`80% rank range ${r.rk_lo}–${r.rk_hi} of ${r.n_teams}`}><div className="k">Rank</div><div className="v">{r.rk}<span className="rk">of {r.n_teams}</span></div></div>
        <div className="stat" title="Adjusted efficiency margin (AdjEM): points per 100 possessions better than an average team, neutral court"><div className="k">Margin</div><div className="v">{signed(r.em)}<span className="rk">±{f1(r.se)}</span></div></div>
        <S k="Off" v={r.o} rk={r.o_rk} title="Adjusted offensive efficiency (AdjO): points scored per 100 possessions vs. an average defense" />
        <S k="Def" v={r.d} rk={r.d_rk} title="Adjusted defensive efficiency (AdjD): points allowed per 100 possessions vs. an average offense" />
        <S k="Tempo" v={r.t} rk={r.t_rk} title="Adjusted tempo (AdjT): possessions per 40 minutes vs. an average opponent" />
        <div className="stat"><div className="k">SOS</div><div className="v">{signed(r.sos)}</div></div>
        <div className="stat"><div className="k">Luck</div><div className="v">{signed(r.luck, 2)}</div></div>
      </div>
      {r.g < 5 ? <div className="disc">Small sample: {r.g} in-division games so far.</div> : null}
    </>
  );
}

function Overview({ d }) {
  const finals = d.schedule.filter(over);
  const next = d.schedule.filter((g) => g.status === "scheduled" && !over(g)).slice(0, 3);
  return (
    <div className="panels">
      <div className="panel">
        <h3>Rating trend</h3>
        <TrendChart trend={d.trend} />
      </div>
      <div className="panel">
        <h3>Last 5</h3>
        <GameList games={finals.slice(-5).reverse()} />
        <h3 style={{ marginTop: 14 }}>Next 3</h3>
        {next.length ? <GameList games={next} /> : <div className="muted">No scheduled games in the data yet.</div>}
        {d.absences?.length ? <>
          <h3 style={{ marginTop: 14 }}>Missing or just back</h3>
          <Absences list={d.absences} />
          <div className="legend">From box scores, for players averaging 20+ minutes; not an injury report.</div>
        </> : null}
      </div>
      <Projection p={d.projection} team={d.team} />
    </div>
  );
}

const BID = {
  lock: ["Lock", "99% or better to get in even without winning the conference tournament"],
  near: ["Near-Lock", "90-99% to get in even without winning the conference tournament"],
  solid: ["Solidly In", "70-90% to get in without winning the conference tournament"],
  bubble: ["On the Bubble", "30-70% to get in without winning the conference tournament"],
  outside: ["Outside Looking In", "10-30% to get in without winning the conference tournament"],
  mustwin: ["Must Win Conference Tournament", "Less than 10% to get in without winning the conference tournament"],
  longshot: ["Long Shot", "Less than 10% to get in, and no automatic bid for this conference"],
};

/** NCAA tournament odds: the label goes by the at-large chance, the big number is overall. */
function Bid({ b }) {
  if (!b) return null;
  if (b.label === "ineligible") return <div className="bid"><span className="bidtag">Not Eligible</span><span className="muted">for this season&apos;s NCAA tournament (changing divisions)</span></div>;
  const [name, why] = BID[b.label] || [];
  if (!name) return null;
  return (
    <div className="bid">
      <span className={`bidtag ${b.label}`} title={why}>{name}</span>
      <span><b>{odds(b.in)}</b> to make the NCAA tournament</span>
      <span className="muted">{b.auto == null ? "No automatic bid expected for this conference: too few full members" : <>{odds(b.auto)} to win the automatic bid · {odds(b.al)} if they don&apos;t win it</>}</span>
    </div>
  );
}

/** Where the full-season simulation has this team finishing. */
function Projection({ p, team }) {
  if (!p || (!p.left && !p.bid)) return null;
  const ct = p.bid?.ct;
  if (!p.left) return (
    <div className="panel" style={{ gridColumn: "1 / -1" }}>
      <h3>Postseason odds <span className="lbl">10,000 simulations of the conference tournaments</span></h3>
      <Bid b={p.bid} />
      {ct ? <div className="strip" style={{ margin: "4px 0 0" }}><div className="stat"><div className="k">{team.conf_short || "Conference"} tournament title</div><div className="v">{odds(ct.win)}</div></div></div> : null}
    </div>
  );
  const rec = (w) => `${w}-${p.games - w}`;
  const S = ({ k, v }) => <div className="stat"><div className="k">{k}</div><div className="v">{v}</div></div>;
  return (
    <div className="panel" style={{ gridColumn: "1 / -1" }}>
      <h3>Season projection <span className="lbl">10,000 simulations of the {p.left} regular-season games left</span></h3>
      <Bid b={p.bid} />
      <div className="strip" style={{ margin: "4px 0 12px" }}>
        <S k="Average record" v={`${f1(p.proj_w)}-${f1(p.proj_l)}`} />
        <S k="80% range" v={p.lo === p.hi ? rec(p.lo) : `${rec(p.lo)} to ${rec(p.hi)}`} />
        {p.title != null ? <>
          <S k="Conference record" v={`${f1(p.cproj_w)}-${f1(p.cproj_l)}`} />
          <S k={`${team.conf_short || "Conference"} regular-season title`} v={odds(p.title)} />
          <S k="Top-4 finish" v={odds(p.top4)} />
          {ct ? <S k={`${team.conf_short || "Conference"} tournament title`} v={odds(ct.win)} /> : null}
        </> : null}
      </div>
      <WinsChart dist={p.dist} games={p.games} lo={p.lo} hi={p.hi} />
    </div>
  );
}

/** The score (or tip time) as the link to the game's page. */
function GameLink({ g }) {
  const final = over(g), L = g.live;
  const us = L ? L.us : g.pts, them = L ? L.them : g.opp_pts;
  return (
    <Link href={`/game/?id=${g.id}`} className="glink" title={L ? "Game page" : final ? "Result and box score" : "Matchup page"}
      style={{ color: final && us > them ? "var(--gold)" : undefined }}>
      {final ? `${us > them ? "W" : "L"} ${us}-${them}` : L ? <><span className="onnow">● {L.label}</span> {us}-{them}</> : tipET(g.tip, g.date)}
    </Link>
  );
}

function GameList({ games }) {
  return (
    <table className="glist"><tbody>
      {games.map((g) => (
        <tr key={g.id}>
          <td className="tl">{fmtDate(g.date, { month: "short", day: "numeric" })}</td>
          <td className="tl">{g.site === "A" ? "@" : g.site === "N" ? "vs" : ""} <Seed n={g.opp.seed} /><TeamLink slug={g.opp.slug} div={g.opp.div} name={g.opp.name} />{g.opp.rk ? <span className="rk">#{g.opp.rk}</span> : null}</td>
          <td><GameLink g={g} /></td>
          <td>{over(g) ? "" : g.live?.wp != null ? winPct(g.live.wp) : g.win_prob != null ? pct0(g.win_prob) : ""}</td>
          <td>{over(g) ? <Excite e={g.excitement} /> : g.watch != null ? <span title="Watch Score" style={{ color: "var(--gold)" }}>★ {Math.round(g.watch)}</span> : ""}</td>
        </tr>
      ))}
    </tbody></table>
  );
}

const SPLITS = [["season", "Season"], ["last10", "Last 10"], ["conference", "Conference"]];
const CONTRIB_LABEL = { efg: "eFG%", tov: "TOV%", orb: "ORB%", ftr: "FTr" };

const SHOT_ROWS = [
  ["At the rim", "rim_share", "rim_pct", "Rim share", "Rim%"],
  ["2-pt jumpers", "mid_share", "mid_pct", "Mid share", "Mid%"],
  ["3-pointers", "three_share", "three_pct", "3P share", "3P% · 2P% · FT%"],
  ["Transition", "trans_share", "trans_efg", "Transition", "Trans eFG%"],
];

function ShotMap({ team }) {
  const st = useData(`shooting/${team.div}.json`);
  if (!st.data) return null;
  const rows = st.data.teams;
  const avg = (k) => rows.reduce((a, r) => a + (r[k] || 0), 0) / rows.filter((r) => r[k] != null).length;
  const pts = rows.map((r) => ({
    key: r.slug, x: r.rim_share, y: r.three_share, label: r.name,
    tone: r.slug === team.slug ? "hi" : r.conf && r.conf === team.conf ? "mid" : undefined,
    tip: `${r.name}: ${r.rim_share}% of shots at the rim (${r.rim_pct}% FG), ${r.three_share}% from three (${r.three_pct}%)`,
  }));
  return (
    <div className="panel" style={{ marginTop: 14 }}>
      <h3>Shot profile vs. {team.div.toUpperCase()} <span className="lbl">share of shots at the rim (→) and from three (↑) · <span style={{ color: "var(--gold)" }}>●</span> {team.name} · <span style={{ color: "var(--blue)" }}>●</span> {team.conf_short || "conference"} · dashed = division average</span></h3>
      <ScatterChart points={pts} xLabel="Rim share" yLabel="3P share" xStep={5} yStep={5}
        xFmt={(v) => `${v}%`} yFmt={(v) => `${v}%`} refX={avg("rim_share")} refY={avg("three_share")} labelMid />
    </div>
  );
}

function ShootingPanels({ s, div, team }) {
  if (!s) return null;
  const Panel = ({ side, title }) => (
    <div className="panel">
      <h3>{title}</h3>
      <table>
        <thead><tr><Th k="Stat" left /><Th k="Share" title="Share of field goal attempts" /><Th k="FG%" title={side === "def" ? "Opponents' FG% (eFG% for transition)" : "FG% (eFG% for transition)"} /><Th k="Rk" label={<Stat s="Rk" />} /><Th k="Pctl" label={<Stat s="Pctl" />} /></tr></thead>
        <tbody>
          {SHOT_ROWS.map(([label, sk, pk, sg, pg]) => {
            const [sv] = s[side][sk] || [];
            const [pv, rk, p] = s[side][pk] || [];
            return (
              <tr key={sk}>
                <td className="tl">{side === "def" ? `Opp ${label.toLowerCase()}` : label}</td>
                <td className="muted" title={sg}>{f1(sv)}</td>
                <td>{f1(pv)}</td><td className="muted">{rk ?? "—"}</td><td><PercentileChip p={p} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
  return (
    <>
      <h3 style={{ marginTop: 18 }}>Shot profile <span className="lbl">from play-by-play · {s.g} games · ranks among {div.toUpperCase()} teams</span></h3>
      <div className="panels">
        <Panel side="off" title="Offense" />
        <Panel side="def" title="Defense" />
      </div>
      <div className="legend">At the rim: layups, dunks and tip-ins. Transition: shots within 8 seconds of a defensive rebound or steal. Shares use shots whose type is known. Defensive ranks favour allowing a lower FG%.</div>
      {team ? <ShotMap team={team} /> : null}
    </>
  );
}

function FactorsTab({ d }) {
  const [split, setSplit] = useState("season");
  const [adj, setAdj] = useState(true);
  const f = d.factors;
  if (!f) return <div className="disc">No in-division games yet.</div>;
  const useAdj = adj && split === "season";
  const cell = (side, k) => (useAdj ? f.adjusted[side][k] : f[split][side][k]) || [null, null, null];
  const rows = [["eff", useAdj ? "Efficiency (Adj)" : "Efficiency"], ...FACTORS];
  const Panel = ({ side, title }) => (
    <div className="panel">
      <h3>{title}</h3>
      <table>
        <thead><tr><Th k="Stat" left /><Th k="Value" /><Th k="Rk" label={<Stat s="Rk" />} /><Th k="Pctl" label={<Stat s="Pctl" />} /></tr></thead>
        <tbody>
          {rows.map(([k, label]) => {
            const [v, rk, p] = cell(side, k);
            const name = <Stat s={label} pre={side === "def" && k !== "eff" ? "Opp " : ""} />;
            return <tr key={k}><td className="tl">{name}</td><td>{f1(v)}</td><td className="muted">{rk ?? "—"}</td><td><PercentileChip p={p} /></td></tr>;
          })}
        </tbody>
      </table>
    </div>
  );
  const contrib = d.contrib || {};
  const maxAbs = Math.max(4, ...Object.values(contrib).map((x) => Math.abs(x || 0)));
  const ex = f.extra || {};
  const strip = [["tpar", "3PAr"], ["tp", "3P%"], ["twop", "2P%"], ["ft", "FT%"], ["ast", "AST%"], ["blk", "BLK%"], ["stl", "STL%"], ["tempo", "Tempo"]];
  return (
    <>
      <div className="tbl-ctrl">
        <div className="fbtns">{SPLITS.map(([k, l]) => <button key={k} className={`fb ${split === k ? "on" : ""}`} onClick={() => setSplit(k)}>{l} ({f[k].g})</button>)}</div>
        <div className="fbtns">
          <button className={`fb ${useAdj ? "on" : ""}`} disabled={split !== "season"} onClick={() => setAdj(true)}>Adjusted</button>
          <button className={`fb ${!useAdj ? "on" : ""}`} onClick={() => setAdj(false)}>Raw</button>
        </div>
      </div>
      <div className="panels">
        <Panel side="off" title="Offense" />
        <Panel side="def" title="Defense" />
      </div>
      <div className="panel" style={{ marginTop: 14 }}>
        <h3>Where the margin comes from <span className="lbl">pts/100 vs. division average</span></h3>
        <div className="contrib">
          {["off", "def"].flatMap((side) => Object.keys(CONTRIB_LABEL).map((k) => {
            const v = contrib[`${side}_${k}`];
            if (v == null) return null;
            const w = (Math.abs(v) / maxAbs) * 50;
            return [
              <span key={side + k + "l"}><Stat s={CONTRIB_LABEL[k]} pre={side === "off" ? "" : "Opp "} /></span>,
              <span key={side + k + "b"} className="cbar">
                <span className="axis" />
                <span className="seg" style={{ left: v >= 0 ? "50%" : `${50 - w}%`, width: `${w}%`, background: v >= 0 ? "var(--orange)" : "var(--blue)" }} />
              </span>,
              <span key={side + k + "v"} style={{ textAlign: "right" }}>{signed(v)}</span>,
            ];
          }))}
        </div>
        <div className="lbl" style={{ marginTop: 8 }}>
          Sum {signed(Object.values(contrib).reduce((a, b) => a + (b || 0), 0))} vs Margin {signed(d.ratings.em)} · orange adds to the margin, blue costs it · weights from this division's regression
        </div>
      </div>
      <div className="strip" style={{ marginTop: 14 }}>
        {strip.map(([k, l]) => {
          const [v, rk, p] = ex[k] || [];
          return <div key={k} className="stat"><div className="k"><Stat s={l} /></div><div className="v">{f1(v)}{rk ? <span className="rk">{rk}</span> : null}</div>{p != null ? <PercentileChip p={p} /> : null}</div>;
        })}
      </div>
      <ShootingPanels s={d.shooting} div={d.team.div} team={d.team} />
    </>
  );
}

const SCHED_VIEWS = [["all", "All"], ["past", "Past"], ["future", "Future"]];

function Schedule({ d }) {
  const [view, setView] = useState("all");
  const today = todayET();
  // Past: finished, or dated before today (postponed and canceled games included)
  const past = (g) => over(g) || (g.date < today && g.live?.state !== "live");
  const rows = d.schedule.filter((g) => view === "all" || (view === "past") === past(g));
  const csv = () => rows.map((g) => [g.date, g.site, g.opp.name, g.status, g.pts, g.opp_pts, g.pred_margin, g.margin, g.win_prob,
    g.factors?.off.efg, g.factors?.off.tov, g.factors?.off.orb, g.factors?.off.ftr, g.factors?.def.efg, g.factors?.def.tov, g.factors?.def.orb, g.factors?.def.ftr]);
  return (
    <>
      <div className="tbl-ctrl">
        <div className="fbtns">
          {SCHED_VIEWS.map(([k, l]) => <button key={k} className={`fb ${view === k ? "on" : ""}`} onClick={() => setView(k)}>{l}</button>)}
        </div>
        <span className="lbl">{rows.length} game{rows.length === 1 ? "" : "s"}</span>
        <span className="spacer" />
        <CsvButton filename={`${d.team.slug}-schedule${view === "all" ? "" : "-" + view}.csv`} header={["Date", "Site", "Opp", "Status", "PTS", "Opp PTS", "Pred margin", "Margin", "Win %", "eFG%", "TOV%", "ORB%", "FTr", "Opp eFG%", "Opp TOV%", "Opp ORB%", "Opp FTr"]} rows={csv} />
      </div>
      <div className="tw"><table>
        <thead><tr>
          <Th k="Date" left /><Th k="Opponent" left /><Th k="Result" /><Th k="Pred" title="Predicted margin (pregame)" /><Th k="Win %" />
          <Th k="Watch" /><Th k="Exc" title="Excitement (finals), 0-100: quality, style and stakes; hover a value for the breakdown" />
          {FACTORS.map(([k, l]) => <Th key={k} k={l} />)}
          {FACTORS.map(([k, l]) => <Th key={"d" + k} k={l} label={`Opp ${l}`} />)}
        </tr></thead>
        <tbody>
          {rows.map((g) => {
            const fx = g.factors;
            return (
              <tr key={g.id} title={g.crossover ? "Crossover / non-NCAA opponent: counts toward the record only" : undefined}>
                <td className="tl">{fmtDate(g.date, { month: "short", day: "numeric" })}</td>
                <td className="tl">{g.site === "A" ? "@ " : g.site === "N" ? "vs " : ""}<Seed n={g.opp.seed} /><TeamLink slug={g.opp.slug} div={g.opp.div} name={g.opp.name} />{g.opp.rk ? <span className="rk">#{g.opp.rk}</span> : null}{g.opp.div && g.opp.div !== d.team.div ? <> <DivPill div={g.opp.div} /></> : null}{g.tourney ? <span className="rk">{g.tourney}</span> : g.conf_game ? <span className="rk">conf</span> : null}</td>
                <td><GameLink g={g} /></td>
                <td>{signed(g.pred_margin)}</td>
                <td>{g.win_prob != null ? pct0(g.win_prob) : "—"}</td>
                <td>{g.watch != null ? Math.round(g.watch) : "—"}</td>
                <td>{g.excitement?.excitement != null ? <span className="exc" title={excTitle(g.excitement)}>{g.excitement.excitement}</span> : "—"}</td>
                {["efg", "tov", "orb", "ftr"].map((k) => <td key={k}>{fx ? f1(fx.off[k]) : "—"}</td>)}
                {["efg", "tov", "orb", "ftr"].map((k) => <td key={"d" + k}>{fx ? f1(fx.def[k]) : "—"}</td>)}
              </tr>
            );
          })}
        </tbody>
      </table></div>
    </>
  );
}
