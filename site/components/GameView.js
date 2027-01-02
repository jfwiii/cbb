"use client";
import { useMemo, useState } from "react";
import { liveOdds, useLiveExcitement, useLiveLines } from "@/lib/live";
import { f1, fmtDate, pct0, pctColor, SHADE, signed, tipET, useData } from "@/lib/data";
import { Absences, ConfName, DivPill, Loading, Stat, Stream, Tags, TeamLink, Th, excTitle, playedQuality } from "@/components/ui";
import Why from "@/components/Why";
import { playedWhy, qualityWhy, stakesWhy, stylePlayedWhy, styleWhy } from "@/lib/why.mjs";

const GOOD_LOW = { tov: true }; // for the offense, lower is better

const Bar = ({ l, v, why, exc }) => (
  <><span>{l}</span><span className="bt"><span className={`bf ${exc ? "exc-bf" : ""}`} style={{ width: `${v || 0}%`, display: "block" }} /></span>
    <span className="bn"><Why title={l} lines={why}>{v == null ? "—" : Math.round(v)}</Why></span></>
);

function Bars({ g }) {
  const c = g.components;
  if (!c) return null;
  return (
    <div className="bars three" style={{ width: 230 }}>
      <Bar l="Quality" v={100 * c.close_good} why={qualityWhy(g, c)} />
      <Bar l="Style" v={100 * c.style} why={styleWhy(g, c)} />
      <Bar l="Stakes" v={100 * c.stakes} why={stakesWhy(g, c)} />
    </div>
  );
}

function ExcitePanel({ g, e, live }) {
  return (
    <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 10 }}>
      <div style={{ textAlign: "center", minWidth: 76 }} title={excTitle(e)}><div className="wscore exc-score">{e.excitement ?? "—"}</div><div className="lbl" style={{ fontSize: 9 }}>Excitement</div></div>
      <div className="bars three" style={{ width: 230 }}>
        {e.q != null ? <Bar exc l="Quality" v={playedQuality(e)} why={playedWhy(e, live)} /> : null}
        <Bar exc l="Style" v={e.style} why={stylePlayedWhy(e, null, live)} />
        {e.stakes != null ? <Bar exc l="Stakes" v={e.stakes} why={stakesWhy(g, g.components)} /> : null}
      </div>
    </div>
  );
}

function LiveExcite({ g, L }) {
  const [el, e] = useLiveExcitement(g, L);
  return <div ref={el}>{e ? <ExcitePanel g={g} e={e} live={L.state === "live"} /> : null}</div>;
}

function TeamHead({ s, final, other, live, ours, theirs }) {
  const won = live ? live.state === "final" && ours > theirs : final && s.pts > other.pts;
  const rt = s.ratings || s.pregame_rating;
  return (
    <div style={{ flex: "1 1 300px", minWidth: 260 }}>
      <div className="lbl"><DivPill div={s.div} /> {s.seed ? <span className="seedl">No. {s.seed} seed · </span> : null}{s.conf ? <ConfName short={s.conf_short} name={s.conf_name} conf={s.conf} /> : ""}</div>
      <div className="lbl" style={{ marginBottom: 8, marginTop: 3, letterSpacing: 0.4 }}>{s.w}-{s.l}{s.ratings ? ` · #${s.ratings.rk} of ${s.ratings.n}` : ""}{s.town ? ` · ${s.town}` : ""}</div>
      <div className="tname" style={{ fontFamily: "'Bebas Neue',sans-serif", fontSize: 38, lineHeight: 1, color: won ? "var(--gold)" : undefined }}>
        <TeamLink slug={s.slug} div={s.div} name={s.full_name || s.name} />
      </div>
      {s.nickname ? <div className="lbl" style={{ letterSpacing: 0.4, marginTop: 2 }}>{s.nickname}</div> : null}
      {rt ? <div className="lbl" style={{ letterSpacing: 0.4 }}>{s.ratings ? "" : `Pregame #${rt.rk} · `}<span title="Adjusted efficiency margin, offensive efficiency, defensive efficiency and tempo">Margin {signed(rt.em)} · Off {f1(rt.o)} · Def {f1(rt.d)} · Tempo {f1(rt.t)}</span></div> : null}
      <div style={{ fontFamily: "'DM Mono',monospace", fontSize: 30, marginTop: 6 }}>
        {live ? ours : final ? s.pts : s.pred != null ? <span className="muted">{Math.round(s.pred)}</span> : ""}
      </div>
    </div>
  );
}

function Block({ b, g, showActual }) {
  const off = g[b.off], def = g[b.def];
  const final = g.status === "final" && showActual;
  const actual = final ? off.actual : null;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>{off.name} offense <span className="muted">vs.</span> {def.name} defense</h3>
      <div className="tw" style={{ border: "none" }}><table className="ff">
        <thead><tr>
          <th className="tl">Factor</th><th>{off.name} off</th><th><Stat s="Pctl" /></th><th></th><th>{def.name} def</th><th><Stat s="Pctl" /></th>
          <th className="eff">Projected</th><th>Division avg</th>{final ? <th className="eff">Actual</th> : null}
        </tr></thead>
        <tbody>
          {b.rows.map((r) => {
            const edge = r.gap == null ? "" : r.gap > 0 ? "◀" : "▶";
            const hot = b.matchup_to_watch === r.k;
            return (
              <tr key={r.k} style={hot ? { outline: "1px solid rgba(251,191,36,.5)" } : undefined} title={hot ? "The matchup to watch: widest percentile gap" : undefined}>
                <td className="tl">{hot ? "★ " : ""}<Stat s={r.label} /></td>
                <td style={{ backgroundColor: r.off[2] != null ? pctColor(r.off[2], SHADE) : undefined }}>{f1(r.off[0])}</td>
                <td className="muted">{r.off[2] != null ? Math.round(r.off[2]) : "—"}</td>
                <td style={{ textAlign: "center", color: "var(--gold)" }} title="Edge: the side that ranks better here">{edge}</td>
                <td style={{ backgroundColor: r.def[2] != null ? pctColor(r.def[2], SHADE) : undefined }}>{f1(r.def[0])}</td>
                <td className="muted">{r.def[2] != null ? Math.round(r.def[2]) : "—"}</td>
                <td className="eff">{f1(r.proj)}</td>
                <td className="muted">{f1(r.avg)}</td>
                {final ? <td className="eff">{actual ? f1(actual[r.k]) : "—"}</td> : null}
              </tr>
            );
          })}
          <tr>
            <td className="tl">Tempo (AdjT)</td>
            <td>{f1(b.tempo?.[0]?.[0])}</td><td className="muted">{b.tempo?.[0]?.[1] ? `#${b.tempo[0][1]}` : ""}</td><td></td>
            <td>{f1(b.tempo?.[1]?.[0])}</td><td className="muted">{b.tempo?.[1]?.[1] ? `#${b.tempo[1][1]}` : ""}</td>
            <td className="eff">{f1(g.poss)} poss</td><td></td>{final ? <td className="eff">{f1(actual?.poss)}</td> : null}
          </tr>
        </tbody>
      </table></div>
      <div className="legend">◀ / ▶ point to the side that ranks better in each factor. Projected = division average + this offense's effect + this defense's effect (opponent- and venue-adjusted). ★ marks the widest percentile gap.</div>
    </div>
  );
}

const pctStr = (m, a) => (a ? `${m}-${a}` : "0-0");

function TeamTotals({ g }) {
  const rows = [g.away, g.home].filter((s) => s.actual);
  if (!rows.length) return null;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Team totals</h3>
      <div className="tw" style={{ border: "none" }}><table className="wraph">
        <thead><tr><th className="tl">Team</th><th><Stat s="PTS" /></th><th><Stat s="FG" /></th><th><Stat s="3P" /></th><th><Stat s="FT" /></th><th><Stat s="OREB" /></th><th><Stat s="DREB" /></th><th><Stat s="AST" /></th><th><Stat s="STL" /></th><th><Stat s="BLK" /></th><th><Stat s="TOV" /></th><th><Stat s="PF" /></th><th title="Possessions"><Stat s="Poss" /></th><th title="Points per 100 possessions"><Stat s="ORtg" /></th></tr></thead>
        <tbody>{rows.map((s) => { const b = s.actual.box; return (
          <tr key={s.slug}><td className="name">{s.name}</td><td className="eff">{b.pts}</td>
            <td>{pctStr(b.fgm, b.fga)}</td><td>{pctStr(b.tpm, b.tpa)}</td><td>{pctStr(b.ftm, b.fta)}</td>
            <td>{b.oreb}</td><td>{b.dreb}</td><td>{b.ast}</td><td>{b.stl}</td><td>{b.blk}</td><td>{b.tov}</td><td>{b.pf}</td>
            <td>{f1(s.actual.poss)}</td><td>{f1(s.actual.eff)}</td></tr>); })}
        </tbody>
      </table></div>
    </div>
  );
}

function Zones({ g }) {
  const rows = [g.away, g.home].filter((s) => s.zones);
  if (!rows.length) return null;
  const Z = ({ m, a }) => <td>{m ?? 0}-{a ?? 0}<span className="rk">{a ? `${Math.round((100 * (m || 0)) / a)}%` : ""}</span></td>;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Shot zones</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Team</th><Th k="Rim%" label="At the rim" /><Th k="Mid%" label="2-pt jumpers" /><th>3-pointers</th><Th k="Transition" label="Transition" /></tr></thead>
        <tbody>{rows.map((s) => { const z = s.zones; return (
          <tr key={s.slug}><td className="name">{s.name}</td>
            <Z m={z.rim_m} a={z.rim_a} /><Z m={z.jumper_m} a={z.jumper_a} /><Z m={z.three_m} a={z.three_a} />
            <td>{z.trans_m}-{z.trans_a}<span className="rk">{z.trans_pts} pts</span></td></tr>); })}
        </tbody>
      </table></div>
      <div className="legend">From the play-by-play. Transition: shots within 8 seconds of a defensive rebound or steal.{rows.some((s) => s.zones.unknown_a) ? " Some missed jumpers couldn't be classed as 2s or 3s." : ""}</div>
    </div>
  );
}

function FactorsActual({ g }) {
  if (!g.home.actual) return null;
  const K = [["efg", "eFG%"], ["tov", "TOV%"], ["orb", "ORB%"], ["ftr", "FTr"], ["tpar", "3PAr"]];
  if (!g.blocks) return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Four factors</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Offense</th>{K.map(([, l]) => <th key={l}><Stat s={l} /></th>)}</tr></thead>
        <tbody>{[g.away, g.home].filter((s) => s.actual).map((s) => (
          <tr key={s.slug}><td className="name">{s.name}</td>{K.map(([k]) => <td key={k} className="eff">{f1(s.actual[k])}</td>)}</tr>))}
        </tbody>
      </table></div>
    </div>
  );
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Four factors: actual vs. projected</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Offense</th>{K.map(([, l]) => <th key={l}><Stat s={l} /></th>)}</tr></thead>
        <tbody>{g.blocks.map((b) => {
          const s = g[b.off];
          const proj = Object.fromEntries(b.rows.map((r) => [r.k, r.proj]));
          return (
            <tr key={b.off}><td className="name">{s.name}</td>
              {K.map(([k]) => {
                const a = s.actual[k], p = proj[k];
                const diff = a != null && p != null ? a - p : null;
                return <td key={k}><span className="eff">{f1(a)}</span> <span className="rk" title="Projected">{p != null ? `proj ${f1(p)}` : ""}</span>{diff != null && Math.abs(diff) >= 3 ? <span className="rk" style={{ color: (k === "tov" ? -diff : diff) > 0 ? "var(--orange)" : "var(--blue)" }}>{diff > 0 ? "▲" : "▼"}</span> : null}</td>;
              })}
            </tr>);
        })}</tbody>
      </table></div>
      <div className="legend">▲/▼: at least 3 points above or below the projection (orange = better than expected for the offense, blue = worse).</div>
    </div>
  );
}

function BoxScore({ s }) {
  if (!s.box?.length) return null;
  const tot = s.actual?.box;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>{s.full_name || s.name}</h3>
      <div className="tw" style={{ border: "none" }}><table className="wraph">
        <thead><tr><th className="tl">Player</th><th><Stat s="MIN" /></th><th><Stat s="PTS" /></th><th><Stat s="FG" /></th><th><Stat s="3P" /></th><th><Stat s="FT" /></th><th><Stat s="OREB" /></th><th><Stat s="DREB" /></th><th><Stat s="AST" /></th><th><Stat s="STL" /></th><th><Stat s="BLK" /></th><th><Stat s="TOV" /></th><th><Stat s="PF" /></th>
          <th title="Effective field goal %"><Stat s="eFG%" /></th><th title="True shooting %"><Stat s="TS%" /></th><th title="Share of team possessions used while on the floor"><Stat s="Usg%" /></th><th title="Offensive rating (Oliver): points produced per 100 possessions used"><Stat s="ORtg" /></th></tr></thead>
        <tbody>
          {s.box.map((p, i) => (
            <tr key={p.name + i} style={i > 0 && p.starter !== s.box[i - 1].starter ? { borderTop: "1px solid var(--bdr)" } : undefined}>
              <td className="name">{p.name}{p.no != null && p.no !== "" ? <span className="rk">#{p.no}</span> : null}</td>
              <td>{f1(p.min)}</td><td className="eff">{p.pts}</td>
              <td>{pctStr(p.fgm, p.fga)}</td><td>{pctStr(p.tpm, p.tpa)}</td><td>{pctStr(p.ftm, p.fta)}</td>
              <td>{p.oreb}</td><td>{p.dreb}</td><td>{p.ast}</td><td>{p.stl}</td><td>{p.blk}</td><td>{p.tov}</td><td>{p.pf}</td>
              <td>{f1(p.efg)}</td><td>{f1(p.ts)}</td><td>{f1(p.usg)}</td><td>{f1(p.ortg)}</td>
            </tr>
          ))}
          {tot ? (
            <tr style={{ borderTop: "2px solid var(--bdr)" }}>
              <td className="name">Team</td><td></td><td className="eff">{tot.pts}</td>
              <td>{pctStr(tot.fgm, tot.fga)}</td><td>{pctStr(tot.tpm, tot.tpa)}</td><td>{pctStr(tot.ftm, tot.fta)}</td>
              <td>{tot.oreb}</td><td>{tot.dreb}</td><td>{tot.ast}</td><td>{tot.stl}</td><td>{tot.blk}</td><td>{tot.tov}</td><td>{tot.pf}</td>
              <td colSpan={4}></td>
            </tr>
          ) : null}
        </tbody>
      </table></div>
      <div className="legend">Starters first. Advanced stats are for this game only.</div>
    </div>
  );
}

function Players({ s }) {
  if (!s.players?.length) return null;
  return (
    <div className="panel">
      <h3>{s.name}: key players</h3>
      <div className="tw" style={{ border: "none" }}><table><thead><tr>
        <th className="tl">Player</th><th className="tl">Cls</th><Th k="BPM" /><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th title="Offensive rating (Oliver)">ORtg</th><th>Usg%</th><th>TS%</th>
      </tr></thead><tbody>
        {s.players.map((p) => (
          <tr key={p.name}>
            <td className="name">{p.name}{p.no != null && p.no !== "" ? <span className="rk">#{p.no}</span> : null}</td>
            <td className="tl muted">{p.cls || ""}</td>
            <td className="eff" title={p.obpm != null ? `OBPM ${p.obpm > 0 ? "+" : ""}${p.obpm} · DBPM ${p.dbpm > 0 ? "+" : ""}${p.dbpm}` : undefined}>{p.bpm == null ? "—" : `${p.bpm > 0 ? "+" : ""}${f1(p.bpm)}`}</td>
            <td>{f1(p.min)}</td><td>{f1(p.pts)}</td><td>{f1(p.reb)}</td><td>{f1(p.ast)}</td>
            <td>{f1(p.ortg)}</td><td>{f1(p.usg)}</td><td>{f1(p.ts)}</td>
          </tr>
        ))}
      </tbody></table></div>
      <div className="legend">Season averages per game; top 6 by minutes.</div>
    </div>
  );
}

function ArchivedPregame({ g }) {
  const rows = [g.away, g.home];
  if (g.home_win_prob == null) return <div className="disc">No pregame prediction was stored for this game{g.crossover ? " (teams in different divisions)" : ""}.</div>;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Pregame prediction</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Team</th><th>Rank</th><th>Margin</th><th>Off</th><th>Def</th><th>Tempo</th><th>Win prob</th><th className="eff">Projected</th><th className="eff">Actual</th></tr></thead>
        <tbody>{rows.map((s) => { const r = s.pregame_rating || {}; const p = s === g.home ? g.home_win_prob : 1 - g.home_win_prob; return (
          <tr key={s.slug}><td className="name">{s.name}</td><td>{r.rk ? `#${r.rk}` : "—"}</td><td>{signed(r.em)}</td><td>{f1(r.o)}</td><td>{f1(r.d)}</td><td>{f1(r.t)}</td>
            <td>{pct0(p)}</td><td className="eff">{s.pred != null ? Math.round(s.pred) : "—"}</td><td className="eff">{s.pts}</td></tr>); })}
        </tbody>
      </table></div>
      <div className="legend">Ratings as of {g.ratings_date ? fmtDate(g.ratings_date, { month: "short", day: "numeric" }) : "the morning of the game"}, the last fit before tipoff; projected {f1(g.poss)} possessions. Factor-by-factor matchups are shown only for games near today.</div>
    </div>
  );
}

function Body({ g, final }) {
  const [view, setView] = useState(final ? "Result" : "Pregame");
  const gone = [g.away, g.home].filter((s) => s.absences?.length);
  const pregame = g.archived ? <ArchivedPregame g={g} /> : (
    <>
      {gone.length ? (
        <div className="panel" style={{ marginBottom: 14 }}>
          <h3>Missing or just back</h3>
          <div className="panels">{gone.map((s) => <div key={s.slug}><div className="lbl">{s.name}</div><Absences list={s.absences} /></div>)}</div>
          <div className="legend">From box scores, for players averaging 20+ minutes; not an injury report. The projection doesn&apos;t adjust for them.</div>
        </div>
      ) : null}
      {g.blocks ? g.blocks.map((b) => <Block key={b.off} b={b} g={g} showActual={false} />) :
        <div className="disc">Teams in different divisions: the ratings are fitted per division, so there's no factor-by-factor projection for this game.</div>}
      <div className="panels">
        <Players s={g.away} />
        <Players s={g.home} />
      </div>
    </>
  );
  if (!final) return pregame;
  return (
    <>
      <div className="fbtns" style={{ marginBottom: 14 }}>
        {["Result", "Pregame"].map((v) => <button key={v} className={`fb ${view === v ? "on" : ""}`} onClick={() => setView(v)}>{v === "Pregame" ? "Pregame ratings" : "Result & box score"}</button>)}
      </div>
      {view === "Result" ? (
        <>
          <TeamTotals g={g} />
          <FactorsActual g={g} />
          <Zones g={g} />
          <BoxScore s={g.away} />
          <BoxScore s={g.home} />
        </>
      ) : pregame}
    </>
  );
}

export default function GameView({ id }) {
  const state = useData(`game/${id}.json`);
  const lines = useLiveLines(useMemo(() => (state.data ? [state.data] : []), [state.data]));
  return (
    <Loading state={state.error ? { ...state, error: { message: "No page for this game yet: matchup pages cover games up to 7 days ahead, and results once they're final" } } : state}>
      {(g) => {
        const final = g.status === "final";
        const L = lines[g.id];
        const fav = g.home_win_prob == null ? null : g.home_win_prob >= 0.5 ? [g.home, g.home_win_prob] : [g.away, 1 - g.home_win_prob];
        return (
          <>
            <div className="lbl" style={{ marginBottom: 8 }}>
              {g.tourney ? <span className="seedl">{g.tourney} · </span> : null}{g.date ? fmtDate(g.date, { weekday: "long", month: "short", day: "numeric" }) : ""} · {final ? "Final" : L ? (L.state === "final" ? L.label : <span className="onnow">● {L.label}</span>) : g.status === "live" ? "Live" : tipET(g.tip, g.date)}{!final && !L && g.status !== "live" && g.tip_src === "school" ? <span title="Time from the home team's schedule page (ncaa.com lists a different time)" style={{ color: "var(--gold)" }}>*</span> : null}
              {final || L?.state === "final" ? "" : g.tv ? ` · ${g.tv}` : <Stream s={g.stream} pre=" · " />}{g.venue ? ` · ${g.venue}` : ""}{g.neutral ? " · neutral site" : ""}{g.conf_game && !g.tourney ? " · conference game" : ""}
            </div>
            <div style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-start", marginBottom: 12 }}>
              <TeamHead s={g.away} final={final} other={g.home} live={L} ours={L?.away} theirs={L?.home} />
              <div style={{ fontFamily: "'Bebas Neue',sans-serif", fontSize: 30, color: "var(--t3)", alignSelf: "center" }}>{g.neutral ? "vs" : "@"}</div>
              <TeamHead s={g.home} final={final} other={g.away} live={L} ours={L?.home} theirs={L?.away} />
              {g.archived && !fav && !g.excitement ? null : <div className="panel" style={{ flex: "0 1 360px", minWidth: 260 }}>
                {final && g.excitement ? <ExcitePanel g={g} e={g.excitement} /> : L ? <LiveExcite g={g} L={L} /> : null}
                {g.watch != null ? <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                  <div style={{ textAlign: "center", minWidth: final || L ? 76 : undefined }}><div className="wscore">{Math.round(g.watch)}</div>{final || L ? <div className="lbl" style={{ fontSize: 9 }}>Watch</div> : null}</div><Bars g={g} /></div> : g.archived ? null : <div className="muted">No Watch Score (crossover game)</div>}
                {fav ? <div className="lbl" style={g.archived ? undefined : { marginTop: 8 }}>{final || L ? "Pregame: " : ""}{fav[0].full_name || fav[0].name} {pct0(fav[1])} · {f1(g.poss)} possessions{L && g.home.pred != null ? ` · projected ${Math.round(g.away.pred)}-${Math.round(g.home.pred)}` : ""}</div> : null}
                <Tags tags={g.tags} detail />
              </div>}
            </div>
            {L?.state === "live" && (L.close || L.wp != null) ? <div className={L.close ? "switchnow" : "disc"} title="From the score, time left and the pregame spread">{L.close ? <span className="sw-h">Close and late </span> : null}{liveOdds(g, L)}</div> : null}
            {L?.state === "final" ? <div className="disc">Final. The box score and the official Excitement rating arrive with the overnight update.</div> : null}
            <Body g={g} final={final} />
          </>
        );
      }}
    </Loading>
  );
}
