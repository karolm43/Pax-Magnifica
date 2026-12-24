import { actionCards } from "@/entities/data/actionCards";
import { explorations } from "@/entities/data/explorations";
import { agendas } from "@/entities/data/agendas";
import { relics } from "@/entities/data/relics";
import { withVariantList } from "@/entities/lookup/variantData";
import { isInActiveDeck, isOfficialSource } from "@/entities/data/officialSources";
import type { CardPoolData } from "@/entities/data/types";
import { agendaPool, relicPool, type PoolEntry, type PoolGroup } from "./cardPoolBrowser";
import { lookupLoreOr } from "@/entities/lore/lookupLore";

/*
 * Stan TALII na stronie Objectives: co zostało w talii, co leży na stosie odrzuconych i co
 * purge'owano (RULES.md 46.4). Dane z `cardPool` (backend: core/deck_piles.py); karty
 * (nazwa, treść) ze statycznych danych frontendu po id.
 */

export type DeckKind = "explore" | "action" | "agenda" | "relic";
export type PileTab = "deck" | "discard" | "purged";

export type DeckSpec = {
  /** Klucz talii: cultural / hazardous / industrial / frontier / action / agenda / relic. */
  key: string;
  label: string;
  kind: DeckKind;
  /** Typ karty w danych eksploracji (Cultural...), tylko dla `explore`. */
  type?: string;
  /** Plik rewersu w /player_area/. */
  back: string;
  tone: string;
  deck: string[];
  discard: string[];
  purged: string[];
  /** Wierzch talii (tryb debug). */
  top?: string;
};

const exploreById = new Map(explorations.map((c) => [c.id, c]));
const actionByAlias = new Map(actionCards.map((c) => [c.alias, c]));

const TONE: Record<string, string> = {
  cultural: "var(--ds-sig-prop)",
  hazardous: "var(--ds-sig-war)",
  industrial: "var(--ds-sig-bio)",
  frontier: "var(--ds-sig-pn)",
  action: "var(--ds-sig-war)",
  agenda: "var(--ds-sig-stage2)",
  relic: "var(--ds-sig-relic)",
};

/** Card data of a deck kind by id (variant errata included). */
function cardOf(kind: DeckKind, id: string) {
  if (kind === "explore") {
    const card = exploreById.get(id);
    return card && { name: card.name, text: card.text, source: card.source,
      meta: (card as { resolution?: string }).resolution, flavor: card.flavorText };
  }
  if (kind === "action") {
    const card = actionByAlias.get(id);
    return card && { name: card.name, text: card.text, source: card.source,
      meta: (card as { window?: string }).window, flavor: card.flavorText };
  }
  // Agenda / relic text comes from the same pool builders as their full card backs.
  const pool = kind === "agenda" ? agendaPool() : relicPool();
  const entry = pool.flatMap((g) => g.entries).find((e) => e.alias === id);
  if (entry) return { ...entry, source: entry.source ?? "", flavor: entry.flavor ?? undefined };
  const list =
    kind === "agenda"
      ? withVariantList("agendas", agendas, (c) => c.alias)
      : withVariantList("relics", relics, (c) => c.alias);
  const card = list.find((c) => c.alias === id);
  return card && { name: card.name, text: (card as { text?: string }).text ?? "",
    source: card.source, meta: undefined, flavor: undefined };
}

/** Id kart z `purged` należące do danej talii. */
function purgedOf(kind: DeckKind, key: string, purged: string[]): string[] {
  return purged.filter((id) =>
    kind === "explore"
      ? exploreById.get(id)?.type?.toLowerCase() === key
      : kind === "action"
        ? actionByAlias.has(id)
        : cardOf(kind, id) !== undefined,
  );
}

const naturalCollator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});

/**
 * Pozycje listy z id kart: identyczne karty (nazwa + treść) łączą się w jedną z liczbą
 * kopii; `chance` = kopie / `total` w % (gdy podano `total`).
 */
export function entriesFromIds(
  kind: DeckKind,
  ids: string[],
  total?: number,
  topId?: string,
): PoolEntry[] {
  const byCard = new Map<string, PoolEntry>();
  for (const id of ids) {
    const card = cardOf(kind, id);
    if (!card) continue;
    // Agenda / relic ids come from the game's own deck (variant modules included).
    if ((kind === "explore" || kind === "action") && !isOfficialSource(card.source)) continue;
    if (kind === "action" && !isInActiveDeck("actionCard", id)) continue;
    const key = `${card.name}\u0000${card.text}`;
    const existing = byCard.get(key);
    if (existing) {
      existing.copies = (existing.copies ?? 1) + 1;
      existing.ids = [...(existing.ids ?? []), id];
    } else {
      const lore =
        kind === "explore"
          ? "exploration"
          : kind === "action"
            ? "actionCard"
            : kind;
      byCard.set(key, {
        alias: id,
        name: card.name,
        text: card.text,
        meta: card.meta,
        copies: 1,
        flavor: lookupLoreOr(lore, id, card.flavor),
        ids: [id],
      });
    }
  }
  const entries = [...byCard.values()];
  for (const entry of entries) {
    if (total && total > 0) entry.chance = ((entry.copies ?? 1) / total) * 100;
    if (topId && entry.ids?.includes(topId)) entry.next = true;
  }
  return entries.sort((a, b) => naturalCollator.compare(a.name, b.name));
}

/** Specyfikacje talii (eksploracja + karty akcji) zbudowane z `cardPool`. */
export function deckSpecs(pool: CardPoolData): DeckSpec[] {
  const purged = pool.purgedCards ?? [];
  const top = pool.exploreTop ?? {};
  const explore = (
    key: "cultural" | "industrial" | "hazardous" | "frontier",
    label: string,
    type: string,
    deck: string[],
    discard: string[],
  ): DeckSpec => ({
    key,
    label,
    kind: "explore",
    type,
    back: `cardback_${key}.jpg`,
    tone: TONE[key],
    deck,
    discard,
    purged: purgedOf("explore", key, purged),
    top: top[key],
  });
  const actionDeck = pool.actionCardDeck ?? [];
  const actionDiscard = pool.actionCardDiscard ?? [];
  const actionPurged = purgedOf("action", "action", purged);
  return [
    explore("cultural", "Cultural", "Cultural", pool.culturalExploreDeck, pool.culturalExploreDiscard),
    explore("industrial", "Industrial", "Industrial", pool.industrialExploreDeck, pool.industrialExploreDiscard),
    explore("hazardous", "Hazardous", "Hazardous", pool.hazardousExploreDeck, pool.hazardousExploreDiscard),
    explore("frontier", "Frontier", "Frontier", pool.frontierExploreDeck, pool.frontierExploreDiscard),
    {
      key: "action",
      label: "Action",
      kind: "action",
      back: "cardback_action.jpg",
      tone: TONE.action,
      deck: actionDeck,
      discard: actionDiscard,
      purged: actionPurged,
    },
    {
      key: "agenda",
      label: "Agenda",
      kind: "agenda",
      back: "cardback_agenda.png",
      tone: TONE.agenda,
      deck: pool.agendaDeck ?? [],
      discard: pool.agendaDiscard ?? [],
      purged: purgedOf("agenda", "agenda", purged),
    },
    {
      key: "relic",
      label: "Relic",
      kind: "relic",
      back: "cardback_relic.jpg",
      tone: TONE.relic,
      deck: pool.relicDeck ?? [],
      discard: pool.relicDiscard ?? [],
      purged: purgedOf("relic", "relic", purged),
    },
  ];
}

/** Liczba fizycznych kart w grupach (sumuje kopie). */
export function poolTotal(groups: PoolGroup[]): number {
  return groups.reduce(
    (sum, g) => sum + g.entries.reduce((n, e) => n + (e.copies ?? 1), 0),
    0,
  );
}

/**
 * Grupy do przeglądarki dla jednej zakładki - zawsze rzeczywisty stan stosu (decks are fully
 * set up with the game, RULES.md 46.4).
 */
export function groupsForTab(
  spec: DeckSpec,
  tab: PileTab,
  withTop: boolean,
): PoolGroup[] {
  const ids =
    tab === "deck" ? spec.deck : tab === "discard" ? spec.discard : spec.purged;
  const title =
    tab === "deck" ? `${spec.label} deck` : tab === "discard" ? `${spec.label} discard` : `${spec.label} purged`;
  const entries = entriesFromIds(
    spec.kind,
    ids,
    tab === "deck" ? ids.length : undefined,
    tab === "deck" && withTop ? spec.top : undefined,
  );
  return entries.length > 0 ? [{ title, tone: spec.tone, entries }] : [];
}

/** Ile kart jest w danym stosie (do plakietek). */
export function pileCount(spec: DeckSpec, tab: PileTab): number {
  if (tab === "deck") return spec.deck.length;
  return tab === "discard" ? spec.discard.length : spec.purged.length;
}
