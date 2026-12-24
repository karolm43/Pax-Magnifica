import type { LawInPlay, PlayerData } from "@/entities/data/types";
import { LawCard } from "./LawCard";

/** The laws in play as cards; the place that shows them gives the grid. */
export function LawList({ laws, playerData, className }: { laws: LawInPlay[]; playerData: PlayerData[]; className: string }) {
  return (
    <div className={className}>
      {laws.map((law, index) => (
        <LawCard key={`${law.id}-${index}`} law={law} playerData={playerData} />
      ))}
    </div>
  );
}