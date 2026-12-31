"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { tournamentOpen } from "@/lib/calendar.mjs";

const SECTIONS = [["ratings", "Team Ratings", ["ratings", "factors"]], ["conferences", "Conferences", ["conferences", "conf"]], ["players", "Players", ["players"]]];

/** One heading per section; the D1/D2/D3 picker on each page does the segmenting. The last
 *  division you looked at is remembered, so the nav takes you back to it. */
export default function Nav() {
  const path = usePathname() || "/";
  const [div, setDiv] = useState("d1");
  const [dance, setDance] = useState(false);          // by today's date, so not in the static page
  useEffect(() => { setDance(tournamentOpen()); }, [path]);
  useEffect(() => {
    const m = path.match(/^\/(d[123])\//);
    try {
      if (m) { localStorage.setItem("cbb-div", m[1]); setDiv(m[1]); }
      else { const v = localStorage.getItem("cbb-div"); if (v) setDiv(v); }
    } catch (e) { /* storage unavailable */ }
  }, [path]);
  const section = path.match(/^\/d[123]\/(ratings|factors|conferences|conf|players|excitement)/)?.[1];
  return (
    <nav className={`site ${dance ? "five" : ""}`}>
      <Menu label="Games" active={path === "/" || section === "excitement"} path={path}
        items={[["/", "Scoreboard", path === "/"], [`/${div}/excitement/`, "Best Games", section === "excitement"]]} />
      {SECTIONS.map(([k, label, keys]) => (
        <Link key={k} href={`/${div}/${k}/`} className={`tab ${keys.includes(section) ? "active" : ""}`}>{dance && k === "ratings" ? <><span className="wide">Team </span>Ratings</> : label}</Link>
      ))}
      {dance ? <Link href={div === "d2" ? "/tournament/d2/" : "/tournament/"} className={`tab ${path.startsWith("/tournament") ? "active" : ""}`}>Tournament</Link> : null}
    </nav>
  );
}

/** A heading with a menu under it. With a mouse, hovering opens the menu and a click goes to
 *  the first item; a tap or Enter opens the menu, since there's nothing to hover. */
function Menu({ label, items, active, path }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const mouse = useRef(false);
  useEffect(() => { setOpen(false); }, [path]);
  useEffect(() => {
    if (!open) return undefined;
    const out = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", out);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div ref={box} className="navmenu"
      onPointerEnter={(e) => { if (e.pointerType === "mouse") setOpen(true); }}
      onPointerLeave={(e) => { if (e.pointerType === "mouse") setOpen(false); }}
      onBlur={(e) => { if (e.relatedTarget && !box.current?.contains(e.relatedTarget)) setOpen(false); }}>
      <Link href={items[0][0]} className={`tab ${active ? "active" : ""}`} aria-haspopup="true" aria-expanded={open}
        onPointerDown={(e) => { mouse.current = e.pointerType === "mouse"; }}
        onClick={(e) => {
          if (!mouse.current) { e.preventDefault(); setOpen((o) => !o); } else setOpen(false);
          mouse.current = false;
        }}>{label} <span className="car">▾</span></Link>
      {open ? (
        <div className="navdrop">
          {items.map(([href, l, on]) => <Link key={href} href={href} className={on ? "on" : ""} onClick={() => setOpen(false)}>{l}</Link>)}
        </div>
      ) : null}
    </div>
  );
}
