"use client";
import { useMemo, useState } from "react";
import { f1, pctColor, SHADE, useData } from "@/lib/data";
import { CsvButton, DivTabs, Loading, Stat, TeamLink, Th, ViewToggle } from "@/components/ui";
import { TeamFilterButtons, TeamSearch, useTeamFilters } from "@/components/TeamFilters";

export const FACTORS = [["efg", "eFG%"], ["tov", "TOV%"], ["orb", "ORB%"], ["ftr", "FTr"]];
const SPLITS = [["season", "Season"], ["last10", "Last 10"], ["conference", "Conference"]];

export default function FactorsView({ div }) {
  const state = useData(`factors/${div}.json`);
  return (
    <>
      <div className="sh">
        <div className="st">{div.toUpperCase()} Four Factors</div>
        <div className="sd">
          Shooting, turnovers, offensive rebounding and free throws, on offense and (as opponent values) on defense.
          Cells are shaded by percentile within the division, colored by what's good (a low turnover % shades orange);
          hover for the rank. Adjusted values remove opponent and venue; splits use in-division games.
        </div>
      </div>
      <Loading state={state}>{(data) => <Table div={div} data={data} />}</Loading>
    </>
  );
}

function Table({ div, data }) {
  const [split, setSplit] = useState("season");
  const [adj, setAdj] = useState(true);
  const [sort, setSort] = useState(["off.eff", -1]);
  const tf = useTeamFilters(div);
  const useAdj = adj && split === "season";
  const cellOf = (t, side, f) => (useAdj ? t.adjusted[side][f] : t[split][side][f]) || [null, null, null];
  const cols = [["eff", "Eff"], ...FACTORS];

  const rows = useMemo(() => {
    const [k, dir] = sort;
    const r = data.teams.filter((t) => t[split].g > 0 && tf.match(t));
    const get = (t) => {
      if (k === "name") return t.name;
      const [side, f] = k.split(".");
      return cellOf(t, side, f)[2]; // sort by percentile (good direction)
    };
    return [...r].sort((a, b) => {
      const va = get(a), vb = get(b);
      if (va == null) return 1;
      if (vb == null) return -1;
      return (typeof va === "string" ? va.localeCompare(vb) : va - vb) * dir;
    });
  }, [data, split, useAdj, sort, tf.key]);

  const click = (k) => setSort(([sk, sd]) => (sk === k ? [k, -sd] : [k, k === "name" ? 1 : -1]));
  const csv = () => rows.map((t) => [t.name, t.conf, t[split].g,
    ...["off", "def"].flatMap((s) => cols.map(([f]) => cellOf(t, s, f)[0]))]);
  const effLabel = (side) => (useAdj ? (side === "off" ? "AdjO" : "AdjD") : (side === "off" ? "ORtg" : "DRtg"));
  const cellCls = (side, f, i) => `${f === "eff" ? "eff" : ""} ${side === "def" && i === 0 ? "gsep" : ""}`;
  const head = (side) => cols.map(([f, label], i) => (
    <Th key={side + f} k={f === "eff" ? (side === "off" ? "AdjO" : "AdjD") : label}
        label={f === "eff" ? effLabel(side) : <Stat s={label} pre={side === "def" ? "Opp " : ""} />}
        cls={cellCls(side, f, i)}
        onClick={() => click(`${side}.${f}`)} sorted={sort[0] === `${side}.${f}`} dir={sort[1]} />
  ));

  return (
    <>
      <div className="tbl-ctrl">
        <DivTabs div={div} base="factors" />
        <ViewToggle div={div} view="factors" />
        <div className="fbtns">
          {SPLITS.map(([k, l]) => <button key={k} className={`fb ${split === k ? "on" : ""}`} onClick={() => setSplit(k)}>{l}</button>)}
        </div>
        <div className="fbtns">
          <button className={`fb ${useAdj ? "on" : ""}`} disabled={split !== "season"} onClick={() => setAdj(true)}
                  title={split !== "season" ? "Adjusted values are season-only for now" : ""}>Adjusted</button>
          <button className={`fb ${!useAdj ? "on" : ""}`} onClick={() => setAdj(false)}>Raw</button>
        </div>
        <TeamSearch f={tf} />
        <span className="spacer" />
        <CsvButton filename={`${div}-four-factors-${split}${useAdj ? "-adj" : ""}.csv`}
          header={["Team", "Conf", "G", ...["Off", "Def"].flatMap((s) => cols.map(([, l]) => `${s} ${l}`))]} rows={csv} />
      </div>
      <TeamFilterButtons teams={data.teams} f={tf} />
      <div className="tw">
        <table className="ff wraph">
          <thead>
            <tr>
              <th className="tl grp-hd" colSpan={3}></th>
              <th colSpan={5} className="grp-hd grp-off">Offense</th>
              <th colSpan={5} className="grp-hd grp-def gsep">Defense (opponents)</th>
            </tr>
            <tr>
              <Th k="Team" left onClick={() => click("name")} sorted={sort[0] === "name"} dir={sort[1]} />
              <Th k="Conf" left />
              <Th k="G" />
              {head("off")}
              {head("def")}
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id}>
                <td className="name sticky"><TeamLink slug={t.slug} name={t.name} /></td>
                <td className="tl conf">{t.conf_short || (t.conf ? t.conf.toUpperCase() : "—")}</td>
                <td>{t[split].g}</td>
                {["off", "def"].flatMap((side) => cols.map(([f], i) => {
                  const [v, rk, p] = cellOf(t, side, f);
                  return (
                    <td key={side + f} className={cellCls(side, f, i)}
                        style={{ backgroundColor: p != null ? pctColor(p, SHADE) : undefined }}
                        title={rk ? `Rank ${rk} · ${Math.round(p)}th percentile` : undefined}>
                      {f1(v)}
                    </td>
                  );
                }))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="legend">
        Opponent columns are shaded by what's good for the defense (a low opponent effective FG% is orange).
      </div>
    </>
  );
}
