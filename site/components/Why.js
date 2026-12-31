"use client";
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

const useLayout = typeof window === "undefined" ? useEffect : useLayoutEffect;

/** A number (or label) with a short note behind it: hover with a mouse, tap on a phone, or Enter.
 *  lines: the note's sentences; with none, it's just the content. */
export default function Why({ title, lines, children }) {
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState(null);
  const btn = useRef(null), box = useRef(null), mouse = useRef(false), id = useId();
  useLayout(() => {
    if (!open || !btn.current || !box.current) return;
    const r = btn.current.getBoundingClientRect(), b = box.current.getBoundingClientRect(), W = document.documentElement.clientWidth;
    const below = r.bottom + 6 + b.height <= window.innerHeight || r.top < b.height + 6;
    setAt({ left: Math.max(8, Math.min(W - b.width - 8, r.left + r.width / 2 - b.width / 2)), top: below ? r.bottom + 6 : r.top - b.height - 6 });
  }, [open]);
  useEffect(() => {
    if (!open) { setAt(null); return undefined; }
    const out = (e) => { if (!btn.current?.contains(e.target) && !box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") setOpen(false); };
    const shut = () => setOpen(false);
    document.addEventListener("pointerdown", out);
    document.addEventListener("keydown", esc);
    window.addEventListener("scroll", shut, { passive: true, capture: true });
    window.addEventListener("resize", shut);
    return () => {
      document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc);
      window.removeEventListener("scroll", shut, { capture: true }); window.removeEventListener("resize", shut);
    };
  }, [open]);
  if (!lines?.length) return children;
  return (
    <>
      <button ref={btn} type="button" className="why" aria-expanded={open} aria-describedby={open ? id : undefined}
        aria-label={typeof children === "string" || typeof children === "number" ? `${title} ${children}: why` : undefined}
        onPointerEnter={(e) => { if (e.pointerType === "mouse") { mouse.current = true; setOpen(true); } }}
        onPointerLeave={(e) => { if (e.pointerType === "mouse") { mouse.current = false; setOpen(false); } }}
        onBlur={() => setOpen(false)}
        onClick={() => { if (!mouse.current) setOpen((o) => !o); }}>{children}</button>
      {open ? createPortal(
        <div ref={box} id={id} role="tooltip" className="whybox" style={at || { left: 0, top: 0, visibility: "hidden" }}>
          <b>{title}</b>{lines.map((l) => <p key={l}>{l}</p>)}
        </div>, document.body) : null}
    </>
  );
}
