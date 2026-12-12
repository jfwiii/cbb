"use client";
import { useMemo, useState } from "react";
import { f1, useData } from "@/lib/data";
import { BetaBadge, CsvButton, DivTabs, Loading, TeamLink, Th } from "@/components/ui";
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

export default function PlayersView({ div }) {
  const state = useData(`players/${div}.json`);
  return (
    <>
      <div className="sh"><div className="st">{div.toUpperCase()} Players<BetaBadge title="BPM and the play-by-play stats are new this season" /></div>
        <div className="sd">Minimum 40% of team minutes for inclusion.</div></div>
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
  const confs = useMemo(() => {
    const m = new Map(d.players.filter((p) => p.conf && (!region || p.region === region)).map((p) => [p.conf, p.conf_short || confLabel(p.conf)]));
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [d, region]);
  const regions = useMemo(() => [...new Set(d.players.map((p) => p.region).filter(Boolean))].sort(), [d]);
  const rows = useMemo(() => {
    const [k, dir] = sort;
    return d.players
      .filter((p) => (!conf || p.conf === conf) && (!region || p.region === region) && (!cls || p.cls === cls) && (!pos || (p.pos || "").includes(pos)) &&
        (!q || `${p.name} ${p.team}`.toLowerCase().includes(q.toLowerCase())))
      .sort((a, b) => {
        const va = k === "name" ? a.name : a[k], vb = k === "name" ? b.name : b[k];
        if (va == null) return 1; if (vb == null) return -1;
        return (typeof va === "string" ? va.localeCompare(vb) : va - vb) * dir;
      }).slice(0, 500);
  }, [d, sort, conf, region, cls, pos, q]);
  const click = (k) => setSort(([sk, sd]) => (sk === k ? [k, -sd] : [k, k === "name" ? 1 : -1]));
  return (
    <>
      <div className="tbl-ctrl">
        <DivTabs div={div} base="players" />
        <input className="tsearch" placeholder="Search players or teams" value={q} onChange={(e) => setQ(e.target.value)} />
        {regions.length ? <select className="tsel" value={region} onChange={(e) => { setRegion(e.target.value); setConf(""); }} title="NCAA tournament region"><option value="">All regions</option>{regions.map((r) => <option key={r}>{r}</option>)}</select> : null}
        <select className="tsel" value={conf} onChange={(e) => setConf(e.target.value)}><option value="">All conferences</option>{confs.map(([c, label]) => <option key={c} value={c}>{label}</option>)}</select>
        <select className="tsel" value={cls} onChange={(e) => setCls(e.target.value)}><option value="">All classes</option>{CLASSES.map((c) => <option key={c}>{c}</option>)}</select>
        <select className="tsel" value={pos} onChange={(e) => setPos(e.target.value)}><option value="">All positions</option>{["G", "F", "C"].map((c) => <option key={c}>{c}</option>)}</select>
        <span className="spacer" />
        <span className="lbl">{rows.length === 500 ? "Top 500 shown" : `${rows.length} players`}</span>
        <CsvButton filename={`${div}-players.csv`} header={["Player", "Team", "Conf", "Cls", "Pos", "G", ...ALL.map(([, l]) => l)]}
          rows={() => rows.map((p) => [p.name, p.team, p.conf, p.cls, p.pos, p.g, ...ALL.map(([k]) => p[k])])} />
      </div>
      <div className="fbtns" style={{ marginBottom: 10 }}>
        {Object.keys(GROUPS).map((g) => <button key={g} className={`fb ${group === g ? "on" : ""}`} onClick={() => setGroup(g)}>{g}</button>)}
      </div>
      <div className="tw"><table>
        <thead><tr>
          <Th k="Player" left onClick={() => click("name")} sorted={sort[0] === "name"} dir={sort[1]} />
          <Th k="Team" left /><Th k="Cls" left /><Th k="Pos" left /><Th k="G" />
          {COLS.map(([k, l, g]) => <Th key={k} k={g || l} label={l} onClick={() => click(k)} sorted={sort[0] === k} dir={sort[1]} />)}
        </tr></thead>
        <tbody>{rows.map((p, i) => (
          <tr key={p.name + p.slug + i}>
            <td className="name sticky">{p.name}{p.no != null && p.no !== "" ? <span className="rk">#{p.no}</span> : null}</td>
            <td className="tl"><TeamLink slug={p.slug} name={p.team} /> <span className="rk" title={p.town || ""}>{p.conf_short || ""}</span></td>
            <td className="tl muted">{p.cls || ""}</td><td className="tl muted">{p.pos || ""}</td><td>{p.g}</td>
            {COLS.map(([k]) => {
              const oc = ONCOURT[k];
              const small = oc && p[k] != null && (p.on_poss ?? 0) < 150;
              return <td key={k} className={small ? "muted" : undefined} title={oc && p.on_poss != null ? `${p.on_poss} possessions with him on the floor` : undefined}>{SIGNED[k] && p[k] != null ? (p[k] > 0 ? "+" : "") + f1(p[k]) : f1(p[k])}</td>;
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
