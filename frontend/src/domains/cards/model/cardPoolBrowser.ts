import { agendas } from "@/entities/data/agendas";
import { actionCards } from "@/entities/data/actionCards";
import { publicObjectives } from "@/entities/data/publicObjectives";
import { secretObjectives } from "@/entities/data/secretObjectives";
import { relics } from "@/entities/data/relics";
import { explorations } from "@/entities/data/explorations";
import { promissoryNotes } from "@/entities/data/promissoryNotes";
import { isInGameDeck, isOfficialSource } from "@/entities/data/officialSources";
import { lookupCardLore, lookupLoreOr } from "@/entities/lore/lookupLore";
import { variantData, variantDeck, withVariantList, type VariantCategory } from "@/entities/lookup/variantData";

/** Jedna pozycja listy w przeglądarce puli kart. */
export type PoolEntry = {
  alias: string;
  name: string;
  text: string;
  /** Opcjonalna etykieta nad tytułem (np. „Law" / „Directive", „Status phase"). */
  meta?: string;
  /** Liczba fizycznych kopii tej karty w talii (np. 3× „Abandoned Keel"). */
  copies?: number;
  /** Tekst klimatyczny (flavor) z karty — wyświetlany kursywą na dole. */
  flavor?: string;
  /** Szansa dobrania tej karty jako następnej, w % (kopie / karty w talii). */
  chance?: number;
  /** Identyfikatory fizycznych kart za tą pozycją (do ruchów debug między stosami). */
  ids?: string[];
  /** Ta karta jest teraz na wierzchu talii (wiadomo to tylko w trybie debug). */
  next?: boolean;
  /** Źródło karty (np. "absol") - fanowskie dostają plakietkę przy nazwie. */
  source?: string;
  /** Kategoria wariant-data - do znacznika PAX (karta różni się od oficjalnej). */
  paxCategory?: VariantCategory;
};

/** Grupa pozycji (np. „Laws", „Directives", „Stage I") z własnym kolorem sygnału. */
export type PoolGroup = {
  title: string;
  tone?: string;
  entries: PoolEntry[];
};

const naturalCollator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});

function byName(a: PoolEntry, b: PoolEntry): number {
  return naturalCollator.compare(a.name, b.name);
}

/** Łączy teksty agendy (For/Against + efekt mapowy) w jeden blok akapitów. */
function agendaText(text1: string, text2?: string, mapText?: string): string {
  return [text1, text2, mapText]
    .filter((part): part is string => !!part && part.trim().length > 0)
    .join("\n\n");
}

/**
 * Pełna pula agend talii gry, rozbita na Prawa i Dyrektywy. Moduły wariantów gry (np. talia
 * agend Absol, erraty) nakłada `entities/lookup/variantData`.
 * Źródło: statyczne dane `entities/data/agendas` (cała talia, nie stan gry).
 */
export function agendaPool(): PoolGroup[] {
  const official = withVariantList("agendas", agendas, (a) => a.alias).filter((a) =>
    isInGameDeck("agenda", a.alias, a.source),
  );
  const laws: PoolEntry[] = [];
  const directives: PoolEntry[] = [];
  for (const a of official) {
    // `target` agendy bywa długim zdaniem (opis elekcji) — idzie do treści jako
    // pierwszy akapit, a krótki `type` zostaje etykietą meta.
    const body = a.target
      ? `${a.target}\n\n${agendaText(a.text1, a.text2, a.mapText)}`
      : agendaText(a.text1, a.text2, a.mapText);
    const entry: PoolEntry = {
      alias: a.alias,
      name: a.name,
      text: body,
      meta: a.type,
      flavor: lookupCardLore("agenda", a.alias) ?? undefined,
      source: a.source,
      paxCategory: "agendas",
    };
    if ((a.type || "").toLowerCase() === "law") laws.push(entry);
    else directives.push(entry);
  }
  laws.sort(byName);
  directives.sort(byName);
  return [
    { title: "Laws", tone: "var(--ds-sig-stage2)", entries: laws },
    { title: "Directives", tone: "var(--ds-sig-stage1)", entries: directives },
  ].filter((group) => group.entries.length > 0);
}

/**
 * Pełna pula kart akcji z aktywnych źródeł (jedna grupa, po nazwie). base, PoK i
 * codexy to ROZŁĄCZNE zestawy prawdziwych kart (codex I dodał nowe karty akcji,
 * np. War Machine/Strategize — NIE są to erraty istniejących). Dlatego bierzemy
 * wszystkie, grupując identyczne kopie po tożsamości karty (`automationID`, albo
 * nazwa+okno) i podając liczbę kopii. Źródło: `entities/data/actionCards`.
 */
export function actionCardPool(): PoolGroup[] {
  const byCard = new Map<string, PoolEntry>();
  for (const c of withVariantList("action_cards", actionCards, (card) => card.alias)) {
    if (!isInGameDeck("actionCard", c.alias, c.source)) continue;
    const key = c.automationID || `${c.name}\u0000${c.window}`;
    const existing = byCard.get(key);
    if (existing) {
      existing.copies = (existing.copies ?? 1) + 1;
    } else {
      byCard.set(key, {
        alias: c.alias,
        name: c.name,
        text: c.text,
        meta: c.window,
        copies: 1,
        flavor: lookupLoreOr("actionCard", c.alias, c.flavorText),
        source: c.source,
        paxCategory: "action_cards",
      });
    }
  }
  const entries = [...byCard.values()].sort(byName);
  return entries.length > 0
    ? [{ title: "Action cards", tone: "var(--ds-sig-war)", entries }]
    : [];
}

/**
 * Pula publicznych celów danego etapu (1 lub 2) z aktywnych źródeł.
 * Etap kodowany jest polem `points` (1 = Etap I, 2 = Etap II).
 * Źródło: statyczne dane `entities/data/publicObjectives`.
 */
export function publicObjectivePool(stage: 1 | 2): PoolGroup[] {
  const tone =
    stage === 1 ? "var(--ds-sig-stage1)" : "var(--ds-sig-stage2)";
  const entries: PoolEntry[] = withVariantList("public_objectives", publicObjectives, (o) => o.alias)
    .filter(
      (o) =>
        o.points === stage &&
        isInGameDeck(
          stage === 1 ? "stage1Objective" : "stage2Objective",
          o.alias,
          o.source,
        ),
    )
    .map((o) => ({
      alias: o.alias,
      name: o.name,
      text: o.text,
      meta: `${o.phase} phase`,
      flavor: lookupCardLore("publicObjective", o.alias) ?? undefined,
      source: o.source,
      paxCategory: "public_objectives" as const,
    }))
    .sort(byName);
  const title = stage === 1 ? "Stage I" : "Stage II";
  return entries.length > 0 ? [{ title, tone, entries }] : [];
}

/**
 * Pełna pula celów sekretnych z aktywnych źródeł (jedna grupa, po nazwie).
 * To referencja całej talii — nie ręka gracza. Źródło: `entities/data`.
 */
export function secretObjectivePool(): PoolGroup[] {
  const entries: PoolEntry[] = withVariantList("secret_objectives", secretObjectives, (o) => o.alias)
    .filter((o) => isInGameDeck("secretObjective", o.alias, o.source))
    .map((o) => ({
      alias: o.alias,
      name: o.name,
      text: o.text,
      meta: `${o.phase} phase`,
      flavor: lookupCardLore("secretObjective", o.alias) ?? undefined,
      source: o.source,
      paxCategory: "secret_objectives" as const,
    }))
    .sort(byName);
  return entries.length > 0
    ? [{ title: "Secret objectives", tone: "var(--ds-sig-secret)", entries }]
    : [];
}

/**
 * Pełna pula relikwii z aktywnych źródeł (jedna grupa, po nazwie). Talia modułu gry może
 * trzymać kilka slotów tej samej relikwii (PAX: trzy Shard of the Throne), więc — jak karty
 * akcji — liczymy kopie ze składu talii z backendu i pokazujemy je jako `xN`. Wyjątek: gdy
 * payload podaje osobne id kopii (`relic_copies`), każda kopia dostaje własny kafelek z własnym
 * lore (PAX: Shard of the Throne (1)/(2)/(3)); stan gry nadal zna tylko jedno id.
 * Źródło: `entities/data/relics`; liczba kopii: `variant-data.decks.relic`.
 */
export function relicPool(): PoolGroup[] {
  const copies = new Map<string, number>();
  for (const id of variantData().decks.relic ?? []) {
    copies.set(id, (copies.get(id) ?? 0) + 1);
  }
  const copySlots = variantData().relic_copies ?? {};
  const all = withVariantList("relics", relics, (r) => r.alias);
  const byAlias = new Map(all.map((r) => [r.alias, r]));
  const entries: PoolEntry[] = [];
  for (const r of all) {
    if (!isInGameDeck("relic", r.alias, r.source)) continue;
    const slots = copySlots[r.alias];
    if (slots && slots.length >= 1) {
      // One tile per physical copy, each resolving its own name and lore.
      for (const copyId of slots) {
        const copy = byAlias.get(copyId) ?? r;
        entries.push({
          alias: copyId,
          name: copy.name,
          text: copy.text,
          copies: 1,
          flavor: lookupLoreOr("relic", copyId, copy.flavourText),
          source: copy.source,
          paxCategory: "relics" as const,
        });
      }
      continue;
    }
    entries.push({
      alias: r.alias,
      name: r.name,
      text: r.text,
      copies: copies.get(r.alias) ?? 1,
      flavor: lookupLoreOr("relic", r.alias, r.flavourText),
      source: r.source,
      paxCategory: "relics" as const,
    });
  }
  entries.sort(byName);
  return entries.length > 0
    ? [{ title: "Relics", tone: "var(--ds-sig-relic)", entries }]
    : [];
}

/** Kolory sygnału cech eksploracji — spójne z ikonami cech na planszy. */
const EXPLORE_TONE: Record<string, string> = {
  Cultural: "var(--ds-sig-prop)",
  Hazardous: "var(--ds-sig-war)",
  Industrial: "var(--ds-sig-bio)",
  Frontier: "var(--ds-sig-pn)",
};

/**
 * Pula kart eksploracji danej cechy z aktywnych źródeł. Talia ma po 20 kart na
 * cechę, ale część to KOPIE tej samej karty (np. 3× „Abandoned Keel"). Nie
 * zwijamy ich do unikatów — grupujemy identyczne karty (nazwa + treść) i
 * podajemy liczbę kopii, więc suma kopii odpowiada rozmiarowi fizycznej talii.
 * Każda kopia dokłada własne lore (w kolejności talii, bez powtarzania identycznych zdań):
 * np. Enigmatic Device pokazuje oba teksty `ed1` i `ed2` jako osobne akapity.
 * Źródło: `entities/data/explorations`.
 */
export function explorationPool(type: string): PoolGroup[] {
  const byCard = new Map<string, PoolEntry>();
  // Talia eksploracji zastąpiona przez moduł gry = lista z backendu; inaczej oficjalne źródła.
  const deck = variantDeck("explore");
  for (const card of withVariantList("explores", explorations, (c) => c.id)) {
    if (deck ? !deck.has(card.id) : !isOfficialSource(card.source)) continue;
    if ((card.type ?? "") !== type) continue;
    const key = `${card.name}\u0000${card.text}`;
    const lore = lookupLoreOr("exploration", card.id, card.flavorText);
    const existing = byCard.get(key);
    if (existing) {
      existing.copies = (existing.copies ?? 1) + 1;
      if (lore && !(existing.flavor ?? "").split("\n\n").includes(lore)) {
        existing.flavor = existing.flavor ? `${existing.flavor}\n\n${lore}` : lore;
      }
    } else {
      byCard.set(key, {
        alias: card.id,
        name: card.name,
        text: card.text,
        meta: card.resolution,
        copies: 1,
        flavor: lore,
        paxCategory: "explores",
      });
    }
  }
  const entries = [...byCard.values()].sort(byName);
  return entries.length > 0
    ? [{ title: `${type} exploration`, tone: EXPLORE_TONE[type], entries }]
    : [];
}

/**
 * Ogólne notki (Ceasefire, Trade Agreement, Political Secret, Support for the Throne,
 * Alliance) z oficjalnych źródeł - każdy gracz ma ich komplet w swoim kolorze. Znacznik
 * koloru wystawcy `<color>` w tekście czyta się jako „[color]” (jak na fizycznej karcie).
 * Źródło: statyczne dane `entities/data/promissoryNotes` (bez frakcji).
 */
export function genericPromissoryPool(): PoolGroup[] {
  const entries: PoolEntry[] = promissoryNotes
    .filter((note) => !note.faction && isOfficialSource(note.source))
    .map((note) => ({
      alias: note.alias,
      name: note.name.replace(/<color>/g, "[color]"),
      text: note.text.replace(/<color>/g, "[color]"),
      meta: note.playArea ? "Play area" : undefined,
      flavor: lookupCardLore("promissoryNote", note.alias) ?? undefined,
      source: note.source,
      // The library's lab key (`"<category>:<id>"`) and the PAX mark both read this category.
      paxCategory: "promissory_notes" as const,
    }))
    .sort(byName);
  return entries.length > 0
    ? [{ title: "Generic promissory notes", tone: "var(--ds-sig-pn)", entries }]
    : [];
}
