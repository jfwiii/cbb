"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { pagesOpen } from "@/lib/calendar.mjs";

/** Closes the tournament pages, old links included, from October 1 until January 1. */
export default function TournamentGate({ children }) {
  const [open, setOpen] = useState(true);
  useEffect(() => { setOpen(pagesOpen()); }, []);
  if (open) return children;
  return (
    <div className="sh">
      <div className="st">NCAA Tournament</div>
      <div className="sd">The tournament section returns January 1. Until then, see <Link className="tlink" href="/">today&apos;s games</Link>.</div>
    </div>
  );
}
