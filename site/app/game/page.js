"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import GameView from "@/components/GameView";

function Inner() {
  const id = useSearchParams().get("id");
  if (!id) return <div className="disc">No game given.</div>;
  return <GameView id={id} />;
}

export default function Page() {
  return <Suspense fallback={null}><Inner /></Suspense>;
}
