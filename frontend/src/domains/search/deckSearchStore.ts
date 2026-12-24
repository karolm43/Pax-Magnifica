import { create } from "zustand";
import type { PileTab } from "@/domains/cards/model/deckPiles";

/**
 * The board search asks for a deck (on this pile). The decks lie on the Objectives page and open their own window;
 * `nonce` lets the same deck be asked for again.
 */
export type DeckOpenRequest = {
  deckId: string;
  tab?: PileTab;
  nonce: number;
};

type DeckSearchState = {
  request: DeckOpenRequest | null;
  open: (deckId: string, tab?: PileTab) => void;
};

export const useDeckSearchStore = create<DeckSearchState>((set, get) => ({
  request: null,
  open: (deckId, tab) =>
    set({ request: { deckId, tab, nonce: (get().request?.nonce ?? 0) + 1 } }),
}));

/** Identyfikatory talii, które da się otworzyć z wyszukiwarki. */
export type SearchDeckId =
  | "action"
  | "agenda"
  | "relic"
  | "secret"
  | "stage1"
  | "stage2"
  | "cultural"
  | "industrial"
  | "hazardous"
  | "frontier";
