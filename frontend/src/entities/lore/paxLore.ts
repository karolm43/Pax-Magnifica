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
  "absol_affirmation": "The clerk read the clause twice before inking it into the Roll of Sovereign Rights: whoever held the throne would collect one sealed writ from every delegation each cycle. Muad Di Faruuq stacked the envelopes without opening a single one.", // Affimation of Divine Right [ABS]
  "absol_spending": "The appropriations window opened at the third bell, and the delegations queued along the vault corridor with their tax rolls in hand. \"Draw what your worlds are worth,\" the clerk said, \"and not a chit more.\"", // Discretionary Spending [ABS]
  "absol_emergency1": "An archive page ran the length of the lower corridor with a wax-sealed docket pressed to his chest. An hour after the lamps went out, the Speaker's staff opened the rotunda side door. \"The floor is not closed,\" he said, out of breath.", // Emergency Session [ABS]
  "absol_emergency2": "Only a handful of delegations remained in the rotunda as the Speaker's gavel came down again. The ushers had already begun stacking the unused voting slates when a clerk set one more sealed docket on the lectern.", // Emergency Session [ABS]
  "absol_emergency3": "A courier came in through the side gate with the new docket under a leather cover and would not set it down until the Speaker lifted her seal ring from the box. \"One more,\" she said, and broke the wax.", // Emergency Session [ABS]
  "absol_emergency4": "The gallery lamps were relit before dawn, and the pages carried fresh slates down every aisle. The Speaker turned the last sealed docket face up and waited for the chamber to wake.", // Emergency Session [ABS]
  "absol_hyperlane": "The navigators inked the new lane across three empty systems on the Core chart, and the first freighters cut their drives to drift through on momentum alone. A Letnev picket captain watched the convoy pass his bow and did not call the guns.", // Hyperlane Development Program [ABS]
  "absol_pax": "The ceasefire writs moved bench to bench before the Speaker finished the reading, each delegation passing its own to a rival across the aisle. Viscount Unlenn signed his without reading it and handed it to the Sol envoy.", // Pax Magnifica, Bellum Gloriosum [ABS]
  "absol_sites": "The foreman held up the new permit and read the fees aloud: one sealed writ of tribute for an industrial site, two for anything the survey charts marked cultural. Behind him the drills on the Emelpar dig had gone quiet.", // Preservation of Historical Sites [ABS]
  "absol_limits": "The clerk pinned the rotation list beside the Speaker's chair and struck through every name that had already held the gavel. When the next name was read, the former Speakers rose and left the floor to their replacements.", // Term Limits [ABS]
};

/** Promissory notes. */
const promissoryNote: LoreMap = {
  "antivirus": "PACKAGE 77-NULL ISSUED TO NON-NEKRO HULL. HOSTILE COMMAND CHANNELS JAMMED FOR ONE COMBAT CYCLE. PACKAGE RETURNS TO SOURCE ON EXPIRY. GRATITUDE NOT REQUIRED.", // Antivirus [BSP]
  "favor": "The delegate holding the Xxcha seal left her console dark through the whole debate and handed the clerk a folded slip before the count began. When the result was read, it matched the slip, and within the day one of her shipyards had laid a new keel.", // Political Favor [BSP]
  "ragh": "The governor's own space dock turned up over the new planet the next morning, towed across two systems by a Saar crew nobody had seen arrive. \"It moves if you know where to push,\" was all their foreman would say.", // Ragh's Call [BSP]
};

/** Public objectives. */
const publicObjective: LoreMap = {};

/** Secret objectives. */
const secretObjective: LoreMap = {};

/** Technologies. */
const technology: LoreMap = {
  "l4": "Letnev buyers pay in bullion and somehow leave with a little more than they paid. The exchange clerks on the other side of the counter have checked their scales every season since, and the scales are always right.", // L4 Disruptors [BSP]
  "absol_techquantumcore": "The gun platform had not been over the colony that morning. When the enemy landers came down, its crew overloaded the reactor, and the blast threw every lander back into orbit along with what was left of the platform.", // Quantumcore [ABS]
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
  "plenaryorbital": "The ring was raised to seat every delegation of the Lazax Plenary at once, and its berths still hold that many hulls. No outside delegation has ever delivered a writ aboard it.", // Plenary Orbital [ABS]
  "tyrantslament": "It takes no orders from any admiral or court. Fleets that chart a way around a dying star find the black hull already waiting on the far side.", // Tyrant's Lament [ABS]
};

/** Action cards. */
const actionCard: LoreMap = {
  "bribery": "\"We think that this initiative would spell disaster for the galaxy, not just the Creuss.\" Taivra said, quietly slipping Z'eu an envelope. \"Don't you agree?\"", // Bribery [BSP]
};

/** Relics. */
const relic: LoreMap = {
  "lightrailordnance": "A single sparkle was the only warning the Yin fleet had before a massive hole had been punched through the hull of the Van Hague.\nThen, searing light.", // Lightrail Ordnance [BSP]
  "absol_luxarchtreatise": "The brass-bound Treatise lay open on the admiral's plotting table, its margins crowded with the fleet orders of a war ten thousand years old. The admiral ran a finger down a Lazax supply route, then gave the order to throw the entire reserve fleet down it.", // Luxarch Treatise [ABS]
  "absol_plenaryorbital": "\"Every treaty of the Empire was signed beneath that ring,\" Elder Qanoj said, watching the Plenary settle into its new orbit. \"None of them was ever broken there.\"", // Plenary Orbital [ABS]
  "sigma_forgotten": "With the ability to access alternate realities, The Forgotten seemed to have a preference for those in which it remained undiscovered, at least for a few extra years.", // The Forgotten
  "absol_syncretone": "The Syncretone sat on the clerk's tray like a dropped button, and the tally board above the chamber jumped the moment the clerk entered it. Two days later, a Hacan convoy slipped through a Letnev blockade without a shot fired.", // The Syncretone [ABS]
  "absol_tyrantslament": "The Lazax's last emperor laid its keel after he had already lost the throne it was meant to mourn. When the court fled Mecatol, the *Tyrant's Lament* stayed behind. No decree written since has bound it.", // Tyrant's Lament [ABS]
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
