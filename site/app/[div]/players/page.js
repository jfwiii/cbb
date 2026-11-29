import PlayersView from "@/components/PlayersView";
export function generateStaticParams() { return [{ div: "d1" }, { div: "d2" }, { div: "d3" }]; }
export default function Page({ params }) { return <PlayersView div={params.div} />; }
