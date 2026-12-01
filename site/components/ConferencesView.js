"use client";
import Link from "next/link";
import { pct0, signed, useData } from "@/lib/data";
import { BetaBadge, CsvButton, DivTabs, Loading, TeamLink, Th } from "@/components/ui";

export const confLabel = (c) => (c || "").toUpperCase().replace(/-/g, " ");

export default function ConferencesView({ div }) {
  const state = useData(`conferences/${div}.json`);
  return (
    <>
      <div className="sh"><div className="st">{div.toUpperCase()} Conferences<BetaBadge /></div>
        <div className="sd">Conferences ranked by their members' average margin (AdjEM). Favorite = highest regular-season title odds from 10,000 simulations of the remaining conference schedule.</div></div>
      <Loading state={state}>{(d) => (
        <>
          <div className="tbl-ctrl"><DivTabs div={div} base="conferences" /><span className="spacer" />
            <CsvButton filename={`${div}-conferences.csv`} header={["Rk", "Conference", "Teams", "Avg AdjEM", "Best", "Worst", "Favorite", "Title %"]}
              rows={() => d.conferences.map((c) => [c.rk, c.name || confLabel(c.conf), c.teams, c.avg_em, c.best.name, c.worst.name, (c.favorites || [c.favorite]).map((f) => f.name).join(" / "), c.favorite.title])} />
          </div>
          {d.regions ? <Regions d={d} div={div} /> : null}
          <div className="tw"><table>
            <thead><tr><Th k="Rk" /><Th k="Conference" left /><Th k="Teams" /><Th k="AdjEM" label="Avg Margin" /><Th k="Best" left /><Th k="Worst" left /><Th k="Favorite" left title="Highest regular-season title odds" /><Th k="Title %" /></tr></thead>
            <tbody>{d.conferences.map((c) => (
              <tr key={c.conf}>
                <td className="rkcell">{c.rk}</td>
                <td className="name" title={c.name}><Link href={`/${div}/conf/${c.conf}/`} className="tlink">{c.mid || c.name || confLabel(c.conf)}</Link>{c.short && c.short !== (c.mid || c.name) ? <span className="town">{c.short}</span> : null}</td>
                <td>{c.teams}</td>
                <td>{signed(c.avg_em)}</td>
                <td className="tl"><TeamLink slug={c.best.slug} name={c.best.name} /> <span className="rk">{signed(c.best.em)}</span></td>
                <td className="tl"><TeamLink slug={c.worst.slug} name={c.worst.name} /> <span className="rk">{signed(c.worst.em)}</span></td>
                <td className="tl" title={c.favorites?.length > 1 ? "Co-favorites: title odds within simulation noise of each other" : undefined}>{(c.favorites || [c.favorite]).map((f, i) => <span key={f.slug}>{i ? " / " : ""}<TeamLink slug={f.slug} name={f.name} /></span>)}</td>
                <td>{(c.favorites || [c.favorite]).map((f) => pct0(f.title)).join(" / ")}</td>
              </tr>))}
            </tbody>
          </table></div>
        </>
      )}</Loading>
    </>
  );
}


function Regions({ d, div }) {
  return (
    <div className="panel" style={{ marginBottom: 16 }}>
      <h3>Region strength <span className="lbl">NCAA tournament regions, {d.region_bids} bids each · ranked by the average margin of each region's top {d.region_bids} teams</span></h3>
      <div className="tw" style={{ border: "none" }}><table>
        <thead><tr><Th k="Rk" /><Th k="Region" left /><Th k="Teams" /><Th k="Top" label={`Top-${d.region_bids} avg`} title={`Average margin of the region's ${d.region_bids} best teams`} /><Th k="AdjEM" label="Avg Margin" /><Th k="Top 50" title={`Teams ranked in the ${div.toUpperCase()} top 50`} /><Th k="Best" left /><Th k="8th" label={`${d.region_bids}th best`} left title={`The region's ${d.region_bids}th-best team by rating: the line for its last bid`} /><Th k="Conferences" left title="Conference average margin" /></tr></thead>
        <tbody>{d.regions.map((r) => (
          <tr key={r.region}>
            <td className="rkcell">{r.rk}</td>
            <td className="name">{r.region}</td>
            <td>{r.teams}</td>
            <td>{signed(r.top8_em)}</td>
            <td>{signed(r.avg_em)}</td>
            <td>{r.top50}</td>
            <td className="tl"><TeamLink slug={r.best.slug} name={r.best.name} /> <span className="rk">#{r.best.rk}</span></td>
            <td className="tl">{r.last_in ? <><TeamLink slug={r.last_in.slug} name={r.last_in.name} /> <span className="rk">#{r.last_in.rk} · {signed(r.last_in.em)}</span></> : "—"}</td>
            <td className="tl">{r.conferences.map((c, i) => <span key={c.conf}>{i ? " · " : ""}<Link href={`/${div}/conf/${c.conf}/`} className="tlink">{c.short || confLabel(c.conf)}</Link> <span className="rk">{signed(c.avg_em)}</span></span>)}</td>
          </tr>))}
        </tbody>
      </table></div>
      <div className="legend">Independents aren't assigned to a region here.</div>
    </div>
  );
}

