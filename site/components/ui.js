"use client";
import Link from "next/link";
import { f1, pctColor, useGlossary, downloadCsv } from "@/lib/data";
import { discounted } from "@/lib/quality.mjs";

export function DivPill({ div }) {
  if (!div) return null;
  return <span className={`pill pill-${div}`}>{div.toUpperCase()}</span>;
}

export function ConfLink({ conf, div }) {
  if (!conf) return <span className="muted">—</span>;
  return <span className="conf">{conf.toUpperCase()}</span>;
}

/** Pass `div` where the team may be a non-NCAA opponent: those have no page to link to. */
/** A tournament seed, shown before the team's name. */
export const Seed = ({ n }) => (n ? <><span className="seed" title={`No. ${n} seed`}>{n}</span>{" "}</> : null);

export function TeamLink({ slug, name, div }) {
  if (!slug || (div !== undefined && !["d1", "d2", "d3"].includes(div))) return <span>{name}</span>;
  return <Link href={`/team/${slug}/`} className="tlink">{name}</Link>;
}

/** Value with small grey rank after it, KenPom-style. */
export function ValRank({ v, rk, digits = 1, small }) {
  return (
    <span>
      {v == null ? "—" : Number(v).toFixed(digits)}
      {rk ? <span className="rk">{rk}</span> : null}
    </span>
  );
}

/** CTG-style percentile chip: fills to the percentile on the blue-grey-orange scale. */
export function PercentileChip({ p }) {
  if (p == null) return <span className="pchip empty" />;
  return (
    <span className="pchip" title={`${Math.round(p)}th percentile`}>
      <span className="pfill" style={{ width: `${Math.max(4, p)}%`, background: pctColor(p) }} />
      <span className="ptxt">{Math.round(p)}</span>
    </span>
  );
}

/** Column header with glossary hover text. */
/** Full names for stat abbreviations, shown where the screen has room. */
export const LONG = {
  "eFG%": "Effective FG%", "TS%": "True Shooting %", "TOV%": "Turnover %", "ORB%": "Offensive Reb %", "DRB%": "Defensive Reb %",
  "FTr": "Free Throw Rate", "3PAr": "3‑Point Attempt Rate", "3P%": "3‑Point %", "2P%": "2‑Point %", "FT%": "Free Throw %",
  "AST%": "Assist %", "BLK%": "Block %", "STL%": "Steal %", "Usg%": "Usage %", "Min%": "Minutes %", "Eff": "Efficiency",
  "Mid%": "Mid-range %", "FC/40": "Fouls / 40", "FD/40": "Fouls Drawn / 40", "PPG": "Points / Game", "RPG": "Rebounds / Game", "APG": "Assists / Game",
  "ORtg": "Off Rating", "DRtg": "Def Rating", "On ORtg": "On-court Off Rating", "On DRtg": "On-court Def Rating", "On net": "On-court Net Rating",
  "PTS": "Points", "MIN": "Minutes", "FG": "Field Goals", "3P": "3‑Pointers", "FT": "Free Throws", "OREB": "Off Reb", "DREB": "Def Reb",
  "AST": "Assists", "STL": "Steals", "BLK": "Blocks", "TOV": "Turnovers", "PF": "Fouls", "Poss": "Possessions",
  "Rk": "Rank", "Pctl": "Percentile", "Pred": "Predicted", "Exc": "Excitement",
};

/** A stat name: spelled out on wide screens, abbreviated on narrow ones. */
export function Stat({ s, pre = "" }) {
  if (!LONG[s]) return <>{pre}{s}</>;
  return <><span className="long-lbl">{pre}{LONG[s]}</span><span className="short-lbl">{pre}{s}</span></>;
}

export function Th({ k, label, onClick, sorted, dir, left, title, cls }) {
  const g = useGlossary();
  const def = title || (g[k] ? `${g[k].name}: ${g[k].def}` : undefined);
  return (
    <th className={`${left ? "tl" : ""} ${sorted ? "sorted" : ""} ${cls || ""}`} onClick={onClick} title={def}>
      {label ?? k}{sorted ? <span className="arr">{dir > 0 ? "▲" : "▼"}</span> : null}
    </th>
  );
}

export function Sparkline({ values, w = 80, h = 20 }) {
  const v = (values || []).filter((x) => x != null);
  if (v.length < 2) return <span className="muted">—</span>;
  const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const pts = v.map((x, i) => `${(i / (v.length - 1)) * w},${h - 2 - ((x - lo) / span) * (h - 4)}`).join(" ");
  const up = v[v.length - 1] >= v[0];
  return (
    <svg width={w} height={h} className="spark" aria-label={`trend ${f1(v[0])} to ${f1(v[v.length - 1])}`}>
      <polyline points={pts} fill="none" stroke={up ? "var(--orange)" : "var(--blue)"} strokeWidth="1.5" />
    </svg>
  );
}

export function CsvButton({ filename, header, rows }) {
  return (
    <button className="fb" onClick={() => downloadCsv(filename, header, rows())} title="Download this table as CSV">
      ↓ CSV
    </button>
  );
}

export function Loading({ state, children }) {
  if (state.error) return <div className="disc">Couldn't load data ({String(state.error.message || state.error)}).</div>;
  if (state.loading || !state.data) return <div className="skeleton"><div /><div /><div /><div /></div>;
  return children(state.data);
}

/** Team Ratings / Four Factors: swaps the whole page, so it looks unlike the filter buttons. */
export function ViewToggle({ div, view }) {
  return (
    <div className="vtog" role="group" aria-label="View">
      {[["ratings", "Ratings"], ["factors", "Four Factors"]].map(([k, l]) => (
        <Link key={k} href={`/${div}/${k}/`} className={k === view ? "on" : ""} aria-current={k === view ? "page" : undefined}>{l}</Link>
      ))}
    </div>
  );
}

export function DivTabs({ div, base }) {
  return (
    <div className="fbtns">
      {["d1", "d2", "d3"].map((d) => (
        <Link key={d} href={`/${d}/${base}/`} className={`fb ${d === div ? "on" : ""}`}>{d.toUpperCase()}</Link>
      ))}
    </div>
  );
}

/** Quality as it turned out (0-100), the counterpart of the Watch Score's: how much the result was
 *  in doubt ("Drama" in the data and pipeline), discounted for the teams by
 *  power. null without a pregame Watch Score. */
export const playedQuality = (e) => (e?.drama == null || e.q == null ? null : Math.round(discounted(e.drama, e.q / 100)));
export const QUALITY_T = "Quality: how much the result was in doubt, weighted toward two good teams";

/** Post-game Excitement (0-100): the Watch Score formula on what happened, with the breakdown on hover. */
export function excTitle(e) {
  return `${e.excitement == null ? "No Excitement rating (no pregame Watch Score)" : `Excitement ${e.excitement}`}: ${e.q != null ? `Quality ${playedQuality(e)} (how much the result was in doubt, weighted toward two good teams) · ` : ""}Style ${e.style} (pace, scoring, threes, dunks, transition)` +
    (e.q != null ? ` · Stakes ${e.stakes} (pregame)` : "") +
    (e.lead_changes != null ? ` · ${e.lead_changes} lead change${e.lead_changes === 1 ? "" : "s"}` : "") +
    (e.max_run ? ` · longest run ${e.max_run}-0` : "");
}

export function Excite({ e, label }) {
  if (e?.excitement == null) return null;
  return <span className="exc" title={excTitle(e)}>{label ? "Excitement " : "⚡"}{e.excitement}</span>;
}

/** Style tags: one pill per tag (⇄ = the pairing runs both ways); hover for the details. */
export function Tags({ tags, max, detail }) {
  if (!tags?.length) return null;
  const shown = max ? tags.slice(0, max) : tags;
  return (
    <>
      <div className="tags">
        {shown.map((t, i) => (
          <span key={i} className={`tag ${t.kind}`} title={t.detail || ""}>
            {t.name}{t.both ? " ⇄" : ""}
          </span>
        ))}
        {max && tags.length > max ? <span className="tag" title={tags.slice(max).map((t) => t.name).join(", ")}>+{tags.length - max}</span> : null}
      </div>
      {detail ? shown.filter((t) => t.detail).map((t, i) => (
        <div key={i} className="tag-detail"><b>{t.name}{t.both ? " ⇄" : ""}:</b> {t.detail}</div>
      )) : null}
    </>
  );
}

/** Conference label: short on narrow screens, full name on wide ones. */
export function ConfName({ short, name, mid, conf }) {
  const s = short || (conf || "").toUpperCase();
  const wide = mid || name;
  if (!wide || wide === s) return <span title={name && name !== s ? name : undefined}>{s}</span>;
  return <span title={name}><span className="narrow-only">{s}</span><span className="wide-only">{wide}</span></span>;
}

/** Rotation players who missed the latest games, or are just back. Box scores say who didn't
 *  play, not why. */
export function Absences({ list }) {
  if (!list?.length) return null;
  const n = (k) => (k === 1 ? "last game" : `last ${k} games`);
  return (
    <ul className="gone">
      {list.map((p) => (
        <li key={p.name}>
          <b>{p.name}</b> {p.kind === "out" ? `missed the ${n(p.missed)}` : `is back after missing ${p.missed} games`}
          <span className="muted"> · {Math.round(p.min)} min{p.bpm == null ? "" : `, ${p.bpm > 0 ? "+" : ""}${p.bpm.toFixed(1)} BPM`}</span>
        </li>
      ))}
    </ul>
  );
}

/** "Watch: FloCollege ($)", with ($) for confirmed paid streams: the home school's stream, for games not on TV. */
export function Stream({ s, pre = "" }) {
  if (!s) return null;
  const t = s.cost === "paid" ? "Needs a subscription or a single-game pass" : s.cost === "free" ? "Live games are free" : "We haven't confirmed whether it's free";
  return <>{pre}<a className="stream" href={s.url} target="_blank" rel="noopener noreferrer" title={`The home school's stream. ${t}`}>Watch: {s.name}{s.cost === "paid" ? " ($)" : ""} ↗</a></>;
}
