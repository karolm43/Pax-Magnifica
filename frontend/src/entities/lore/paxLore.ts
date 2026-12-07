// PAX 1.0 card lore — PAX-ONLY. Empty string = no text (nothing is shown).
// One entry per line, the text in quotes: "id": "Your text.", // Card name
// scripts/gen_lore_template.py --pax adds the missing ids and never overwrites written text.
// Keys are the component ids the game shows: the official id for an in-place PAX errata
// (e.g. "conscription"), the PAX id for a card that exists only in PAX ("absol_pax").
// A PAX game reads paxLore first and cardLore second (entities/lore/lookupLore.ts); an
// official game never reads this file. Audit: docs/PAX_LORE_AUDIT.md (generated).

import type { LoreKind, LoreMap } from "./cardLore";

/** Leaders (agent / commander / hero). */
const leader: LoreMap = {};

/** Agendas (official deck + new Absol cards). */
const agenda: LoreMap = {
  "absol_affirmation": "", // Affimation of Divine Right [ABS]
  "absol_spending": "", // Discretionary Spending [ABS]
  "absol_emergency1": "", // Emergency Session [ABS]
  "absol_emergency2": "", // Emergency Session [ABS]
  "absol_emergency3": "", // Emergency Session [ABS]
  "absol_emergency4": "", // Emergency Session [ABS]
  "absol_hyperlane": "", // Hyperlane Development Program [ABS]
  "absol_pax": "", // Pax Magnifica, Bellum Gloriosum [ABS]
  "absol_sites": "", // Preservation of Historical Sites [ABS]
  "absol_limits": "", // Term Limits [ABS]
};

/** Promissory notes. */
const promissoryNote: LoreMap = {};

/** Public objectives. */
const publicObjective: LoreMap = {};

/** Secret objectives. */
const secretObjective: LoreMap = {};

/** Technologies. */
const technology: LoreMap = {
  "absol_techquantumcore": "", // Quantumcore [ABS]
};

/** Breakthroughs (Thunder's Edge). */
const breakthrough: LoreMap = {};

/** Faction abilities. */
const ability: LoreMap = {};

/** Attachments (planet tokens). */
const attachment: LoreMap = {};

/** Map features: anomalies, wormholes, borders and board tokens. */
const feature: LoreMap = {};

/** Faction units (flagships, mechs, unique ships/ground forces). */
const unit: LoreMap = {
  "plenaryorbital": "", // Plenary Orbital [ABS]
  "tyrantslament": "", // Tyrant's Lament [ABS]
};

/** Action cards. */
const actionCard: LoreMap = {
  "bribery": "\"We think that this initiative would spell disaster for the galaxy, not just the Creuss.\" Taivra said, quietly slipping Z'eu an envelope. \"Don't you agree?\"", // Bribery [BSP]
};

/** Relics. */
const relic: LoreMap = {
  "lightrailordnance": "A single sparkle was the only warning the Yin fleet had before a massive hole had been punched through the hull of the Van Hague.\nThen, searing light.", // Lightrail Ordnance [BSP]
  "absol_luxarchtreatise": "", // Luxarch Treatise [ABS]
  "absol_plenaryorbital": "", // Plenary Orbital [ABS]
  "absol_syncretone": "", // The Syncretone [ABS]
  "absol_tyrantslament": "", // Tyrant's Lament [ABS]
};

/** Exploration cards. */
const exploration: LoreMap = {
  "aw1": "Far beneath the storm-wracked seas, vast storage tanks drifted in the lightless depths.", // Abandoned Warehouses (1) [BSP]
  "aw2": "Looks like some smuggler hid their shipment of gerr root here and forgot to pick it up.", // Abandoned Warehouses (2) [BSP]
  "aw3": "Suffi An drifted into the derelict orbital and brushed her suited hand across the inner hatch controls. A light glowed, and she smiled. The stasis seals were still operational.", // Abandoned Warehouses (3) [BSP]
  "aw4": "The storage silos had been half buried in sand dunes, sealed enviro-doors hiding the stockpiles within.", // Abandoned Warehouses (4) [BSP]
  "frln1": "As part of the annexation agreement, local artisans would be well paid to lay the groundwork for military installations in the newly acquired territories.", // Freelancers (1) [BSP]
  "frln2": "Overseer Klix was known for hiring hundreds of freelancers and then \"forgetting\" to pay them once the bulk of the work was complete.", // Freelancers (2) [BSP]
  "frln3": "The Vexis Howlers were well-equipped with transports, powered armor, and even logistical support—everything a fledgling outpost needed to survive.", // Freelancers (3) [BSP]
};

/** Plot cards (Firmament / Obsidian). */
const plot: LoreMap = {};

/** Systems (map tiles). */
const system: LoreMap = {};

/** Planets. */
const planet: LoreMap = {};

export const PAX_LORE = {
  leader,
  agenda,
  promissoryNote,
  publicObjective,
  secretObjective,
  technology,
  breakthrough,
  ability,
  attachment,
  feature,
  unit,
  actionCard,
  relic,
  exploration,
  plot,
  system,
  planet,
} as const satisfies Record<LoreKind, LoreMap>;
