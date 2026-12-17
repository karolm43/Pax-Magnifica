import { isPaxGame } from "@/entities/data/officialSources";
import { getExploration } from "@/entities/lookup/explorations";
import { variantData } from "@/entities/lookup/variantData";
import { CARD_LORE, LORE_ALIASES, type LoreKind } from "./cardLore";
import { DS_CARD_LORE } from "./dsCardLore";
import { PAX_LORE } from "./paxLore";
import { typeset } from "./typography";

/** Jednostka, która jest tą samą rzeczą co notka (The Cavalry zastępuje statek) — jedno lore. */
const UNIT_NOTES: Readonly<Record<string, string>> = { cavalry1: "cavalry", cavalry2: "cavalry" };

/**
 * Is this a PAX 1.1 game? The front receives the game's content set as `variantData().variants`
 * (`["pax-1.1"]` or `[]`; `src/api/web_objectives.py`, docs/WARIANTY.md) - the same signal
 * `isPaxGame` reads on the card pool. An official game never reads `paxLore.ts`.
 */
function paxGame(): boolean {
  return isPaxGame(variantData());
}

/** A `paxLore.ts` text for the card, or `null` when there is none - PAX games only. */
function paxLoreFor(kind: LoreKind, id: string): string | null {
  if (!paxGame()) return null;
  const text = PAX_LORE[kind][id];
  return text && text.trim() ? typeset(text.trim()) : null;
}

/** Does the card own a `paxLore.ts` slot (empty ones included) in a PAX game? */
function hasPaxLore(kind: LoreKind, id: string): boolean {
  return paxGame() && id in PAX_LORE[kind];
}

/**
 * A `dsCardLore.ts` text for the card, or `null` when there is none. Read only after
 * the official and PAX maps miss, so an official (or PAX) id always wins. DS
 * components are display-only (the PAX Codex) and never occur in a game, so there
 * is no content-set gate here: the Codex page itself decides when DS is shown.
 */
function dsLoreFor(kind: LoreKind, id: string): string | null {
  const text = DS_CARD_LORE[kind][id];
  return text && text.trim() ? typeset(text.trim()) : null;
}

/** Does the card own a `dsCardLore.ts` slot (empty ones included)? */
function hasDsLore(kind: LoreKind, id: string): boolean {
  return id in DS_CARD_LORE[kind];
}

/**
 * Tekst fabularny karty wpisany ręcznie w `cardLore.ts` (flavour). Zwraca `null`, gdy pole puste
 * albo karty brak — wtedy UI nic nie pokazuje. Karta z innej talii o tej samej nazwie (np. agendy
 * Absol: `absol_mutiny`) czyta lore karty oficjalnej przez `LORE_ALIASES`. Karta eksploracji typu
 * „Attach” z pustym polem czyta lore swojego attachmentu (to ta sama karta). Karty akcji, relikty,
 * eksploracja, systemy i planety mają tekst startowy skopiowany z assetów; czytają go przez
 * `lookupLoreOr` (poniżej), z fallbackiem do danych gry dla kart spoza `cardLore.ts`.
 *
 * In a PAX 1.0 game the order is different: `paxLore` (PAX-only texts) first, `cardLore` second.
 * The key is the component id the game shows (the official id of an in-place errata, or the id of
 * a card that exists only in PAX), then the alias target - the card browser also passes the PAX
 * entry id (`bsp_*`).
 *
 * After both maps miss, a Discordant Stars component (display-only, PAX Codex) reads its
 * `dsCardLore.ts` text; official ids therefore never resolve to DS lore.
 */
export function lookupCardLore(kind: LoreKind, id: string | null | undefined): string | null {
  if (!id) return null;
  if (kind === "unit" && id in UNIT_NOTES) return lookupCardLore("promissoryNote", UNIT_NOTES[id]);
  // Warianty „...stat” attachmentów (bonus do cech) czytają pole karty bazowej.
  const base = kind === "attachment" ? id.replace(/stat$/, "") : id;
  const key = LORE_ALIASES[kind]?.[base] ?? base;
  const pax = paxLoreFor(kind, base) ?? paxLoreFor(kind, key);
  if (pax) return pax;
  const text = CARD_LORE[kind][key];
  if (text && text.trim()) return typeset(text.trim());
  const ds = dsLoreFor(kind, base) ?? dsLoreFor(kind, key);
  if (ds) return ds;
  const attachmentId = kind === "exploration" ? getExploration(id)?.attachmentId : undefined;
  return attachmentId ? lookupCardLore("attachment", attachmentId) : null;
}

/**
 * Id, pod którym jednostka ma lore: własne pole albo alias (Corsair, Eidolon Maximum), a bez nich —
 * jednostki bazowej (ulepszona wersja dzieli jedno pole z podstawową). A PAX game adds the
 * `paxLore` slots to the "own" check.
 */
export function unitLoreId(unitId: string, upgradesFromUnitId?: string): string {
  const own =
    unitId in CARD_LORE.unit ||
    LORE_ALIASES.unit?.[unitId] !== undefined ||
    hasPaxLore("unit", unitId) ||
    hasDsLore("unit", unitId);
  return own ? unitId : (upgradesFromUnitId ?? unitId);
}

/**
 * Flavour karty, której tekst startowy pochodzi z danych gry (karty akcji, relikty, eksploracja,
 * systemy, planety): wpis w `cardLore.ts` wygrywa (pusty = świadomie brak lore); gdy karty tam
 * nie ma (np. fanowska), czytamy `fallback` z danych — bez kursywy `*...*`. In a PAX game a
 * `paxLore` text wins over both.
 */
export function lookupLoreOr(
  kind: LoreKind,
  id: string | null | undefined,
  fallback?: string | null,
): string | undefined {
  const pax = id ? paxLoreFor(kind, id) : null;
  if (pax) return pax;
  if (id && id in CARD_LORE[kind]) return lookupCardLore(kind, id) ?? undefined;
  const text = (fallback ?? "").replace(/^\*+|\*+$/g, "").trim();
  return text ? typeset(text) : undefined;
}
