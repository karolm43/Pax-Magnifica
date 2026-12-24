import { useMemo, type ReactNode } from "react";
import type { CardPoolData } from "@/entities/data/types";
import {
  AgendaDeckCardBack,
  PublicObjectiveDeckCardBack,
  RelicDeckCardBack,
  SecretObjectiveDeckCardBack,
} from "@/domains/cards/components/PoolDeckCardBack";
import {
  DeckBack,
  PileSlot,
  PurgedPile,
} from "@/domains/cards/components/DeckInspector/DeckInspector";
import { deckSpecs, type DeckSpec } from "@/domains/cards/model/deckPiles";
import styles from "./CardPool.module.css";

type Props = {
  cardPool?: CardPoolData;
};

/** A deck, its name, and the deck's own discard pile under it. */
function Slot({ label, pile, children }: { label: string; pile?: DeckSpec; children: ReactNode }) {
  return (
    <div className={styles.slot}>
      <div className={styles.deck}>{children}</div>
      <span>{label}</span>
      {pile && <PileSlot spec={pile} tab="discard" />}
    </div>
  );
}

/**
 * Every deck of the game: the count is what is LEFT, a drawn card is gone from the deck. Under a deck lies its
 * discard pile; the purged cards of all decks share one pile. A click on a pile shows its cards.
 */
function CardPool({ cardPool }: Props) {
  const specs = useMemo(() => (cardPool ? deckSpecs(cardPool) : []), [cardPool]);
  if (!cardPool) return <p className={styles.empty}>No card pool data available</p>;
  const action = specs.find((s) => s.key === "action");

  return (
    <div className={styles.pool}>
      <Slot label="Stage I"><PublicObjectiveDeckCardBack stage={1} count={cardPool.publicStage1DeckSize} /></Slot>
      <Slot label="Stage II"><PublicObjectiveDeckCardBack stage={2} count={cardPool.publicStage2DeckSize} /></Slot>
      <Slot label="Secrets"><SecretObjectiveDeckCardBack count={cardPool.secretObjectiveDeckSize} /></Slot>
      {action && <Slot label="Action" pile={action}><DeckBack spec={action} /></Slot>}
      <Slot label="Agenda" pile={specs.find((s) => s.kind === "agenda")}><AgendaDeckCardBack count={cardPool.agendaDeckSize} /></Slot>
      <Slot label="Relics" pile={specs.find((s) => s.kind === "relic")}><RelicDeckCardBack count={cardPool.relicDeckSize} /></Slot>
      {specs.filter((s) => s.kind === "explore").map((spec) => (
        <Slot key={spec.key} label={spec.label} pile={spec}><DeckBack spec={spec} /></Slot>
      ))}
      <Slot label="Purged"><PurgedPile specs={specs} /></Slot>
    </div>
  );
}

export default CardPool;
