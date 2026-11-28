"use client";
import { useMemo, useState } from "react";
import { f1, pctColor, SHADE } from "@/lib/data";
import { CsvButton, Th } from "@/components/ui";

const ADV = [
  ["min_pct", "Min%"], ["ortg", "ORtg", "Player ORtg"], ["usg", "Usg%"], ["shots", "%Shots"], ["floor", "Floor%"],
  ["efg", "eFG%"], ["ts", "TS%"], ["orb_pct", "ORB%"], ["drb_pct", "DRB%"], ["ast_pct", "AST%", "Player AST%"],
  ["tov_pct", "TOV%", "Player TOV%"], ["blk_pct", "BLK%"], ["stl_pct", "STL%"], ["fc40", "FC/40"], ["ftr", "FTr"],
  ["ft_pct", "FT%", "3P% · 2P% · FT%"], ["twop_pct", "2P%", "3P% · 2P% · FT%"], ["tp_pct", "3P%", "3P% · 2P% · FT%"], ["tpar", "3PAr"],
];
const BOX = [["pts", "PTS"], ["oreb", "OREB"], ["dreb", "DREB"], ["ast", "AST"], ["stl", "STL"], ["blk", "BLK"], ["tov", "TOV"], ["pf", "PF"],
  ["fgm", "FGM"], ["fga", "FGA"], ["tpm", "3PM"], ["tpa", "3PA"], ["ftm", "FTM"], ["fta", "FTA"]];
const VIEWS = ["Advanced", "Per 40", "Per game", "Totals"];

/** Minutes-weighted least-squares line through (x, y) points: [slope, intercept]. */
function fitLine(pts) {
  const sw = pts.reduce((a, p) => a + p.w, 0);
  if (pts.length < 3 || !sw) return null;
  const mx = pts.reduce((a, p) => a + p.w * p.x, 0) / sw, my = pts.reduce((a, p) => a + p.w * p.y, 0) / sw;
  const sxx = pts.reduce((a, p) => a + p.w * (p.x - mx) ** 2, 0);
  const sxy = pts.reduce((a, p) => a + p.w * (p.x - mx) * (p.y - my), 0);
  if (!sxx) return null;
  const b = sxy / sxx;
  return [b, my - b * mx];
}

function Scatter({ players, usageRef, div }) {
  const pts = players.filter((p) => p.ortg[0] != null && p.min_pct[0] >= 10)
    .map((p) => ({ name: p.name, x: p.usg[0], y: p.ortg[0], w: p.min || 0, m: p.min_pct[0] }));
  if (pts.length < 3) return null;
  const W = 1000, H = 300, L = 46, R = 16, T = 16, B = 34;
  const x0 = Math.min(8, ...pts.map((p) => p.x)) - 1, x1 = Math.max(32, ...pts.map((p) => p.x)) + 1;
  const y0 = Math.min(80, ...pts.map((p) => p.y)) - 4, y1 = Math.max(130, ...pts.map((p) => p.y)) + 4;
  const X = (v) => L + ((v - x0) / (x1 - x0)) * (W - L - R);
  const Y = (v) => H - B - ((v - y0) / (y1 - y0)) * (H - T - B);
  const team = fitLine(pts);
  const line = ([b, a], props) => (
    <line x1={X(x0)} y1={Y(a + b * x0)} x2={X(x1)} y2={Y(a + b * x1)} clipPath="url(#plot)" {...props} />
  );
  const xt = []; for (let v = Math.ceil(x0 / 5) * 5; v <= x1; v += 5) xt.push(v);
  const yt = []; for (let v = Math.ceil(y0 / 10) * 10; v <= y1; v += 10) yt.push(v);
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Usage vs. efficiency <span className="lbl">ORtg against Usg% · dot size = Min% · players with 10%+ of minutes</span></h3>
      <svg width="100%" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Player ORtg against usage">
        <defs><clipPath id="plot"><rect x={L} y={T} width={W - L - R} height={H - T - B} /></clipPath></defs>
        {yt.map((v) => <g key={"y" + v}><line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} stroke="#22324a" />
          <text x={L - 8} y={Y(v) + 4} textAnchor="end" fill="var(--t3)" fontSize="12" fontFamily="DM Mono">{v}</text></g>)}
        {xt.map((v) => <text key={"x" + v} x={X(v)} y={H - B + 18} textAnchor="middle" fill="var(--t3)" fontSize="12" fontFamily="DM Mono">{v}%</text>)}
        <text x={W - R} y={H - 4} textAnchor="end" fill="var(--t3)" fontSize="12" fontFamily="DM Mono">Usg% →</text>
        <text x={L} y={T - 4} fill="var(--t3)" fontSize="12" fontFamily="DM Mono">ORtg ↑</text>
        {usageRef ? line([usageRef.slope, usageRef.intercept], { stroke: "var(--t2)", strokeDasharray: "6 5", strokeWidth: 1.5 }) : null}
        {team ? line(team, { stroke: "var(--gold)", strokeWidth: 2, opacity: 0.85 }) : null}
        {pts.map((p) => (
          <g key={p.name}>
            <circle cx={X(p.x)} cy={Y(p.y)} r={4 + p.m / 9} fill="var(--gold)" fillOpacity=".3" stroke="var(--gold)" />
            <text x={X(p.x) + 8 + p.m / 9} y={Y(p.y) + 4} fill="var(--t1)" fontSize="13" fontFamily="Outfit">{p.name.split(" ").slice(-1)[0]}</text>
          </g>
        ))}
      </svg>
      <div className="legend">
        <span style={{ color: "var(--gold)" }}>━</span> team trend (minutes-weighted) ·{" "}
        <span style={{ color: "var(--t2)" }}>╍</span> typical {div.toUpperCase()} player at each usage level
        {usageRef ? ` (${usageRef.n} players with 40%+ of minutes)` : ""}. Above the dashed line = more efficient than typical for that load.
      </div>
    </div>
  );
}

export default function PlayerTable({ players, team, usageRef }) {
  const [view, setView] = useState("Advanced");
  const [sort, setSort] = useState(["min_pct", -1]);
  const [showBench, setBench] = useState(false);
  const val = (p, k) => {
    if (view === "Advanced") return Array.isArray(p[k]) ? p[k][0] : p[k];
    const v = p[k];
    if (view === "Totals") return v;
    if (view === "Per game") return p.g ? v / p.g : null;
    return p.min ? (v * 40) / p.min : null;
  };
  const cols = view === "Advanced" ? ADV : BOX;
  const sorted = useMemo(() => {
    const [k, dir] = sort;
    return [...players].sort((a, b) => {
      const va = k === "name" ? a.name : val(a, k), vb = k === "name" ? b.name : val(b, k);
      if (va == null) return 1; if (vb == null) return -1;
      return (typeof va === "string" ? va.localeCompare(vb) : va - vb) * dir;
    });
  }, [players, sort, view]);
  const rotation = sorted.filter((p) => p.min_pct[0] >= 10), bench = sorted.filter((p) => p.min_pct[0] < 10);
  const click = (k) => setSort(([sk, sd]) => (sk === k ? [k, -sd] : [k, -1]));
  const csv = () => sorted.map((p) => [p.name, p.cls, p.pos, p.g, ...cols.map(([k]) => val(p, k))]);
  const digits = view === "Totals" ? 0 : 1;
  const Row = ({ p }) => (
    <tr>
      <td className="name sticky">{p.name}{p.no ? <span className="rk">#{p.no}</span> : null}</td>
      <td className="tl muted">{p.cls || ""}</td>
      <td className="tl muted">{p.pos || ""}</td>
      <td>{p.g}</td>
      {cols.map(([k]) => {
        const v = val(p, k);
        const pc = view === "Advanced" && Array.isArray(p[k]) ? p[k][1] : null;
        return <td key={k} style={{ background: pc != null ? pctColor(pc, SHADE) : undefined }} title={pc != null ? `${Math.round(pc)}th pct among qualified ${team.div.toUpperCase()} players` : undefined}>{v == null ? "—" : Number(v).toFixed(digits)}</td>;
      })}
    </tr>
  );
  return (
    <>
      {view === "Advanced" ? <Scatter players={players} usageRef={usageRef} div={team.div} /> : null}
      <div className="tbl-ctrl">
        <div className="fbtns">{VIEWS.map((v) => <button key={v} className={`fb ${view === v ? "on" : ""}`} onClick={() => { setView(v); setSort([v === "Advanced" ? "min_pct" : "pts", -1]); }}>{v}</button>)}</div>
        <span className="lbl">Shading: percentile among {team.div.toUpperCase()} players with ≥40% of minutes</span>
        <span className="spacer" />
        <CsvButton filename={`${team.slug}-players-${view.toLowerCase().replace(/ /g, "")}.csv`} header={["Player", "Cls", "Pos", "G", ...cols.map(([, l]) => l)]} rows={csv} />
      </div>
      <div className="tw"><table>
        <thead><tr>
          <Th k="Player" left onClick={() => click("name")} sorted={sort[0] === "name"} dir={sort[1]} />
          <Th k="Cls" left /><Th k="Pos" left /><Th k="G" />
          {cols.map(([k, l, gk]) => <Th key={k} k={gk || l} label={l} onClick={() => click(k)} sorted={sort[0] === k} dir={sort[1]} />)}
        </tr></thead>
        <tbody>
          {rotation.map((p) => <Row key={p.name} p={p} />)}
          {bench.length ? (
            <tr onClick={() => setBench(!showBench)} style={{ cursor: "pointer" }}>
              <td className="tl muted" colSpan={4 + cols.length}>{showBench ? "▼" : "▶"} Bench: {bench.length} players under 10% of minutes</td>
            </tr>
          ) : null}
          {showBench && bench.map((p) => <Row key={p.name} p={p} />)}
        </tbody>
      </table></div>
    </>
  );
}
