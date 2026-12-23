"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import { addDays, fmtDate, todayET, useData } from "@/lib/data";
import { BetaBadge, CsvButton, DivPill, DivTabs, Loading, TeamLink, Th, excTitle } from "@/components/ui";

const PERIODS = [["7", "Last 7 days"], ["30", "Last 30 days"], ["all", "Season"]];
const BANDS = [[0, 20], [20, 40], [40, 60], [60, 101]];
const PAGE = 100;

function corr(xs, ys) {
  const n = xs.length;
  if (n < 3) return null;
  const mx = xs.reduce((a, b) => a + b, 0) / n, my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) { const dx = xs[i] - mx, dy = ys[i] - my; sxy += dx * dy; sxx += dx * dx; syy += dy * dy; }
  return sxx && syy ? sxy / Math.sqrt(sxx * syy) : null;
}

export default function ExcitementView({ div }) {
  const state = useData(`excitement/${div}.json`);
  return (
    <>
      <div className="sh">
        <div className="st">{div.toUpperCase()} Best Games<BetaBadge title="Watch Score and Excitement are new: still being checked against results" /></div>
        <div className="sd">Every final ranked by Excitement: the <Link href="/methodology/" className="tlink">Watch Score</Link> formula with what actually happened. Drama (how much the result was in doubt) replaces expected closeness, and Style is how the game was played. Team quality and Stakes are the pregame values.</div>
      </div>
      <Loading state={state}>{(d) => <Archive d={d} div={div} />}</Loading>
    </>
  );
}

function Archive({ d, div }) {
  const [period, setPeriod] = useState("30");
  const [conf, setConf] = useState("");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState(["exc", -1]);
  const [shown, setShown] = useState(PAGE);
  const confs = useMemo(() => {
    const m = new Map();
    for (const g of d.games) for (const s of [g.home, g.away]) if (s.div === div && s.conf) m.set(s.conf, s.conf_short || s.conf.toUpperCase());
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [d, div]);
  const rows = useMemo(() => {
    const since = period === "all" ? "" : addDays(todayET(), -Number(period));
    const needle = q.trim().toLowerCase();
    let r = d.games.filter((g) => g.date >= since &&
      (!conf || [g.home, g.away].some((s) => s.div === div && s.conf === conf)) &&
      (!needle || [g.home, g.away].some((s) => (s.name || "").toLowerCase().includes(needle))));
    const [k, dir] = sort;
    const val = (g) => (k === "date" ? g.date + String(g.id).padStart(8, "0") : g[k]);
    return [...r].sort((a, b) => {
      const x = val(a), y = val(b);
      if (x == null) return 1; if (y == null) return -1;
      return (x < y ? -1 : x > y ? 1 : 0) * dir;
    });
  }, [d, div, period, conf, q, sort]);
  const click = (k) => { setSort(([sk, sd]) => [k, sk === k ? -sd : k === "date" ? -1 : -1]); setShown(PAGE); };
  const th = (k, label, title) => <Th k={label} title={title} onClick={() => click(k)} sorted={sort[0] === k} dir={sort[1]} />;

  return (
    <>
      <div className="tbl-ctrl">
        <DivTabs div={div} base="excitement" />
        <div className="fbtns">
          {PERIODS.map(([k, l]) => <button key={k} className={`fb ${period === k ? "on" : ""}`} onClick={() => { setPeriod(k); setShown(PAGE); }}>{l}</button>)}
        </div>
        {confs.length ? (
          <select className="tsel" value={conf} onChange={(e) => { setConf(e.target.value); setShown(PAGE); }}>
            <option value="">All conferences</option>{confs.map(([c, s]) => <option key={c} value={c}>{s}</option>)}
          </select>
        ) : null}
        <input className="tsearch" placeholder="Team…" value={q} onChange={(e) => { setQ(e.target.value); setShown(PAGE); }} style={{ width: 130 }} />
        <span className="spacer" />
        <CsvButton filename={`${div}-excitement.csv`} header={["Date", "Away", "Away PTS", "Home", "Home PTS", "OT", "Excitement", "Drama", "Style", "Team quality", "Stakes", "Watch", "Lead changes", "Longest run"]}
          rows={() => rows.map((g) => [g.date, g.away.name, g.away.pts, g.home.name, g.home.pts, g.ot, g.exc, g.drama, g.style, g.q, g.stakes, g.watch, g.lc, g.run])} />
      </div>
      <Picks rows={rows} />
      <div className="tw"><table>
        <thead><tr>
          {th("date", "Date")}
          <Th k="Game" left />
          {th("exc", "Excitement", "Excitement, 0-100: 35% drama between good teams, 35% style, 30% stakes")}
          {th("drama", "Drama", "How much the result was in doubt: total movement of the in-game win probability")}
          {th("style", "Style", "Pace, scoring, threes, dunks and transition")}
          {th("q", "Teams", "Team quality, from the pregame ratings")}
          {th("stakes", "Stakes", "Pregame Stakes: how much the game could move the conference title odds")}
          {th("watch", "Watch", "Pregame Watch Score")}
          {th("lc", "Lead changes", "Lead changes")}
          {th("run", "Longest run", "Longest run of unanswered points")}
        </tr></thead>
        <tbody>
          {rows.slice(0, shown).map((g) => {
            const aw = g.away.pts > g.home.pts;
            return (
              <tr key={g.id}>
                <td className="tl"><Link href={`/game/?id=${g.id}`} className="tlink">{fmtDate(g.date, { month: "short", day: "numeric" })}</Link></td>
                <td className="tl">
                  {g.away.div !== div ? <><DivPill div={g.away.div} /> </> : null}<span style={{ color: aw ? "var(--gold)" : undefined }}><TeamLink slug={g.away.slug} div={g.away.div} name={g.away.name} /> {g.away.pts}</span>
                  <span className="muted">{g.neutral ? " vs " : " @ "}</span>
                  {g.home.div !== div ? <><DivPill div={g.home.div} /> </> : null}<span style={{ color: aw ? undefined : "var(--gold)" }}><TeamLink slug={g.home.slug} div={g.home.div} name={g.home.name} /> {g.home.pts}</span>
                  {g.ot ? <span className="rk">{g.ot > 1 ? `${g.ot}OT` : "OT"}</span> : null}{g.conf_game ? <span className="rk">conf</span> : null}
                </td>
                <td><span className="exc" title={excTitle({ excitement: g.exc, drama: g.drama, style: g.style, q: g.q, stakes: g.stakes, lead_changes: g.lc, max_run: g.run })}>{g.exc ?? "—"}</span></td>
                <td>{g.drama}</td>
                <td>{g.style}</td>
                <td>{g.q ?? "—"}</td>
                <td>{g.stakes ?? "—"}</td>
                <td>{g.watch != null ? Math.round(g.watch) : "—"}</td>
                <td>{g.lc ?? "—"}</td>
                <td>{g.run ? `${g.run}-0` : "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table></div>
      <div className="lbl" style={{ marginTop: 8 }}>
        {rows.length ? `${Math.min(shown, rows.length)} of ${rows.length} games` : "No games with Excitement yet for these filters."}
        {rows.length > shown ? <> · <button className="fb" onClick={() => setShown(shown + PAGE)}>Show more</button></> : null}
      </div>
    </>
  );
}

/** How well the pregame Watch Score picked these games. Excitement shares team quality and
 *  Stakes with the Watch Score, so the panel also compares just the predictions (expected
 *  closeness and style, g.fc) with how they turned out (Drama and Style). */
function Picks({ rows }) {
  const scored = rows.filter((g) => g.watch != null && g.exc != null);
  if (scored.length < 20) return null;
  const played = (g) => (g.drama + g.style) / 2;
  const r = corr(scored.map((g) => g.watch), scored.map((g) => g.exc));
  const fc = scored.filter((g) => g.fc != null);
  const rp = corr(fc.map((g) => g.fc), fc.map(played));
  const mean = (b, f) => (b.length ? b.reduce((s, g) => s + f(g), 0) / b.length : null);
  const cut = scored.map((g) => g.exc).sort((a, b) => b - a)[Math.floor(scored.length / 10)];
  const bands = BANDS.map(([lo, hi]) => {
    const b = scored.filter((g) => g.watch >= lo && g.watch < hi);
    return { lo, hi, n: b.length, avg: mean(b, (g) => g.exc), played: mean(b, played), top: mean(b, (g) => (g.exc >= cut ? 1 : 0)) };
  });
  const best = Math.max(...bands.map((b) => b.avg ?? 0));
  const c2 = (x) => (x == null ? "—" : x.toFixed(2));
  return (
    <div className="panel" style={{ marginBottom: 16 }}>
      <h3>How well the Watch Score picked <span className="lbl">{scored.length} games with a pregame score</span></h3>
      <div className="bars" style={{ gridTemplateColumns: "max-content minmax(48px, 1fr) max-content", gap: "8px 12px", maxWidth: 560 }}>
        {bands.map((b) => (
          <span key={b.lo} style={{ display: "contents" }}>
            <span>Watch {b.lo}{b.hi > 100 ? "+" : `–${b.hi}`}</span>
            <span className="bt"><span className="bf exc-bf" style={{ width: `${b.avg == null ? 0 : (100 * b.avg) / Math.max(best, 1)}%`, display: "block" }} /></span>
            <span style={{ lineHeight: 1.25 }}>
              {b.avg == null ? "—" : <>Excitement <b>{Math.round(b.avg)}</b><br /><span className="muted" style={{ fontSize: "0.85em" }}>Drama + Style {Math.round(b.played)}</span></>}
              <br /><span className="muted" style={{ fontSize: "0.85em", whiteSpace: "nowrap" }}>{b.n ? `${b.n} games · ${Math.round(100 * b.top)}% in top 10%` : ""}</span>
            </span>
          </span>
        ))}
      </div>
      <div className="sd" style={{ marginTop: 10 }}>Correlation with Excitement: <b>{c2(r)}</b>. Just the predictions, expected closeness and style against actual Drama and Style: <b>{c2(rp)}</b>. The first runs higher partly because both scores use the same team quality and Stakes.</div>
    </div>
  );
}
