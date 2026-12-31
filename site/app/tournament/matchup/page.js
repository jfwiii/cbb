"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import MatchupView from "@/components/MatchupView";

function Inner() {
  const q = useSearchParams();
  const stage = q.get("stage");
  return <MatchupView div={q.get("div") === "d2" ? "d2" : "d1"} season={Number(q.get("season")) || null} a={q.get("a")} b={q.get("b")}
    stage={stage == null ? null : Number(stage)} news={q.get("news") !== "0"} />;
}

export default function Page() {
  return <Suspense fallback={null}><Inner /></Suspense>;
}
