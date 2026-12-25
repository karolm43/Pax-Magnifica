import type { TransactionSide } from "@/api/useBoardEditor";
import { promissoryNotes } from "@/entities/data/promissoryNotes";
import type { PlayerData, ProposalData, ProposalSideData } from "@/entities/data/types";
import { isEmptyPromise } from "@/domains/player/components/PromiseCard/promiseText";

type Components = ProposalSideData["components"];

/** A proposal's components (engine names, only the filled fields) as a side of the trading table. */
export function tableSide(c: Components): TransactionSide {
  return {
    tradeGoods: c.trade_goods ?? 0,
    commodities: c.commodities ?? 0,
    promissoryNote: c.promissory_note ?? null,
    relicFragments: c.relic_fragments ?? [],
    relics: c.relics,
    actionCards: c.action_cards,
    secretObjectives: c.secret_objectives,
    planets: c.planets,
    capturedUnits: c.captured_units,
  };
}

/** Without empty fields and empty promises: what is sent, and what decides if a side is empty. */
export function filledSide(side: ProposalSideData): ProposalSideData {
  return {
    components: Object.fromEntries(
      Object.entries(side.components).filter(([, v]) => (Array.isArray(v) ? v.length > 0 : Boolean(v))),
    ),
    promises: side.promises.filter((terms) => !isEmptyPromise(terms)),
  };
}

export const hasComponents = (side: ProposalSideData | undefined): boolean =>
  side !== undefined && Object.keys(filledSide(side).components).length > 0;

export const STATE_TEXT = {
  open: "Open", agreed: "Agreed", declined: "Declined", changed: "Replaced by another proposal", gone: "No longer open",
} as const;

/** The agreed proposals whose components lie on an open table now: per table the newest one of the pair. */
export function proposalsAtTable(proposals: ProposalData[], tables: { opener: string; partner: string }[]): Set<number> {
  return new Set(tables.map(({ opener, partner }) =>
    Math.max(0, ...proposals
      .filter((p) => p.state === "agreed" && [p.author, p.recipient].includes(opener) && [p.author, p.recipient].includes(partner)
        && (hasComponents(p.give) || hasComponents(p.get)))
      .map((p) => p.id)),
  ));
}

/** What a Change takes over: all that one may ask the other player for (R47 47.1c). The rest its owner offers. */
export function askable({ trade_goods, commodities, promissory_note }: Components): Components {
  return { trade_goods, commodities, promissory_note };
}

/** Notes a player could own, never their hand: the common ones in their colour and their faction's. */
export function noteCatalogue(player: PlayerData): string[] {
  const common = promissoryNotes
    .filter((note) => note.alias.startsWith("<color>_") && !note.homebrewReplacesID)
    .map((note) => note.alias.replace("<color>", player.color));
  return [...new Set([...common, ...(player.customPromissoryNotes ?? [])])];
}
