"use client";
import { DATA_BASE, useData } from "@/lib/data";
import { Loading } from "@/components/ui";

const DESC = {
  "teams.csv": "Ratings inputs per team: record, raw ORtg/DRtg/tempo and four factors (offense and defense)",
  "games.csv": "One row per team-game box score",
  "schedule.csv": "Every game, past and upcoming, with status, scores, TV",
  "players.csv": "Season totals per player",
};

export default function Downloads() {
  const idx = useData("index.json");
  return (
    <>
      <div className="sh"><div className="st">Downloads</div>
        <div className="sd">Bulk CSV files, rebuilt every night. Column headers use the abbreviations in the glossary. Every table on the site also has its own ↓ CSV button that exports exactly what's shown.</div></div>
      <Loading state={idx}>{(d) => {
        const csv = d.files.filter((f) => /^csv\/\d{4}\/d\d\/.+\.csv$/.test(f));
        const bySeason = {};
        csv.forEach((f) => { const [, season, div, name] = f.split("/"); ((bySeason[season] ||= {})[div] ||= []).push(name); });
        return (
          <>
            {Object.keys(bySeason).sort().reverse().map((season) => (
              <div key={season}>
                <div className="h2">{season - 1}–{String(season).slice(2)} season</div>
                <div className="tw"><table>
                  <thead><tr><th className="tl">File</th>{["d1", "d2", "d3"].map((v) => <th key={v} className="tl">{v.toUpperCase()}</th>)}</tr></thead>
                  <tbody>{Object.keys(DESC).map((name) => (
                    <tr key={name}>
                      <td className="tl"><b>{name}</b> <span className="muted">· {DESC[name]}</span></td>
                      {["d1", "d2", "d3"].map((v) => (
                        <td key={v} className="tl">{bySeason[season][v]?.includes(name)
                          ? <a className="tlink" style={{ color: "var(--gold)" }} href={`${DATA_BASE}/csv/${season}/${v}/${name}`} download>↓ {v.toUpperCase()}</a>
                          : <span className="muted">—</span>}</td>
                      ))}
                    </tr>
                  ))}</tbody>
                </table></div>
              </div>
            ))}
            <div className="h2">Glossary</div>
            <a className="tlink" style={{ color: "var(--gold)" }} href={`${DATA_BASE}/csv/glossary.csv`} download>↓ glossary.csv</a>
            <span className="muted"> · definitions for every column abbreviation</span>
            <div className="legend" style={{ marginTop: 14 }}>Last rebuilt {new Date(d.generated_at).toLocaleString("en-US", { timeZone: "America/New_York" })} ET.</div>
          </>
        );
      }}</Loading>
    </>
  );
}
