// Pure helpers for the game intro spotlight: quotes, dossier rows, timing and
// home-planet tile art. No React, no hardcoded faction text (raw strings come from
// the backend `FactionInfo`; lore quote/author from `factionLore.ts`).

import type { FactionInfo } from "@/api/useNewGame";
import { getPlanetTileArt, type PlanetArt } from "@/entities/lookup/planetTileArt";
import { getPlanetData } from "@/entities/lookup/planets";
import { DS_FACTION_LORE } from "@/entities/lore/dsFactionLore";
import { getFactionLore } from "@/entities/lore/factionLore";

/** A quote split into display text (no outer quotation marks) and optional author. */
export interface IntroQuote {
  text: string;
  author: string | null;
}

export interface IntroDossierRow {
  label: string;
  value: string;
}

export interface IntroDossier {
  title: string;
  rows: IntroDossierRow[];
}

export interface IntroHomePlanet {
  id: string;
  name: string;
  art: PlanetArt;
}

const OUTER_QUOTES = /^["“”„«»]+|["“”„«»]+$/g;

/**
 * Splits a raw asset quote into text and author. Authored quotes look like
 * `"Text" - Author` (hyphen, en dash or em dash after the closing quote); a
 * quote without that shape is returned as text only.
 */
export function splitQuote(raw: string): IntroQuote {
  const trimmed = raw.trim();
  if (!trimmed) return { text: "", author: null };
  const authored =
    /^["“”„«»]([\s\S]*)["“”„«»]\s*[—–-]\s*(.+)$/.exec(trimmed);
  if (authored) {
    return { text: authored[1].trim(), author: authored[2].trim() };
  }
  return { text: trimmed.replace(OUTER_QUOTES, "").trim(), author: null };
}

/** Normalised key used to recognise the lore quote inside `faction.quotes`. */
function quoteKey(text: string): string {
  return text
    .replace(/["“”„«»—–-]/g, "")
    .replace(/\s+/g, "")
    .toLowerCase()
    .slice(0, 40);
}

/**
 * The faction's first quote from lore (official `factionLore.ts` or the DS
 * table), normalised to display text + author.
 */
export function loreQuote(factionId: string): IntroQuote | null {
  const lore = getFactionLore(factionId) ?? DS_FACTION_LORE[factionId];
  const text =
    lore?.quote?.trim().replace(/^["“”„«»]+|["“”„«»]+$/g, "").trim() ?? "";
  if (!text) return null;
  const author = lore?.quoteAuthor?.trim().replace(/^[—–-]\s*/, "") ?? "";
  return { text, author: author || null };
}

/**
 * The faction's second quote: the first entry of `faction.quotes` whose text is
 * not the lore quote shown first (compared normalised, first 40 chars). With no
 * lore quote there is no second quote - never echo the first asset quote.
 */
export function secondQuote(
  lore: string | null | undefined,
  quotes: readonly string[] | undefined,
): IntroQuote | null {
  const loreKey = quoteKey(lore ?? "");
  if (!loreKey) return null;
  for (const raw of quotes ?? []) {
    const parsed = splitQuote(raw);
    if (!parsed.text) continue;
    if (quoteKey(parsed.text) === loreKey) continue;
    return parsed;
  }
  return null;
}

/**
 * Parses the backend dossier text: first line is the title, each following
 * `Label: value` line is a row; a line without `:` becomes a row with an empty
 * label. Empty input -> `null`.
 */
export function parseDossier(
  information: string | null | undefined,
): IntroDossier | null {
  const lines = (information ?? "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
  if (lines.length === 0) return null;
  const [title, ...rest] = lines;
  const rows: IntroDossierRow[] = rest.map((line) => {
    const colon = line.indexOf(":");
    if (colon === -1) return { label: "", value: line };
    return {
      label: line.slice(0, colon).trim(),
      value: line.slice(colon + 1).trim(),
    };
  });
  return { title, rows };
}

/**
 * Seconds one faction stays in the spotlight: `clamp((105 - 3) / n, 13, 19)`.
 * Up to 8 seats the last slot ends by ~107 s, before the 110 s music/crawl end
 * (user 2026-12-16: each delegation stays ~5 s longer than the first 9..14 s).
 */
export function spotlightSeconds(n: number): number {
  if (n <= 0) return 0;
  return Math.min(19, Math.max(13, (105 - 3) / n));
}

/**
 * Home-planet globe art for a faction: each `home_planets` entry resolved to
 * its planet tile cut-out, in data order. Unknown planets and planets without
 * tile art are dropped.
 */
export function homePlanetArt(
  faction: Pick<FactionInfo, "home_planets">,
): IntroHomePlanet[] {
  const result: IntroHomePlanet[] = [];
  for (const id of faction.home_planets ?? []) {
    const planet = getPlanetData(id);
    if (!planet) continue;
    const art = getPlanetTileArt(planet);
    if (!art) continue;
    result.push({ id, name: planet.name, art });
  }
  return result;
}
