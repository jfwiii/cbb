"use client";
import { useEffect, useMemo, useState } from "react";

const EMPTY = { region: "", confs: [], q: "" };
// Ratings and Four Factors are separate routes, so the choice lives outside the components:
// it carries over between the two views and clears when the division changes.
let saved = { div: null, ...EMPTY };

/** Region, conference and team-name filters shared by Ratings and Four Factors. */
export function useTeamFilters(div) {
  const [f, setF] = useState(() => (saved.div === div ? saved : { div, ...EMPTY }));
  const cur = f.div === div ? f : { div, ...EMPTY };
  useEffect(() => { if (saved.div !== div) saved = { div, ...EMPTY }; }, [div]);
  const set = (patch) => { saved = { ...cur, ...patch }; setF(saved); };
  const { region, confs, q } = cur;
  const needle = q.trim().toLowerCase();
  const match = (t) => (!confs.length || confs.includes(t.conf)) && (!region || t.region === region) &&
    (!needle || t.name.toLowerCase().includes(needle));
  return { region, confs, q, set, match, key: `${div}|${region}|${confs.join()}|${needle}` };
}

export function TeamSearch({ f }) {
  return <input className="tsearch" placeholder="Search teams" value={f.q} onChange={(e) => f.set({ q: e.target.value })} />;
}

export function TeamFilterButtons({ teams, f }) {
  const regions = useMemo(() => [...new Set(teams.map((t) => t.region).filter(Boolean))].sort(), [teams]);
  const confs = useMemo(() => {
    const m = new Map(teams.filter((t) => t.conf && (!f.region || t.region === f.region))
      .map((t) => [t.conf, { short: t.conf_short || t.conf.toUpperCase(), name: t.conf_name }]));
    return [...m.entries()].sort((a, b) => a[1].short.localeCompare(b[1].short));
  }, [teams, f.region]);
  const toggle = (c) => f.set({ confs: f.confs.includes(c) ? f.confs.filter((x) => x !== c) : [...f.confs, c] });
  return (
    <>
      {regions.length ? (
        <div className="fbtns" style={{ marginBottom: 8 }}>
          <span className="lbl" style={{ alignSelf: "center", marginRight: 4 }} title="NCAA tournament regions (D2 regions are made of whole conferences)">Region</span>
          {["", ...regions].map((r) => <button key={r || "all"} className={`fb ${f.region === r ? "on" : ""}`} onClick={() => f.set({ region: r, confs: [] })}>{r || "All"}</button>)}
        </div>
      ) : null}
      <div className="fbtns" style={{ marginBottom: 12 }}>
        {confs.map(([c, n]) => <button key={c} className={`fb ${f.confs.includes(c) ? "on" : ""}`} title={n.name || ""} onClick={() => toggle(c)}>{n.short}</button>)}
        {f.confs.length ? <button className="fb" onClick={() => f.set({ confs: [] })}>Clear</button> : null}
      </div>
    </>
  );
}
