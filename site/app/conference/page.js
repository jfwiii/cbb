"use client";
import { Suspense } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import ConferenceView from "@/components/ConferenceView";

/** Fallback for conferences without a prebuilt page: /conference/?div=d2&c=gac, or
 *  /d2/conf/gac/ rewritten here by Netlify. */
function Inner() {
  const q = useSearchParams();
  const m = (usePathname() || "").match(/^\/(d[123])\/conf\/([^/]+)\/?$/);
  const div = q.get("div") || (m && m[1]);
  const conf = q.get("c") || (m && m[2]);
  if (!div || !conf) return <div className="disc">No conference given.</div>;
  return <ConferenceView div={div} conf={conf} />;
}
export default function Page() { return <Suspense fallback={null}><Inner /></Suspense>; }
