"use client";
import Link from "next/link";
import { useMemo } from "react";
import { useRouter } from "next/navigation";
import { f1, fmtDate, odds, pct0, pctColor, SHADE, signed, useData } from "@/lib/data";
import { Loading, TeamLink } from "@/components/ui";
import { clock, seasonName, useStage } from "@/components/TournamentView";
import { factorLabel, factorNote, factorRows, facts, ord, pick, predict, spoken, verdict } from "@/lib/matchup.mjs";

const SHOTS = [["rim_share", "rim_pct", "At the rim"], ["mid_share", "mid_pct", "Two-point jumpers"], ["three_share", "three_pct", "Threes"]];

/** Two teams in the NCAA tournament field, whether or not the bracket has them playing. */
export default function MatchupView({ div, season, a, b, stage, news }) {
  const router = useRouter();
  const idx = useData(season ? null : "tournament/index.json");
  const yr = season || idx.data?.[div]?.[0];
  const main = useData(yr ? `tournament/${div}-${yr}.json` : null), prof = useData(yr ? `tournament/teams/${div}-${yr}.json` : null);
  const d = main.data, P = prof.data;
  const last = d ? d.stages.length - (d.finished ? 0 : 1) : 0;
  const at = d ? Math.min(Math.max(0, stage ?? (d.finished ? 0 : last)), last) : 0;
  const v = useStage(d, at, news);
  const i = d ? d.teams.findIndex((t) => t.slug === a) : -1, j = d ? d.teams.findIndex((t) => t.slug === b) : -1;
  const go = (x, y) => router.replace(`/tournament/matchup/?${new URLSearchParams({ div, season: yr, a: x, b: y, stage: at, ...(news ? {} : { news: 0 }) })}`, { scroll: false });
  const state = d && P ? { data: d } : { loading: !main.error && !prof.error, error: main.error || prof.error };
  return (
    <Loading state={state}>
      {() => (i < 0 || j < 0 || i === j
        ? <div className="disc">Pick two different teams from the field. <Picker d={d} a={a} b={b} go={go} /></div>
        : <Page {...{ d, P, v, div, i, j, at, go }} />)}
    </Loading>
  );
}

function Picker({ d, a, b, go }) {
  const list = d.teams.map((t) => t).sort((x, y) => x.name.localeCompare(y.name));
  const Sel = ({ v, on, l }) => (
    <select className="tsel" aria-label={l} value={v || ""} onChange={(e) => on(e.target.value)}>
      <option value="" disabled>{l}</option>{list.map((t) => <option key={t.slug} value={t.slug}>{t.name} ({t.seed})</option>)}
    </select>);
  return <span className="mpick"><Sel v={a} l="First team" on={(x) => go(x, b)} /><span className="muted">vs.</span><Sel v={b} l="Second team" on={(x) => go(a, x)} /></span>;
}

function Page({ d, P, v, div, i, j, at, go }) {
  const D = div.toUpperCase();
  const game = d.games.find((g) => v.known(g) && g.teams?.includes(i) && g.teams.includes(j));
  // keep the bracket's order when the game is real
  const [x, y] = game ? game.teams : [i, j];
  const T = [d.teams[x], d.teams[y]], pr = T.map((t) => P.teams[t.slug]), say = spoken(T).map((t) => t.name);
  const done = game && v.shown(game);
  const g = useMemo(() => {
    if (game) return { ...v.win(game), poss: game.poss };
    return predict(d.model, pr[0], pr[1], v.em[x], v.em[y]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [game, v, x, y]);
  const news = v.news ? [x, y].map((t) => v.s.adjust[t]) : [];
  const notes = useMemo(() => pick(facts(P, T, pr, g, D, news), 6, {}, T[0].slug + T[1].slug),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [P, g, x, y, v]);
  const when = game ? [game.region && !d.projected ? game.region : null, d.rounds[game.round].name, game.date ? fmtDate(game.date) : null, clock(game.time), game.tv].filter(Boolean) : ["Hypothetical matchup, on a neutral court"];
  const back = `/tournament/${div === "d2" ? "d2/" : ""}?${new URLSearchParams({ season: d.season, tab: "tv", stage: at })}`;
  return (
    <>
      <div className="tbl-ctrl mtop"><Link className="tlink" href={back}>← {seasonName(d.season)} {D} tournament</Link><Picker d={d} a={T[0].slug} b={T[1].slug} go={go} /></div>
      <div className="panel mhead">
        <div className="lbl">{when.join(" · ")}</div>
        {game?.venue ? <div className="muted tvsite">{game.venue}</div> : null}
        <div className="mteams">{T.map((t, k) => (
          <div key={t.slug} className={done ? (game.won === (k ? y : x) ? "won" : "lost") : ""}>
            <div className="lbl">No. {t.seed} seed · {t.conf} · {t.rec}</div>
            <div className="mname"><TeamLink slug={t.slug} name={t.name} /></div>
            <div className="mnum">{done ? game.score?.[k] : odds(k ? 1 - g.p : g.p)}<span className="muted">{done ? `had a ${odds(k ? 1 - g.p : g.p)} chance` : "to win"}</span></div>
          </div>))}</div>
        <div className="mbar" aria-hidden="true"><i style={{ width: `${100 * g.p}%` }} /></div>
        <div className="muted">{done ? "Projected" : "Projection:"} {say[0]} {Math.round(g.pred[0])}, {say[1]} {Math.round(g.pred[1])} in about {Math.round(g.poss)} possessions.</div>
      </div>
      <div className="panel"><h3>What to watch</h3><ul className="mnotes">{notes.map((n) => <li key={n.key + n.text}>{n.text}</li>)}</ul></div>
      <Profile {...{ T, pr, P, v, x, y, d }} />
      <div className="mgrid">
        <Factors P={P} X={pr[0]} Y={pr[1]} x={say[0]} y={say[1]} D={D} />
        <Factors P={P} X={pr[1]} Y={pr[0]} x={say[1]} y={say[0]} D={D} />
      </div>
      {pr.every((p) => p.shots) ? <div className="mgrid"><Shots P={P} X={pr[0]} Y={pr[1]} x={say[0]} y={say[1]} /><Shots P={P} X={pr[1]} Y={pr[0]} x={say[1]} y={say[0]} /></div> : null}
      <div className="mgrid">{T.map((t, k) => <Players key={t.slug} name={say[k]} p={pr[k].players} news={news[k]?.players} />)}</div>
      <div className="legend">Team and player numbers run through {fmtDate(P.through, { month: "long", day: "numeric" })}. Ranks are among {P.n} {D} teams. Factors are adjusted for opponents; the win chance comes from the ratings, which already include them, so the notes explain the pick rather than change it.</div>
    </>
  );
}

const rankShade = (r, n) => pctColor(100 * (1 - (r - 1) / (n - 1)), SHADE);
const V = ({ x, n, d = 1, plain = false }) => (x ? <td style={plain ? undefined : { backgroundColor: rankShade(x[1], n) }}>{x[0].toFixed(d)}<span className="rk">{ord(x[1])}</span></td> : <td>—</td>);

function Profile({ T, pr, P, v, x, y, d }) {
  const cols = d.rounds.map((r, k) => [k, r]).filter(([k]) => k > Math.max(d.first_round, v.s.round) || k === d.rounds.length - 1).filter(([k]) => k > d.first_round);
  const n = d.rounds.length;
  return (
    <div className="panel"><h3>Side by side</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Team</th><th title={d.weights ? "Blend of KenPom, Torvik, Massey and our rating" : "Our rating"}>{d.weights ? "Composite" : "Margin"}</th><th>Offense</th><th>Defense</th><th>Tempo</th><th>FT%</th>
          {cols.map(([k, r]) => <th key={k} title={`Chance of reaching the ${r.name}`}>{r.short}</th>)}<th>Title</th></tr></thead>
        <tbody>{T.map((t, k) => { const o = v.odds[k ? y : x], p = pr[k]; return (
          <tr key={t.slug}><td className="name">{t.name}</td><td className="eff">{signed(v.em[k ? y : x])}</td>
            <V x={p.o} n={P.n} /><V x={p.d} n={P.n} /><V x={p.t} n={P.n} plain /><V x={p.ft} n={P.n} />
            {cols.map(([c, r]) => <td key={r.key}>{odds(o[c - 1])}</td>)}<td>{odds(o[n - 1])}</td></tr>); })}</tbody>
      </table></div></div>
  );
}

function Factors({ P, X, Y, x, y, D }) {
  const rows = factorRows(P, X, Y), used = {}, sum = rows.reduce((a, r) => a + r.pts, 0);
  return (
    <div className="panel"><h3>{x} offense <span className="muted">vs.</span> {y} defense</h3>
      <div className="mfac">{rows.map((r) => (
        <div key={r.k} className="mf">
          <div className="mfh"><b>{factorLabel(r.k)}</b><span className={`mv ${Math.abs(r.pts) < 1 ? "" : r.pts > 0 ? "up" : "dn"}`}>{verdict(r, x, y)}</span></div>
          <div className="mfn">
            <span style={{ backgroundColor: rankShade(r.off[1], P.n) }}><i>{x}</i>{f1(r.off[0])} <em>{ord(r.off[1])}</em></span>
            <span style={{ backgroundColor: rankShade(r.def[1], P.n) }}><i>{y} {r.k === "tov" ? "forces" : "allows"}</i>{f1(r.def[0])} <em>{ord(r.def[1])}</em></span>
            <span><i>Expected</i><b>{f1(r.exp)}</b> <em>avg {f1(r.avg)}</em></span>
            <span title="Points per 100 possessions against an average matchup"><i>Worth</i><b className={r.pts > 0 ? "tup" : "tdn"}>{signed(r.pts)}</b> <em>pts</em></span>
          </div>
          <p>{factorNote(r, x, y, D, used)}</p>
        </div>))}</div>
      <div className="legend">All together, {signed(sum)} points per 100 possessions for {x} against an average matchup. Shooting is effective field goal percentage; turnovers are per 100 possessions; offensive rebounding is the share of misses rebounded; free throws are makes per 100 shots.</div>
    </div>
  );
}

function Shots({ P, X, Y, x, y }) {
  return (
    <div className="panel"><h3>Where {x} shoots</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Shot</th><th>Share</th><th>Made</th><th>{y} allows</th><th>Average</th></tr></thead>
        <tbody>{SHOTS.map(([s, m, l]) => (
          <tr key={s}><td className="tl">{l}</td><td>{f1(X.shots.off[s]?.[0])}%<span className="rk">{ord(X.shots.off[s]?.[1])}</span></td>
            {[X.shots.off[m], Y.shots.def[m]].map((c, k) => <td key={k} style={c ? { backgroundColor: rankShade(c[1], P.n) } : undefined}>{f1(c?.[0])}%<span className="rk">{c ? ord(c[1]) : ""}</span></td>)}
            <td className="muted">{f1(P.avg[m])}%</td></tr>))}</tbody>
      </table></div></div>
  );
}

const Listed = ({ p }) => (p ? <span className="lnews" title={`${p.source === "official" ? "Official report" : `Reported by ${p.source}`}; ${signed(p.pts)} points a game in the odds`}>{p.status}</span> : null);

function Players({ name, p, news = [] }) {
  return (
    <div className="panel"><h3>{name} players</h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><th className="tl">Player</th><th title="Minutes a game">Min</th><th title="Points a game">Pts</th><th title="Rebounds a game">Reb</th><th title="Assists a game">Ast</th><th title="Share of the team's possessions he uses while on the floor">Usg%</th><th title="Points per shooting attempt, counting free throws, as a percentage">TS%</th><th title="Three-point percentage">3P%</th><th title="Box plus/minus: points per 100 possessions better than an average player in the division">BPM</th></tr></thead>
        <tbody>{p.map((q) => (
          <tr key={q.id}><td className="name">{q.name}<span className="rk">{[q.pos, q.cls].filter(Boolean).join(", ")}</span><Listed p={news.find((l) => l.name === q.name)} /></td>
            <td>{f1(q.min)}</td><td className="eff">{f1(q.pts)}</td><td>{f1(q.reb)}</td><td>{f1(q.ast)}</td><td>{f1(q.usg)}</td><td>{f1(q.ts)}</td><td>{q.tpa >= 10 ? f1(q.tp_pct) : "—"}</td>
            <td title={q.rk?.bpm ? `${ord(q.rk.bpm)} in the division` : undefined}>{signed(q.bpm)}</td></tr>))}</tbody>
      </table></div></div>
  );
}
