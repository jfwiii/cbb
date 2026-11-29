import ConferenceView from "@/components/ConferenceView";

const DATA_BASE = (process.env.NEXT_PUBLIC_DATA_BASE || "https://jfwiii.github.io/cbb").replace(/\/$/, "");

/** Conference routes come from the published conference lists at deploy time; a new one
 *  falls back to /conference/ (Netlify rewrite) until the next deploy. */
export async function generateStaticParams() {
  const out = [];
  for (const div of ["d1", "d2", "d3"]) {
    try {
      const r = await fetch(`${DATA_BASE}/conferences/${div}.json`);
      const d = await r.json();
      d.conferences.forEach((c) => out.push({ div, slug: c.conf }));
    } catch (e) { /* data not published yet */ }
  }
  return out.length ? out : [{ div: "d1", slug: "_" }];
}
export const dynamicParams = false;

export default function Page({ params }) { return <ConferenceView div={params.div} conf={params.slug} />; }
