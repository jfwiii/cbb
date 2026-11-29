import ConferencesView from "@/components/ConferencesView";
export function generateStaticParams() { return [{ div: "d1" }, { div: "d2" }, { div: "d3" }]; }
export default function Page({ params }) { return <ConferencesView div={params.div} />; }
