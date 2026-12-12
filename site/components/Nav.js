"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const SECTIONS = [["ratings", "Ratings"], ["factors", "Four Factors"], ["conferences", "Conferences"], ["players", "Players"], ["excitement", "Best Games"]];

/** One heading per section; the D1/D2/D3 picker on each page does the segmenting. The last
 *  division you looked at is remembered, so the nav takes you back to it. */
export default function Nav() {
  const path = usePathname() || "/";
  const [div, setDiv] = useState("d1");
  useEffect(() => {
    const m = path.match(/^\/(d[123])\//);
    try {
      if (m) { localStorage.setItem("cbb-div", m[1]); setDiv(m[1]); }
      else { const v = localStorage.getItem("cbb-div"); if (v) setDiv(v); }
    } catch (e) { /* storage unavailable */ }
  }, [path]);
  const section = path.match(/^\/d[123]\/(ratings|factors|conferences|conf|players|excitement)/)?.[1];
  const active = (k) => section === k || (k === "conferences" && section === "conf");
  return (
    <nav className="site">
      <Link href="/" className={`tab ${path === "/" ? "active" : ""}`}>Today's Games</Link>
      {SECTIONS.map(([k, label]) => (
        <Link key={k} href={`/${div}/${k}/`} className={`tab ${active(k) ? "active" : ""}`}>{label}</Link>
      ))}
    </nav>
  );
}
