/*
 * T-0479 attempt 3: `keyMomentCaption` pinned byte-identical to HEAD's
 * KeyMomentStage strings. Table-driven over EVERY kind and variant — hero,
 * custodians, fracture (roll / Al'raith), breakthrough, converter, wormhole
 * (token placed / token moved / unit-carried), tether (placed / moved),
 * tide (with card / coexistence) / dive, ralnel (both fx), obsidian
 * (base / 1 puppet / many puppets), crimson (every fx, incl. breachopen
 * active — the ignite line — and inactive) and signature. Display names are
 * injected stubs; the words under test are the helper's own.
 */
import { describe, expect, it } from "vitest";
import {
  ALRAITH,
  keyMomentCaption,
  type KeyMoment,
  type KeyMomentCaptionNames,
} from "./keyMoments";

const NAMES: KeyMomentCaptionNames = {
  planetName: (id) => ({ mallice: "Mallice", meer: "Meer", meer2: "New Meer" })[id] ?? id,
  leaderName: (id) => ({ solhero: "Adriana Kane" })[id] ?? id,
  breakthroughName: (id) => (id === "hacanbt" ? "The Crown of Emelpar" : null),
  wormholeName: () => "Alpha wormhole token",
  ownerName: "Ann",
};

type Case = {
  name: string;
  moment: KeyMoment;
  names?: KeyMomentCaptionNames;
  expected: { eyebrow: string; title: string; detail: string };
};

const CASES: Case[] = [
  {
    name: "hero (leader + owner names)",
    moment: { kind: "hero", seq: 1, player: "p1", leaderId: "solhero" },
    names: NAMES,
    expected: { eyebrow: "Hero unleashed", title: "Adriana Kane", detail: "Ann" },
  },
  {
    name: "hero (no resolvers: id + empty detail)",
    moment: { kind: "hero", seq: 1, player: "p1", leaderId: "solhero" },
    expected: { eyebrow: "Hero unleashed", title: "solhero", detail: "" },
  },
  {
    name: "custodians",
    moment: { kind: "custodians", seq: 1, player: "p1" },
    expected: {
      eyebrow: "Mecatol Rex",
      title: "The Custodians stand down",
      detail: "Custodians token removed · +1 victory point",
    },
  },
  {
    name: "fracture by roll",
    moment: { kind: "fracture", seq: 1, player: "p1" },
    expected: { eyebrow: "Thunder's Edge", title: "The Fracture", detail: "has entered play" },
  },
  {
    name: "fracture via Al'raith Ix Ianovar",
    moment: { kind: "fracture", seq: 1, player: "p1", via: ALRAITH },
    expected: {
      eyebrow: "Al'raith Ix Ianovar",
      title: "The Fracture",
      detail: "enters play without a roll",
    },
  },
  {
    name: "breakthrough (resolver name)",
    moment: { kind: "breakthrough", seq: 1, player: "p1", breakthroughId: "hacanbt" },
    names: NAMES,
    expected: { eyebrow: "Breakthrough", title: "The Crown of Emelpar", detail: "Ann" },
  },
  {
    name: "breakthrough (no resolver: fallback title)",
    moment: { kind: "breakthrough", seq: 1, player: "p1", breakthroughId: "unknownbt" },
    expected: { eyebrow: "Breakthrough", title: "Breakthrough", detail: "" },
  },
  {
    name: "converter (planet + relic names)",
    moment: { kind: "converter", seq: 1, player: "p1", planet: "mallice", position: "36" },
    names: { ...NAMES, relicName: "Stellar Converter" },
    expected: { eyebrow: "Relic", title: "Stellar Converter", detail: "Mallice is destroyed" },
  },
  {
    name: "converter (default relic name, raw planet id)",
    moment: { kind: "converter", seq: 1, player: "p1", planet: "mallice", position: "36" },
    expected: { eyebrow: "Relic", title: "Stellar Converter", detail: "mallice is destroyed" },
  },
  {
    name: "wormhole token opened",
    moment: { kind: "wormhole", seq: 1, player: "p1", token: "creussalpha", position: "205", from: null },
    names: NAMES,
    expected: {
      eyebrow: "Creuss wormhole",
      title: "Alpha wormhole token",
      detail: "Opened in a system",
    },
  },
  {
    name: "wormhole token moved",
    moment: { kind: "wormhole", seq: 1, player: "p1", token: "creussbeta", position: "205", from: "104" },
    names: NAMES,
    expected: {
      eyebrow: "Creuss wormhole",
      title: "Alpha wormhole token",
      detail: "Moved to a new system",
    },
  },
  {
    name: "unit wormhole (not a token: suffix stripped, moves with the ship)",
    moment: { kind: "wormhole", seq: 1, player: "p1", token: "whdelta", position: "205", from: "104" },
    names: NAMES,
    expected: { eyebrow: "Creuss wormhole", title: "Alpha wormhole", detail: "Moves with the ship" },
  },
  {
    name: "tether placed",
    moment: { kind: "tether", seq: 1, player: "p1", a: "1", b: "2", from: null },
    expected: {
      eyebrow: "Empyrean breakthrough",
      title: "Void Tether",
      detail: "Placed on a border — other players no longer treat these systems as adjacent",
    },
  },
  {
    name: "tether moved",
    moment: { kind: "tether", seq: 1, player: "p1", a: "1", b: "2", from: ["3", "4"] },
    expected: {
      eyebrow: "Empyrean breakthrough",
      title: "Void Tether",
      detail: "Moved to a new border — other players no longer treat these systems as adjacent",
    },
  },
  {
    name: "tide with ocean card",
    moment: { kind: "tide", seq: 1, player: "p1", position: "18", planet: "meer", card: "meer2" },
    names: NAMES,
    expected: { eyebrow: "Oceanbound", title: "New Meer", detail: "Coexisting on Meer" },
  },
  {
    name: "tide without card (coexistence)",
    moment: { kind: "tide", seq: 1, player: "p1", position: "18", planet: "meer", card: null },
    names: NAMES,
    expected: { eyebrow: "Oceanbound", title: "Coexistence", detail: "Coexisting on Meer" },
  },
  {
    name: "dive (Eanautic returns home)",
    moment: { kind: "dive", seq: 1, player: "p1", from: "18", to: "36" },
    expected: {
      eyebrow: "Eanautic",
      title: "Returns home",
      detail: "The mech and its infantry dive back to their home system",
    },
  },
  {
    name: "crimson breachopen active (the ignite line, HEAD's `placed`)",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "breachopen", position: "205", side: "active", count: 1 },
    expected: {
      eyebrow: "Breach",
      title: "A breach opens",
      detail: "All systems that contain active breaches are adjacent",
    },
  },
  {
    name: "crimson breachopen inactive",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "breachopen", position: "205", side: "inactive", count: 1 },
    expected: {
      eyebrow: "Breach",
      title: "A breach opens",
      detail: "Inactive: it does not link systems yet",
    },
  },
  {
    name: "crimson breachopen side unknown (null reads inactive)",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "breachopen", position: "205", side: null, count: 1 },
    expected: {
      eyebrow: "Breach",
      title: "A breach opens",
      detail: "Inactive: it does not link systems yet",
    },
  },
  {
    name: "crimson breachignite",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "breachignite", position: "205", side: "active", count: 1 },
    expected: {
      eyebrow: "Incursion",
      title: "The breach is active",
      detail: "All systems that contain active breaches are adjacent",
    },
  },
  {
    name: "crimson breachquiet",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "breachquiet", position: "205", side: "inactive", count: 1 },
    expected: {
      eyebrow: "Incursion",
      title: "The breach falls silent",
      detail: "It no longer links systems",
    },
  },
  {
    name: "crimson breachseal",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "breachseal", position: "205", side: null, count: 1 },
    expected: {
      eyebrow: "Incursion",
      title: "The breach is sealed",
      detail: "It returns to the reinforcements",
    },
  },
  {
    name: "crimson sever",
    moment: { kind: "crimson", seq: 1, player: "p1", fx: "sever", position: "205", side: null, count: 1 },
    expected: {
      eyebrow: "Sever",
      title: "The wormholes are cut",
      detail: "Wormholes in this system have no effect during movement",
    },
  },
  {
    name: "ralnel survival",
    moment: { kind: "ralnel", seq: 1, player: "p1", fx: "survival", position: "205", from: null, count: 1 },
    expected: {
      eyebrow: "Survival Instinct",
      title: "Ships answer the alarm",
      detail: "Moved in from an adjacent system",
    },
  },
  {
    name: "ralnel dispatch",
    moment: { kind: "ralnel", seq: 1, player: "p1", fx: "dispatch", position: "205", from: null, count: 1 },
    expected: {
      eyebrow: "Last Dispatch",
      title: "A parting shot",
      detail: "The retreating flagship destroys a ship without SUSTAIN DAMAGE",
    },
  },
  {
    name: "obsidian orchestra (no puppets: base line only)",
    moment: { kind: "obsidian", seq: 1, player: "p1", fx: "orchestra", position: "96", puppets: [] },
    expected: {
      eyebrow: "The Blade's Orchestra",
      title: "The puppets take the stage",
      detail: "Every plot is revealed · marionette strings to each puppeted home",
    },
  },
  {
    name: "obsidian orchestra (one puppet)",
    moment: { kind: "obsidian", seq: 1, player: "p1", fx: "orchestra", position: "96", puppets: ["1"] },
    expected: {
      eyebrow: "The Blade's Orchestra",
      title: "The puppets take the stage",
      detail: "Every plot is revealed · marionette strings to each puppeted home · 1 puppet on the strings",
    },
  },
  {
    name: "obsidian orchestra (many puppets)",
    moment: { kind: "obsidian", seq: 1, player: "p1", fx: "orchestra", position: "96", puppets: ["1", "2", "3"] },
    expected: {
      eyebrow: "The Blade's Orchestra",
      title: "The puppets take the stage",
      detail: "Every plot is revealed · marionette strings to each puppeted home · 3 puppets on the strings",
    },
  },
  {
    name: "signature (component tail prettified)",
    moment: {
      kind: "signature",
      seq: 1,
      player: "p1",
      ability: "abilities:star_forge",
      positions: [],
      planets: [],
      units: [],
      victim: null,
      lost: null,
    },
    names: NAMES,
    expected: { eyebrow: "Signature ability", title: "Star Forge", detail: "Ann" },
  },
];

describe("keyMomentCaption (T-0479 attempt 3: HEAD strings, byte-identical)", () => {
  it.each([["sundered", "Sundered"], ["mirrorswap", "Ahk Ravin"]] as const)(
    "does not credit the target of %s on the saga cover", (boardMark, title) => {
      expect(keyMomentCaption({
        kind: "signature", seq: 1, player: "p1", boardMark, ability: `moment:${boardMark}`,
        positions: [], planets: [], units: [], victim: boardMark === "sundered" ? "p1" : null, lost: null,
      }, NAMES)).toEqual({ eyebrow: "Signature ability", title, detail: "" });
    },
  );

  it.each([
    ["breakthroughs:deepwroughtbt", "Visionaria Select"],
    ["technologies:parasite-obs", "Neural Parasite"],
    ["technologies:subatomic", "Subatomic Splicer"],
  ])("uses the component name on the saga cover for %s", (ability, title) => {
    expect(keyMomentCaption({
      kind: "signature", seq: 1, player: "p1", ability, positions: [], planets: [], units: [], victim: null, lost: null,
    }).title).toContain(title);
  });

  it.each(CASES)("$name", ({ moment, names, expected }) => {
    expect(keyMomentCaption(moment, names)).toEqual(expected);
  });
});
