"use client";
import Link from "next/link";
import { useState } from "react";
import { f1, pct0, signed, useData } from "@/lib/data";
import { CsvButton, Loading, Stat, TeamLink, Th } from "@/components/ui";
import { confLabel } from "@/components/ConferencesView";

export default function ConferenceView({ div, conf }) {
  const state = useData(`conf/${div}/${conf}.json`);
  const [tab, setTab] = useState("Standings");
  return (
    <Loading state={state}>{(d) => (
      <>
        <div className="sh">
          <div className="lbl"><Link href={`/${div}/conferences/`} className="tlink">{div.toUpperCase()} conferences</Link></div>
          <div className="st">{d.name || confLabel(d.conf)}{d.short && d.short !== d.name ? <span className="town" style={{ fontSize: 13 }}>{d.short}</span> : null}</div>
          <div className="sd">Average margin {signed(d.avg_em)}. Projections and title odds from {d.sims.toLocaleString()} simulations of the {d.remaining_games} remaining conference games; ties share the title.</div>
        </div>
        <div className="fbtns" style={{ marginBottom: 14 }}>
          {["Standings", "Conference four factors"].map((t) => <button key={t} className={`fb ${tab === t ? "on" : ""}`} onClick={() => setTab(t)}>{t}</button>)}
        </div>
        {tab === "Standings" ? <Standings d={d} /> : <ConfFactors d={d} />}
      </>
    )}</Loading>
  );
}

function Standings({ d }) {
  const csv = () => d.standings.map((s) => [s.name, `${s.cw}-${s.cl}`, `${s.w}-${s.l}`, s.rk, s.em, s.proj_w, s.proj_l, s.title]);
  return (
    <>
      <div className="tbl-ctrl"><span className="spacer" /><CsvButton filename={`${d.div}-${d.conf}-standings.csv`} header={["Team", "Conf", "Overall", "Rk", "AdjEM", "Proj W", "Proj L", "Title %"]} rows={csv} /></div>
      <div className="tw"><table>
        <thead><tr><Th k="Team" left /><Th k="Conf" label="Conf W-L" /><Th k="W · L" label="Overall" /><Th k="Rk" /><Th k="AdjEM" label="Margin" /><Th k="AdjO" label="Off" /><Th k="AdjD" label="Def" /><Th k="Proj" label="Proj conf" title="Projected final conference record" /><Th k="Title %" title="Regular-season title odds (ties share)" /></tr></thead>
        <tbody>{d.standings.map((s) => (
          <tr key={s.slug}>
            <td className="name"><TeamLink slug={s.slug} name={s.name} />{s.town ? <span className="town">{s.town}</span> : null}</td>
            <td>{s.cw}-{s.cl}</td><td>{s.w}-{s.l}</td>
            <td className="muted">{s.rk ?? "—"}</td><td>{signed(s.em)}</td><td>{f1(s.o)}</td><td>{f1(s.d)}</td>
            <td>{f1(s.proj_w)}-{f1(s.proj_l)}</td>
            <td style={{ color: s.title >= 0.25 ? "var(--gold)" : undefined }}>{s.title >= 0.001 ? pct0(s.title) : "<1%"}</td>
          </tr>))}
        </tbody>
      </table></div>
    </>
  );
}

function ConfFactors({ d }) {
  const rows = d.standings.filter((s) => s.conf_factors);
  if (!rows.length) return <div className="disc">No conference games played yet.</div>;
  const K = [["eff", "Eff"], ["efg", "eFG%"], ["tov", "TOV%"], ["orb", "ORB%"], ["ftr", "FTr"]];
  return (
    <div className="tw"><table className="ff wraph">
      <thead>
        <tr><th className="tl grp-hd" colSpan={2}></th><th colSpan={5} className="grp-hd grp-off">Offense (conference games)</th><th colSpan={5} className="grp-hd grp-def gsep">Defense (conference games)</th></tr>
        <tr><Th k="Team" left /><Th k="G" />{K.map(([k, l]) => <Th key={"o" + k} k={l} label={<Stat s={l} />} />)}{K.map(([k, l], i) => <Th key={"d" + k} k={l} label={<Stat s={l} pre="Opp " />} cls={i === 0 ? "gsep" : ""} />)}</tr>
      </thead>
      <tbody>{rows.map((s) => (
        <tr key={s.slug}>
          <td className="name"><TeamLink slug={s.slug} name={s.name} /></td><td>{s.conf_factors.g}</td>
          {K.map(([k]) => <td key={"o" + k} className={k === "eff" ? "eff" : ""}>{f1(s.conf_factors.off[k])}</td>)}
          {K.map(([k], i) => <td key={"d" + k} className={`${k === "eff" ? "eff" : ""} ${i === 0 ? "gsep" : ""}`}>{f1(s.conf_factors.def[k])}</td>)}
        </tr>))}
      </tbody>
    </table></div>
  );
}
