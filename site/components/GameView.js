"use client";
import { f1, fmtDate, pct0, pctColor, SHADE, signed, tipET, useData } from "@/lib/data";
import { BetaBadge, ConfName, DivPill, Loading, Tags, TeamLink } from "@/components/ui";

const GOOD_LOW = { tov: true }; // for the offense, lower is better

function Bars({ c }) {
  if (!c) return null;
  const B = ({ l, v }) => (<><span>{l}</span><span className="bt"><span className="bf" style={{ width: `${Math.round(100 * (v || 0))}%`, display: "block" }} /></span></>);
  return <div className="bars" style={{ width: 200 }}><B l="Close+good" v={c.close_good} /><B l="Style" v={c.style} /><B l="Stakes" v={c.stakes} /></div>;
}

function TeamHead({ s, final, other }) {
  const won = final && s.pts > other.pts;
  return (
    <div style={{ flex: 1, minWidth: 220 }}>
      <div className="lbl"><DivPill div={s.div} /> {s.conf ? <ConfName short={s.conf_short} name={s.conf_name} conf={s.conf} /> : ""}</div>
      <div className="lbl" style={{ marginBottom: 8, marginTop: 3 }}>{s.w}-{s.l}{s.ratings ? ` · #${s.ratings.rk} of ${s.ratings.n}` : ""}{s.town ? ` · ${s.town}` : ""}</div>
      <div className="tname" style={{ fontFamily: "'Bebas Neue',sans-serif", fontSize: 38, lineHeight: 1, color: won ? "var(--gold)" : undefined }}>
        <TeamLink slug={s.slug} name={s.name} />
      </div>
      {s.ratings ? <div className="lbl">AdjEM {signed(s.ratings.em)} · AdjO {f1(s.ratings.o)} · AdjD {f1(s.ratings.d)} · AdjT {f1(s.ratings.t)}</div> : null}
      <div style={{ fontFamily: "'DM Mono',monospace", fontSize: 30, marginTop: 6 }}>
        {final ? s.pts : s.pred != null ? <span className="muted">{Math.round(s.pred)}</span> : ""}
      </div>
    </div>
  );
}

function Block({ b, g }) {
  const off = g[b.off], def = g[b.def];
  const final = g.status === "final";
  const actual = final ? off.actual : null;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>{off.name} offense <span className="muted">vs.</span> {def.name} defense</h3>
      <div className="tw" style={{ border: "none" }}><table className="ff">
        <thead><tr>
          <th className="tl">Factor</th><th>{off.name} off</th><th>Pctl</th><th></th><th>{def.name} def</th><th>Pctl</th>
          <th className="eff">Projected</th><th>Div avg</th>{final ? <th className="eff">Actual</th> : null}
        </tr></thead>
        <tbody>
          {b.rows.map((r) => {
            const edge = r.gap == null ? "" : r.gap > 0 ? "◀" : "▶";
            const hot = b.matchup_to_watch === r.k;
            return (
              <tr key={r.k} style={hot ? { outline: "1px solid rgba(251,191,36,.5)" } : undefined} title={hot ? "The matchup to watch: widest percentile gap" : undefined}>
                <td className="tl">{hot ? "★ " : ""}{r.label}</td>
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

function Players({ s }) {
  if (!s.players?.length) return null;
  return (
    <div className="panel">
      <h3>{s.name}: key players</h3>
      <table><thead><tr>
        <th className="tl">Player</th><th className="tl">Cls</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th title="Offensive rating (Oliver)">ORtg</th><th>Usg%</th><th>TS%</th>
      </tr></thead><tbody>
        {s.players.map((p) => (
          <tr key={p.name}>
            <td className="name">{p.name}{p.no != null && p.no !== "" ? <span className="rk">#{p.no}</span> : null}</td>
            <td className="tl muted">{p.cls || ""}</td>
            <td>{f1(p.min)}</td><td>{f1(p.pts)}</td><td>{f1(p.reb)}</td><td>{f1(p.ast)}</td>
            <td>{f1(p.ortg)}</td><td>{f1(p.usg)}</td><td>{f1(p.ts)}</td>
          </tr>
        ))}
      </tbody></table>
      <div className="legend">Season averages per game; top 6 by minutes.</div>
    </div>
  );
}

export default function GameView({ id }) {
  const state = useData(`game/${id}.json`);
  return (
    <Loading state={state.error ? { ...state, error: { message: "Matchup pages cover games from 3 days back to 7 days ahead" } } : state}>
      {(g) => {
        const final = g.status === "final";
        const fav = g.home_win_prob == null ? null : g.home_win_prob >= 0.5 ? [g.home, g.home_win_prob] : [g.away, 1 - g.home_win_prob];
        return (
          <>
            <div className="lbl" style={{ marginBottom: 8 }}>
              {g.date ? fmtDate(g.date, { weekday: "long", month: "short", day: "numeric" }) : ""} · {final ? "Final" : g.status === "live" ? "Live" : tipET(g.tip)}
              {g.tv ? ` · ${g.tv}` : ""}{g.venue ? ` · ${g.venue}` : ""}{g.neutral ? " · neutral site" : ""}{g.conf_game ? " · conference game" : ""}
              <BetaBadge />
            </div>
            <div style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-end", marginBottom: 12 }}>
              <TeamHead s={g.away} final={final} other={g.home} />
              <div style={{ fontFamily: "'Bebas Neue',sans-serif", fontSize: 30, color: "var(--t3)", paddingBottom: 8 }}>{g.neutral ? "vs" : "@"}</div>
              <TeamHead s={g.home} final={final} other={g.away} />
              <div className="panel" style={{ minWidth: 260 }}>
                {g.watch != null ? <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                  <div className="wscore">{Math.round(g.watch)}</div><Bars c={g.components} /></div> : <div className="muted">No Watch Score (crossover game)</div>}
                {fav ? <div className="lbl" style={{ marginTop: 8 }}>{final ? "Pregame: " : ""}{fav[0].name} {pct0(fav[1])} · {f1(g.poss)} possessions</div> : null}
                <Tags tags={g.tags} detail />
              </div>
            </div>
            {g.blocks ? g.blocks.map((b) => <Block key={b.off} b={b} g={g} />) :
              <div className="disc">Teams in different divisions: the ratings are fitted per division, so there's no factor-by-factor projection for this game.</div>}
            <div className="panels">
              <Players s={g.away} />
              <Players s={g.home} />
            </div>
          </>
        );
      }}
    </Loading>
  );
}
