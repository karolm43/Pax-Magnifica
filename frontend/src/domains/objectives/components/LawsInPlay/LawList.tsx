import type { CSSProperties } from "react";
import type { LawInPlay, PlayerData } from "@/entities/data/types";
import { LawCard } from "./LawCard";

type Props = {
  laws: LawInPlay[];
  playerData: PlayerData[];
  className: string;
  /** For a place that counts its columns: `--law-columns`, and `data-lines` when every law has its own line. */
  columns?: number;
};

/** The laws in play as cards; the place that shows them gives the grid. */
export function LawList({ laws, playerData, className, columns }: Props) {
  return (
    <div className={className} data-lines={columns === 1 || undefined} style={{ "--law-columns": columns } as CSSProperties}>
      {laws.map((law, index) => (
        <LawCard key={`${law.id}-${index}`} law={law} playerData={playerData} />
      ))}
    </div>
  );
}
