import type { ReactNode } from "react";
import { CommandCounter } from "./CommandCounter";
import styles from "./FleetTokenStackBase.module.css";

type FleetTokenStackBaseProps = {
  /** The pool, written under the number: the tactic and the strategy pool hold the same tokens. */
  name: string;
  label: ReactNode;
  baseCount: number;
  colorAlias: string;
  faction: string;
  counterType?: "command" | "fleet";
  /** Tokens that count towards the pool but are not its own (Armada, Mahact's Edict), a little apart. */
  extraTokens?: ReactNode[];
  topTokenClassName?: string;
};

/** Widest step between two tokens, and how far the last one may lie from the first (map px). */
const STEP = 20;
const SPAN = 92;

/** One pool in a player's stat hexagon. The more tokens, the closer they lie, so any pile keeps its width. */
export function FleetTokenStackBase({
  name,
  label,
  baseCount,
  colorAlias,
  faction,
  counterType = "fleet",
  extraTokens = [],
  topTokenClassName,
}: FleetTokenStackBaseProps) {
  const own = Array.from({ length: baseCount }, (_, index) => (
    <CommandCounter
      key={index}
      colorAlias={colorAlias}
      faction={faction}
      className={index === baseCount - 1 ? topTokenClassName : undefined}
      type={counterType}
    />
  ));
  const gap = baseCount > 0 && extraTokens.length > 0 ? 1 : 0;
  const places = baseCount + gap + extraTokens.length;
  const step = Math.min(STEP, SPAN / Math.max(1, places - 1));
  const place = (token: ReactNode, index: number) => (
    <div key={index} className={styles.token} style={{ left: index * step }}>{token}</div>
  );

  return (
    <div className={styles.pool}>
      <span className={styles.count}><b>{label}</b><small>{name}</small></span>
      <div className={styles.pile}>
        {places === 0 && place(<CommandCounter colorAlias="blank" />, 0)}
        {own.map(place)}
        {extraTokens.map((token, index) => place(token, baseCount + gap + index))}
      </div>
    </div>
  );
}
