// Discordant Stars factions — CONTENT TO BE FILLED IN BY YOU.
//
// ───────────────────────────────────────────────────────────────────────────
// WHERE TO PUT WHAT (all inside `DS_FACTION_LORE`, key = faction id, e.g. "axis"):
//
// Shown ONLY in the main menu transmission when PAX is switched on. These factions are
// not playable and do not appear in the Codex, the lobby or anywhere else.
//
// A faction appears in the rotation only when it has BOTH:
//   1) a QUOTE (`quote`) — typed here; the menu shows only the quote (and `quoteAuthor`,
//      if given), styled like the official faction quotes. Paste the quote WITHOUT
//      surrounding quotation marks — the component adds “ ” itself and strips them from
//      the edges if you paste them. The author is a separate line "— Author" outside the
//      quotation marks; a leading dash is optional and shown only alongside a quote.
//        quote: "Do you hear, flesh-thing?...",
//        quoteAuthor: "Name or title of the author",
//   2) a large PORTRAIT file at:
//        frontend/public/faction_portraits/<id>.png
//      Other extensions are also accepted: png, jpg, jpeg, webp. A faction whose portrait
//      is missing never falls back to the small faction icon — it is simply not shown.
//
// The faction NAME is not edited here: it comes from `assets/data/factions/ds.json`
// (`factionName`), matched by the id key below.
//
// LORE (`lore`) — stored for later use; the menu shows only the quote. Same format as
// `factionLore.ts`: a plain string (blank lines split paragraphs) or a list of blocks
// ({ kind: "paragraph" | "heading" | "quote", text }). `portrait` can override the
// default portrait path.
//
// An empty entry `{}` is fine — it just means the faction has no quote yet.
// ───────────────────────────────────────────────────────────────────────────

import type { FactionLore } from "./factionLore";

export const DS_FACTION_LORE: Record<string, FactionLore> = {
  // Augers of Ilyxum
  augers: {},
  // Shipwrights of Axis
  axis: {},
  // Bentor Conglomerate
  bentor: {},
  // Celdauri Trade Confederation
  celdauri: {},
  // Cheiran Hordes
  cheiran: {},
  // Savages of Cymiae
  cymiae: {},
  // Dih-Mohn Flotilla
  dihmohn: {},
  // Edyn Mandate
  edyn: {},
  // Florzen Profiteers
  florzen: {},
  // Free Systems Compact
  freesystems: {},
  // Ghemina Raiders
  ghemina: {},
  // Ghoti Wayfarers
  ghoti: {},
  // Gledge Union
  gledge: {},
  // L'Tokk Khrask
  khrask: {},
  // Berserkers of Kjalengard
  kjalengard: {},
  // Kollecc Society
  kollecc: {},
  // Monks of Kolume
  kolume: {},
  // Kortali Tribunal
  kortali: {},
  // Kyro Sodality
  kyro: {},
  // Lanefir Remnants
  lanefir: {},
  // Li-Zho Dynasty
  lizho: {},
  // Mirveda Protectorate
  mirveda: {},
  // Glimmer of Mortheus
  mortheus: {},
  // Myko-Mentori
  mykomentori: {},
  // Nivyn Star Kings
  nivyn: {},
  // Nokar Sellships
  nokar: {},
  // Olradin League
  olradin: {},
  // Roh'Dhna Mechatronics
  rohdhna: {},
  // Tnelis Syndicate
  tnelis: {},
  // Vaden Banking Clans
  vaden: {},
  // Vaylerian Scourge
  vaylerian: {},
  // Veldyr Sovereignty
  veldyr: {},
  // Zealots of Rhodun
  zealots: {},
  // Zelian Purifier
  zelian: {},
};
