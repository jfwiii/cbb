"use client";
import { useEffect, useState } from "react";

/** One Methodology entry. Desktop shows everything; on a phone the details open with a tap, and a
 *  link to the entry opens it. */
export default function MethodCard({ id, title, lead, children }) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!id) return undefined;
    const go = () => { if (window.location.hash === `#${id}`) { setOpen(true); document.getElementById(id)?.scrollIntoView(); } };
    go();
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, [id]);
  return (
    <div id={id} className={`panel mcard mfold ${open ? "open" : ""}`}>
      <div className="mtop"><h3>{title}</h3><p className="mlead">{lead}</p>
        <button type="button" className="mmore" aria-expanded={open} aria-label={`${title}: details`} onClick={() => setOpen((o) => !o)}>{open ? "−" : "+"}</button></div>
      <div className="mbody">{children}</div>
    </div>
  );
}
