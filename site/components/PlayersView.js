"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import { byRegion, f1, useData } from "@/lib/data";
import { CsvButton, DivTabs, Loading, TeamLink, Th } from "@/components/ui";
import { confLabel } from "@/components/ConferencesView";
import { ScatterChart } from "@/components/charts";

const C = {
  ppg: ["ppg", "PPG"], rpg: ["rpg", "RPG"], apg: ["apg", "APG"], min_pct: ["min_pct", "Min%"],
  ortg: ["ortg", "ORtg", "Player ORtg"], usg: ["usg", "Usg%"], efg: ["efg", "eFG%"], ts: ["ts", "TS%"],
  orb_pct: ["orb_pct", "ORB%"], drb_pct: ["drb_pct", "DRB%"], ast_pct: ["ast_pct", "AST%", "Player AST%"],
  tov_pct: ["tov_pct", "TOV%", "Player TOV%"], blk_pct: ["blk_pct", "BLK%"], stl_pct: ["stl_pct", "STL%"],
  fc40: ["fc40", "FC/40"], tp_pct: ["tp_pct", "3P%", "3P% · 2P% · FT%"], tpar: ["tpar", "3PAr"],
  ft_pct: ["ft_pct", "FT%", "3P% · 2P% · FT%"], ftr: ["ftr", "FTr"], rim_pct: ["rim_pct", "Rim%"],
  rim_share: ["rim_share", "Rim share"], mid_pct: ["mid_pct", "Mid%"], fd40: ["fd40", "FD/40"],
  bpm: ["bpm", "BPM"], obpm: ["obpm", "OBPM"], dbpm: ["dbpm", "DBPM"],
  on_ortg: ["on_ortg", "On ORtg"], on_drtg: ["on_drtg", "On DRtg"], on_net: ["on_net", "On net"],
};
const GROUPS = {
  "Overview": ["ppg", "rpg", "apg", "min_pct", "bpm", "ortg", "usg", "ts"],
  "Shooting": ["efg", "ts", "rim_pct", "rim_share", "mid_pct", "tp_pct", "tpar", "ft_pct", "ftr"],
  "Playmaking & boards": ["usg", "ast_pct", "tov_pct", "orb_pct", "drb_pct"],
  "Defense": ["drb_pct", "blk_pct", "stl_pct", "fc40"],
  "Impact": ["min_pct", "bpm", "obpm", "dbpm", "on_ortg", "on_drtg", "on_net", "fd40"],
};
const ALL = Object.keys(C).map((k) => C[k]);
const SIGNED = { on_net: true, bpm: true, obpm: true, dbpm: true };
const ONCOURT = { on_ortg: true, on_drtg: true, on_net: true };
const CLASSES = ["Fr", "So", "Jr", "Sr", "Gr"];
const MIN_PCT = 40;
// "Adjust for opponents": only the stats where adjusting predicted later games better
const ADJ = ["ppg", "ortg", "ts", "efg", "ftr"];
let adjSaved = false;      // carries over between divisions
// Shooting minimums: [attempt field, attempts per team game, what is counted]
const SHOT_MIN = {
  tp_pct: ["tpa", 1.5, "3-point attempts"], ft_pct: ["fta", 1.5, "free-throw attempts"],
  rim_pct: ["rim_a", 1.5, "attempts at the rim"], mid_pct: ["mid_a", 1, "mid-range attempts"],
  efg: ["fga", 3, "field-goal attempts"], ts: ["fga", 3, "field-goal attempts"],
};
const shotNeed = (k, p) => SHOT_MIN[k] ? Math.ceil(SHOT_MIN[k][1] * (p.tg || p.g || 0)) : 0;
const siteOk = (k, p) => !SHOT_MIN[k] || p[SHOT_MIN[k][0]] === undefined || (p[SHOT_MIN[k][0]] ?? 0) >= shotNeed(k, p);
// NCAA official qualifiers (also Sports Reference's): made per game played, and 75% of
// the team's games. Rim% and Mid% have no official standard, so they keep the site rule.
const NCAA_MIN = { tp_pct: ["tpm", 2.5, "3-pointers made"], ft_pct: ["ftm", 2.5, "free throws made"],
  efg: ["fgm", 5, "field goals made"], ts: ["pts", 10, "points"] };
const ncaaOk = (k, p) => {
  if (!NCAA_MIN[k]) return siteOk(k, p);
  const [f, per] = NCAA_MIN[k];
  if (p[f] === undefined) return true;
  return p.g >= 0.75 * (p.tg || p.g) && (p[f] ?? 0) >= per * p.g;
};
const SHOT_MODES = {
  site: ["Site minimums", "Shooting sorts need, per team game: 1.5 3PA / FTA / rim attempts · 1 mid-range attempt · 3 FGA for eFG% and TS%."],
  ncaa: ["NCAA minimums", "NCAA qualifiers, per game played: 2.5 3PM for 3P% · 2.5 FTM for FT% · 5 FGM for eFG% · 10 PTS for TS%, and 75% of team games. Rim% and Mid% use the site minimums."],
  off: ["No shooting minimum", ""],
};
const shotOk = (mode, k, p) => mode === "off" || (mode === "ncaa" ? ncaaOk(k, p) : siteOk(k, p));
const shotTip = (mode, k, p, few) => {
  if (mode === "ncaa" && NCAA_MIN[k] && p[NCAA_MIN[k][0]] != null) {
    const [f, per, what] = NCAA_MIN[k];
    return `${p[f]} ${what} in ${p.g} games (${p.tg} team games)${few ? ` · needs ${per}/game and ${Math.ceil(0.75 * (p.tg || p.g))} games` : ""}`;
  }
  if (SHOT_MIN[k] && p[SHOT_MIN[k][0]] != null) return `${p[SHOT_MIN[k][0]]} ${SHOT_MIN[k][2]}${few ? ` (minimum ${shotNeed(k, p)})` : ""}`;
  return undefined;
};

export default function PlayersView({ div }) {
  const state = useData(`players/${div}.json`);
  return (
    <>
      <div className="sh"><div className="st">{div.toUpperCase()} Players</div>
      </div>
      <Loading state={state}>{(d) => <Board div={div} d={d} />}</Loading>
    </>
  );
}

function Board({ div, d }) {
  const [sort, setSort] = useState(["bpm", -1]);
  const [group, setGroup] = useState("Overview");
  const COLS = GROUPS[group].map((k) => C[k]);
  const [conf, setConf] = useState("");
  const [region, setRegion] = useState("");
  const [cls, setCls] = useState("");
  const [pos, setPos] = useState("");
  const [q, setQ] = useState("");
  const [minOn, setMinOn] = useState(true);
  const [shotMode, setShotMode] = useState("site");
  const [adj, setAdjState] = useState(adjSaved);
  const setAdj = (v) => { adjSaved = v; setAdjState(v); };
  const isAdj = (k) => adj && ADJ.includes(k);
  // adjusted values replace the shown ones; `raw` keeps the originals for the tooltips
  const players = useMemo(() => (adj ? d.players.map((p) => ({ ...p, ...Object.fromEntries(ADJ.map((k) => [k, p.adj?.[k] ?? null])), raw: p })) : d.players), [d, adj]);
  const confs = useMemo(() => {
    const m = new Map(d.players.filter((p) => p.conf && (!region || p.region === region)).map((p) => [p.conf, p.conf_short || confLabel(p.conf)]));
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [d, region]);
  const regions = useMemo(() => [...new Set(d.players.map((p) => p.region).filter(Boolean))].sort(byRegion), [d]);
  const rows = useMemo(() => {
    const [k, dir] = sort;
    return players
      .filter((p) => (!minOn || p.min_pct >= MIN_PCT) && shotOk(shotMode, k, p) && (!conf || p.conf === conf) && (!region || p.region === region) && (!cls || p.cls === cls) && (!pos || (p.pos || "").includes(pos)) &&
        (!q || `${p.name} ${p.team}`.toLowerCase().includes(q.toLowerCase())))
      .sort((a, b) => {
        const va = k === "name" ? a.name : a[k], vb = k === "name" ? b.name : b[k];
        if (va == null) return 1; if (vb == null) return -1;
        return (typeof va === "string" ? va.localeCompare(vb) : va - vb) * dir;
      }).slice(0, 500);
  }, [players, sort, conf, region, cls, pos, q, minOn, shotMode]);
  const click = (k) => setSort(([sk, sd]) => (sk === k ? [k, -sd] : [k, k === "name" ? 1 : -1]));
  return (
    <>
      <div className="tbl-ctrl">
        <DivTabs div={div} base="players" />
        <input className="tsearch" placeholder="Search players or teams" value={q} onChange={(e) => setQ(e.target.value)} />
        {regions.length ? <select className="tsel" value={region} onChange={(e) => { setRegion(e.target.value); setConf(""); }} title="NCAA region"><option value="">All regions</option>{regions.map((r) => <option key={r}>{r}</option>)}</select> : null}
        <select className="tsel" value={conf} onChange={(e) => setConf(e.target.value)}><option value="">All conferences</option>{confs.map(([c, label]) => <option key={c} value={c}>{label}</option>)}</select>
        <select className="tsel" value={cls} onChange={(e) => setCls(e.target.value)}><option value="">All classes</option>{CLASSES.map((c) => <option key={c}>{c}</option>)}</select>
        <select className="tsel" value={pos} onChange={(e) => setPos(e.target.value)}><option value="">All positions</option>{["G", "F", "C"].map((c) => <option key={c}>{c}</option>)}</select>
        <span className="spacer" />
        <span className="lbl">{rows.length === 500 ? "Top 500 shown" : `${rows.length} players`}</span>
        <CsvButton filename={`${div}-players.csv`} header={["Player", "Team", "Conf", "Cls", "Pos", "G", "Team G", ...ALL.map(([k, l]) => (isAdj(k) ? `Adj ${l}` : l)), "PTS", "FGM", "FGA", "3PM", "3PA", "FTM", "FTA", "Rim att", "Mid att"]}
          rows={() => rows.map((p) => [p.name, p.team, p.conf, p.cls, p.pos, p.g, p.tg, ...ALL.map(([k]) => p[k]), p.pts, p.fgm, p.fga, p.tpm, p.tpa, p.ftm, p.fta, p.rim_a, p.mid_a])} />
      </div>
      <div className="fbtns" style={{ marginBottom: 6 }}>
        {Object.keys(GROUPS).map((g) => <button key={g} className={`fb ${group === g ? "on" : ""}`} onClick={() => setGroup(g)}>{g}</button>)}
      </div>
      <div className="pmins">
        <label title="Show scoring stats adjusted for the defenses each player has faced"><input type="checkbox" checked={adj} onChange={(e) => setAdj(e.target.checked)} /> Adjust for opponents</label>
        <label title="Only players who have played at least 40% of their team's minutes"><input type="checkbox" checked={minOn} onChange={(e) => setMinOn(e.target.checked)} /> 40%+ of team minutes</label>
        <select className="tsel" value={shotMode} onChange={(e) => setShotMode(e.target.value)} title="When sorting by a shooting percentage, only players who meet the minimum">
          {Object.entries(SHOT_MODES).map(([v, [l]]) => <option key={v} value={v}>{l}</option>)}</select>
        <span className="lbl">{SHOT_MODES[shotMode][1]}{shotMode !== "off" ? " Gray = below the minimum." : ""}</span>
      </div>
      {adj ? <div className="legend" style={{ margin: "0 0 8px" }}>PPG, ORtg, TS%, eFG% and FTr are adjusted for the defenses each player has faced and for home court. Other stats aren't, because adjusting them didn't help or barely moved them. <Link href="/methodology/#opponent-adjusted" style={{ color: "var(--blue)", textDecoration: "underline" }}>How it works</Link></div> : null}
      <div className="tw"><table>
        <thead><tr>
          <Th k="Player" left onClick={() => click("name")} sorted={sort[0] === "name"} dir={sort[1]} />
          <Th k="Team" left /><Th k="Cls" left /><Th k="Pos" left /><Th k="G" />
          {COLS.map(([k, l, g]) => <Th key={k} k={g || l} label={isAdj(k) ? `Adj ${l}` : l} cls={isAdj(k) ? "adjh" : ""} onClick={() => click(k)} sorted={sort[0] === k} dir={sort[1]} />)}
        </tr></thead>
        <tbody>{rows.map((p, i) => (
          <tr key={p.name + p.slug + i}>
            <td className="name sticky">{p.name}{p.no != null && p.no !== "" ? <span className="rk">#{p.no}</span> : null}</td>
            <td className="tl"><TeamLink slug={p.slug} name={p.team} /> <span className="rk" title={p.town || ""}>{p.conf_short || ""}</span></td>
            <td className="tl muted">{p.cls || ""}</td><td className="tl muted">{p.pos || ""}</td><td>{p.g}</td>
            {COLS.map(([k]) => {
              const oc = ONCOURT[k];
              const small = oc && p[k] != null && (p.on_poss ?? 0) < 150;
              const few = !oc && p[k] != null && !shotOk(shotMode === "off" ? "site" : shotMode, k, p);
              const was = isAdj(k) ? `Unadjusted: ${f1(p.raw[k])}` : null;
              const base = oc && p.on_poss != null ? `${p.on_poss} possessions with him on the floor` : shotTip(shotMode, k, p, few);
              return <td key={k} className={small || few ? "muted" : undefined} title={[was, base].filter(Boolean).join(" · ") || undefined}>{SIGNED[k] && p[k] != null ? (p[k] > 0 ? "+" : "") + f1(p[k]) : f1(p[k])}</td>;
            })}
          </tr>))}
        </tbody>
      </table></div>
      {group === "Shooting" ? <Finishing rows={rows} div={div} /> : null}
    </>
  );
}


function Finishing({ rows, div }) {
  const pool = rows.filter((p) => (p.rim_a || 0) >= 20 && p.rim_pct != null && p.rim_share != null);
  if (pool.length < 5) return null;
  const top = new Set([...pool].filter((p) => p.rim_a >= 40).sort((a, b) => b.rim_pct - a.rim_pct).slice(0, 8).map((p) => p.name + p.slug));
  const avg = (k) => pool.reduce((a, p) => a + p[k], 0) / pool.length;
  const pts = pool.map((p) => ({
    key: p.name + p.slug, x: p.rim_share, y: p.rim_pct, label: p.name,
    tone: top.has(p.name + p.slug) ? "mid" : undefined,
    tip: `${p.name} (${p.team}): ${p.rim_m}-${p.rim_a} at the rim (${p.rim_pct}%), ${p.rim_share}% of his shots`,
  }));
  return (
    <div className="panel" style={{ marginTop: 16 }}>
      <h3>Finishing <span className="lbl">FG% at the rim (↑) against share of shots taken there (→) · players shown in the table with 20+ rim attempts · labelled: best finishers with 40+ attempts · dashed = average</span></h3>
      <ScatterChart points={pts} xLabel="Rim share" yLabel="Rim FG%" xStep={10} yStep={10}
        xFmt={(v) => `${v}%`} yFmt={(v) => `${v}%`} refX={avg("rim_share")} refY={avg("rim_pct")} labelMid />
      <div className="legend">Follows the filters above (division, region, conference, class, position, search). Hover a dot for the player.</div>
    </div>
  );
}
