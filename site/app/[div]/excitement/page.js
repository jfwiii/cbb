import ExcitementView from "@/components/ExcitementView";
export function generateStaticParams() { return [{ div: "d1" }, { div: "d2" }, { div: "d3" }]; }
export default function Page({ params }) { return <ExcitementView div={params.div} />; }
