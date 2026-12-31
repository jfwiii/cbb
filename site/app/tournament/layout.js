import TournamentGate from "@/components/TournamentGate";

export const metadata = { title: "NCAA Tournament" };
export default function TournamentLayout({ children }) { return <TournamentGate>{children}</TournamentGate>; }
