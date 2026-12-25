import type { CSSProperties, ReactNode } from "react";
import { useFactionAccent } from "@/domains/setup/FactionBackdrop";
import styles from "./PlayerBoard.module.css";

/**
 * The one table surface of the Player tab: the faction sheet with its wings and, in front of it,
 * every card the player owns. Carries the shared colours (`--fa` = the faction's own) and is the
 * container the pieces measure themselves against.
 */
export function Playmat({
  label,
  faction,
  children,
}: {
  label: string;
  faction: string;
  children: ReactNode;
}) {
  const accent = useFactionAccent(faction);
  return (
    <section className={styles.board} style={{ "--fa": accent } as CSSProperties} aria-label={label}>
      {children}
    </section>
  );
}
