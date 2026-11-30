"use client";
import { useMemo, useState } from "react";
import { f1, useData } from "@/lib/data";
import { BetaBadge, CsvButton, DivTabs, Loading, TeamLink, Th } from "@/components/ui";
import { confLabel } from "@/components/ConferencesView";

const COLS = [
  ["ppg", "PPG"], ["rpg", "RPG"], ["apg", "APG"], ["min_pct", "Min%"], ["ortg", "ORtg", "Player ORtg"], ["usg", "Usg%"],
  ["efg", "eFG%"], ["ts", "TS%"], ["orb_pct", "ORB%"], ["drb_pct", "DRB%"], ["ast_pct", "AST%", "Player AST%"],
  ["tov_pct", "TOV%", "Player TOV%"], ["blk_pct", "BLK%"], ["stl_pct", "STL%"], ["tp_pct", "3P%", "3P% · 2P% · FT%"], ["tpar", "3PAr"], ["ft_pct", "FT%", "3P% · 2P% · FT%"],
  ["rim_pct", "Rim%"], ["rim_share", "Rim share"], ["mid_pct", "Mid%"], ["fd40", "FD/40"], ["onoff", "On−Off"],
];
const CLASSES = ["Fr", "So", "Jr", "Sr", "Gr"];

export default function PlayersView({ div }) {
  const state = useData(`players/${div}.json`);
  return (
    <>
      <div className="sh"><div className="st">{div.toUpperCase()} Players<BetaBadge /></div>
        <div className="sd">Minimum 40% of team minutes for inclusion.</div></div>
      <Loading state={state}>{(d) => <Board div={div} d={d} />}</Loading>
    </>
  );
}

function Board({ div, d }) {
  const [sort, setSort] = useState(["ppg", -1]);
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
        <CsvButton filename={`${div}-players.csv`} header={["Player", "Team", "Conf", "Cls", "Pos", "G", ...COLS.map(([, l]) => l)]}
          rows={() => rows.map((p) => [p.name, p.team, p.conf, p.cls, p.pos, p.g, ...COLS.map(([k]) => p[k])])} />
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
            {COLS.map(([k]) => <td key={k} title={k === "onoff" && p.on_poss != null ? `${p.on_poss} possessions on the floor` : undefined}>{k === "onoff" && p[k] != null ? (p[k] > 0 ? "+" : "") + f1(p[k]) : f1(p[k])}</td>)}
          </tr>))}
        </tbody>
      </table></div>
    </>
  );
}
