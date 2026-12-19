/**
 * Testy czystej walidacji doboru frakcji w setupie (`validateSetup`).
 *
 * Skupienie: reguła „max 1 wariant z rodziny frakcji" po stronie UI. Council Keleres
 * ma trzy warianty mentora (keleresm/keleresx/keleresa) będące JEDNĄ frakcją, więc
 * wybór dwóch z nich przez różnych graczy jest niedozwolony — tak samo jak dwa razy ten
 * sam `faction_id` (RULES.md 28.1; backend egzekwuje to przez `faction_family`).
 */

import { describe, it, expect } from "vitest";

import {
  applySeatFactions,
  assignPreferredColors,
  resolveRandomFactions,
  toNewGameRequest,
  useSetupStore,
  validateSetup,
  type SetupSlot,
  type PlayerColor,
  RANDOM_FACTION,
  AVAILABLE_COLORS,
} from "./useSetupStore";
import type { FactionInfo } from "@/api/useNewGame";
import { useSettingsStore } from "@/state/appStore";
import { familyOfVariant, variantMentor } from "./factionVariants";

/** Minimalny slot gracza o poprawnej (unikalnej) barwie — frakcja do nadpisania. */
function slot(factionId: string, color: PlayerColor): SetupSlot {
  return {
    name: "",
    color,
    seat: AVAILABLE_COLORS.indexOf(color),
    factionId,
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
  };
}

// `validateSetup` woła też walidację technologii startowych; Keleres ma odroczony
// wybór (pomijany), a dla zwykłych frakcji pusta mapa daje amount=0 (brak wymagań).
const NO_FACTION_DATA = new Map<string, FactionInfo>();

describe("validateSetup — dobór frakcji (rodzina Keleres)", () => {
  it("odrzuca dwa RÓŻNE warianty Keleres u różnych graczy", () => {
    const slots = [
      slot("keleresm", AVAILABLE_COLORS[0]),
      slot("keleresx", AVAILABLE_COLORS[1]),
    ];
    expect(validateSetup(slots, NO_FACTION_DATA)).toMatch(/duplicated/i);
  });

  it("odrzuca dwa razy ten sam wariant Keleres", () => {
    const slots = [
      slot("keleresm", AVAILABLE_COLORS[0]),
      slot("keleresm", AVAILABLE_COLORS[1]),
    ];
    expect(validateSetup(slots, NO_FACTION_DATA)).toMatch(/duplicated/i);
  });

  it("dopuszcza jeden wariant Keleres obok innej frakcji", () => {
    const slots = [
      slot("keleresm", AVAILABLE_COLORS[0]),
      slot("sol", AVAILABLE_COLORS[1]),
    ];
    expect(validateSetup(slots, NO_FACTION_DATA)).toBeNull();
  });

  it("dopuszcza Keleres obok graczy losujących frakcję", () => {
    const slots = [
      slot("keleresx", AVAILABLE_COLORS[0]),
      slot(RANDOM_FACTION, AVAILABLE_COLORS[1]),
      slot(RANDOM_FACTION, AVAILABLE_COLORS[2]),
    ];
    expect(validateSetup(slots, NO_FACTION_DATA)).toBeNull();
  });

  it("nadal odrzuca duplikat zwykłej frakcji (nie-wariantu)", () => {
    const slots = [
      slot("sol", AVAILABLE_COLORS[0]),
      slot("sol", AVAILABLE_COLORS[1]),
    ];
    expect(validateSetup(slots, NO_FACTION_DATA)).toMatch(/duplicated/i);
  });
});

describe("kolory i miejsca", () => {
  const factions = new Map<string, FactionInfo>([
    ["sol", { id: "sol", preferred_colours: ["blu", "azr"] } as FactionInfo],
    ["hacan", { id: "hacan", preferred_colours: ["blu", "org"] } as FactionInfo],
  ]);

  it("paleta zawiera kolory specjalne i split", () => {
    expect(AVAILABLE_COLORS).toEqual(expect.arrayContaining(["rbw", "splitred", "nea"]));
    expect(new Set(AVAILABLE_COLORS).size).toBe(AVAILABLE_COLORS.length);
  });

  it("assignPreferredColors daje pierwszy wolny kolor preferowany i bez duplikatów", () => {
    const slots = [slot("sol", "red"), slot("hacan", "grn"), slot(RANDOM_FACTION, "blu")];
    const result = assignPreferredColors(slots, factions);
    expect(result.map((s) => s.color)).toEqual(["blu", "org", expect.any(String)]);
    expect(new Set(result.map((s) => s.color)).size).toBe(3);
    // Gracz z losową frakcją traci zajęty kolor, ale dostaje wolny.
    expect(result[2].color).not.toBe("blu");
    expect(result[2].color).not.toBe("org");
  });

  it("swapSeat zamienia miejsca zamiast tworzyć duplikat", () => {
    useSetupStore.getState().reset();
    useSetupStore.getState().swapSeat(0, 3);
    const seats = useSetupStore.getState().slots.map((s) => s.seat);
    expect(seats[0]).toBe(3);
    expect(seats[3]).toBe(0);
    expect(new Set(seats).size).toBe(seats.length);
  });

  it("odrzuca zduplikowane miejsca", () => {
    const a = slot("sol", "red");
    const b = { ...slot("hacan", "blu"), seat: a.seat };
    expect(validateSetup([a, b], NO_FACTION_DATA)).toMatch(/seat/i);
  });

  it("toNewGameRequest wysyła home_position wybranego miejsca", () => {
    const a = { ...slot("sol", "red"), seat: 2 };
    const request = toNewGameRequest([a], "", NO_FACTION_DATA, ["301", "304", "307"]);
    expect(request.players[0].home_position).toBe("307");
    expect(request.players[0].color).toBe("red");
  });

  it("toNewGameRequest carries the PAX switch and the shard copies", () => {
    const a = slot("sol", "red");
    const pax = toNewGameRequest([a], "", NO_FACTION_DATA, undefined, true, 2);
    expect(pax.pax).toBe(true);
    expect(pax.pax_shard_copies).toBe(2);
    const official = toNewGameRequest([a], "", NO_FACTION_DATA);
    expect(official.pax).toBe(false);
    expect(official.pax_shard_copies).toBeUndefined();
  });
});

describe("resolveRandomFactions", () => {
  const f = (id: string, extra: Partial<FactionInfo> = {}) =>
    ({
      id,
      name: id,
      starting_tech_amount: 0,
      starting_tech_options: [],
      ...extra,
    }) as FactionInfo;
  const pool = [
    f("sol"),
    f("hacan"),
    f("winnu", { starting_tech_amount: 1, starting_tech_options: ["a", "b", "c"] }),
    f("keleresm"),
    f("keleresx"),
  ];

  it("losuje unikalne frakcje bez ruszania jawnych wyborów", () => {
    const slots = [slot("sol", "red"), slot(RANDOM_FACTION, "blu"), slot(RANDOM_FACTION, "grn")];
    const out = resolveRandomFactions(slots, pool, () => 0);
    expect(out[0].factionId).toBe("sol");
    const ids = out.map((s) => s.factionId);
    expect(ids).not.toContain(RANDOM_FACTION);
    expect(new Set(ids).size).toBe(3);
  });

  it("nie ustawia już wyboru technologii startowych w slocie (T-0595)", () => {
    const out = resolveRandomFactions([slot(RANDOM_FACTION, "red")], [pool[2]], () => 0);
    expect(out[0].factionId).toBe("winnu");
    expect(out[0]).not.toHaveProperty("startingTech");
  });

  it("nie bierze dwóch wariantów Keleres", () => {
    const slots = [slot(RANDOM_FACTION, "red"), slot(RANDOM_FACTION, "blu")];
    const out = resolveRandomFactions(slots, [pool[3], pool[4]], () => 0);
    expect(out[0].factionId).toBe("keleresm");
    expect(out[1].factionId).toBe(RANDOM_FACTION);
  });

  it("najpierw losuje frakcje zrobione w silniku, potem resztę", () => {
    const factions = [f("sol"), f("hacan", { implemented: true }), f("winnu")];
    const slots = [slot(RANDOM_FACTION, "red"), slot(RANDOM_FACTION, "blu")];
    const out = resolveRandomFactions(slots, factions, () => 0);
    expect(out[0].factionId).toBe("hacan");
    expect(out[1].factionId).toBe("sol");
  });
});

describe("starting technologies moved to the game setup (T-0595)", () => {
  const winnu = {
    id: "winnu",
    name: "The House Winnu",
    starting_tech_amount: 1,
    starting_tech_options: ["amd", "gd"],
  } as unknown as FactionInfo;
  const factionById = new Map([["winnu", winnu]]);

  it("validateSetup no longer blocks on an unchosen starting technology", () => {
    expect(validateSetup([slot("winnu", "red")], factionById)).toBeNull();
  });

  it("toNewGameRequest no longer sends starting_tech (legacy slot included)", () => {
    const legacy = { ...slot("winnu", "red"), startingTech: ["amd"] } as unknown as SetupSlot;
    const request = toNewGameRequest([legacy], "", factionById);
    expect(request.players[0]).not.toHaveProperty("starting_tech");
  });
});

describe("resolveRandomFactions — The Tribunii (RULES.md 62.25)", () => {
  /**
   * Deterministic RNG for the seeded multi-player draws (mulberry32). `resolveRandomFactions`
   * takes the generator as a parameter, so tests never depend on `Math.random`.
   */
  function seeded(seed: number): () => number {
    let state = seed >>> 0;
    return () => {
      state = (state + 0x6d2b79f5) >>> 0;
      let t = state;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const faction = (id: string, name: string) =>
    ({ id, name, ...({} as Partial<FactionInfo>) }) as FactionInfo;

  // Names exactly as `/factions` serves them (assets/data/factions/*.json through
  // StaticDataRegistry): the mentor's id is the lower-cased suffix after " - ".
  const FACTIONS: FactionInfo[] = [
    faction("mentak", "The Mentak Coalition"),
    faction("xxcha", "The Xxcha Kingdom"),
    faction("argent", "The Argent Flight"),
    faction("keleresm", "The Council Keleres - Mentak"),
    faction("keleresx", "The Council Keleres - Xxcha"),
    faction("keleresa", "The Council Keleres - Argent"),
    faction("sol", "The Federation of Sol"),
    faction("hacan", "The Emirates of Hacan"),
    faction("jolnar", "The Universities of Jol-Nar"),
    faction("letnev", "The Barony of Letnev"),
    faction("saar", "The Clan of Saar"),
  ];
  /** Variant id → the faction it is the hero of. Cross-checks the data in `variantMentor`. */
  const MENTOR: Record<string, string> = {
    keleresm: "mentak",
    keleresx: "xxcha",
    keleresa: "argent",
  };
  const byId = (id: string) => FACTIONS.find((faction) => faction.id === id)!;
  const seats = (count: number) =>
    Array.from({ length: count }, (_, i) => slot(RANDOM_FACTION, AVAILABLE_COLORS[i]));
  const assertNoClash = (ids: string[]) => {
    for (const id of ids) {
      const mentor = MENTOR[id];
      if (mentor !== undefined) expect(ids).not.toContain(mentor);
    }
  };

  it("variantMentor reads the mentor from the faction name, not a table of its own", () => {
    expect(variantMentor(byId("keleresm"), FACTIONS)).toBe("mentak");
    expect(variantMentor(byId("keleresx"), FACTIONS)).toBe("xxcha");
    expect(variantMentor(byId("keleresa"), FACTIONS)).toBe("argent");
    // A plain faction has no mentor, a variant whose suffix resolves to nobody has none
    // either, and a variant without the "<family> - <mentor>" name is not guessed.
    expect(variantMentor(byId("mentak"), FACTIONS)).toBeNull();
    expect(variantMentor(byId("keleresm"), [byId("keleresm")])).toBeNull();
    expect(variantMentor({ id: "keleresm", name: "The Council Keleres" }, FACTIONS)).toBeNull();
  });

  for (const [variant, mentor] of Object.entries(MENTOR)) {
    it(`never seats ${variant} next to its hero ${mentor} (variant drawn first)`, () => {
      const slots = seats(2);
      const out = resolveRandomFactions(
        slots,
        [variant, mentor, "sol", "hacan"].map(byId),
        () => 0,
      );
      const ids = out.map((s) => s.factionId);
      expect(ids[0]).toBe(variant);
      // The seated variant claims its hero: the second player must not draw it.
      expect(ids[1]).not.toBe(mentor);
      expect(ids).not.toContain(RANDOM_FACTION);
      assertNoClash(ids);
    });

    it(`switches ${variant} to a sibling when its hero ${mentor} already plays (hero drawn first)`, () => {
      const siblings = Object.keys(MENTOR).filter((id) => id !== variant);
      const slots = seats(2);
      const out = resolveRandomFactions(
        slots,
        [mentor, variant, ...siblings, "sol", "hacan"].map(byId),
        () => 0,
      );
      const ids = out.map((s) => s.factionId);
      expect(ids[0]).toBe(mentor);
      // Keleres still enters the game, with the hero of an unused faction.
      expect(familyOfVariant(ids[1])).toBe("keleres");
      expect(MENTOR[ids[1]]).not.toBe(mentor);
      assertNoClash(ids);
    });
  }

  it.each(Object.keys(MENTOR))("keeps the drawn %s when its hero is free", (variant) => {
    // All siblings are available too: the draw decides, not the order of the family.
    const pool = [variant, ...Object.keys(MENTOR).filter((id) => id !== variant), "sol"].map(byId);
    const [seat] = resolveRandomFactions(seats(1), [...pool, ...Object.values(MENTOR).map(byId)], () => 0);
    expect(seat.factionId).toBe(variant);
  });

  it("an explicitly picked variant keeps its hero out of the random draw", () => {
    const slots = [slot("keleresm", "red"), slot(RANDOM_FACTION, "blu")];
    for (const seed of [0, 1, 2, 7, 42]) {
      const ids = resolveRandomFactions(slots, FACTIONS, seeded(seed)).map((s) => s.factionId);
      expect(ids[0]).toBe("keleresm");
      expect(ids).not.toContain("mentak");
      assertNoClash(ids);
    }
  });

  it("an explicitly picked hero never shares the game with its variant", () => {
    const slots = [
      slot("mentak", "red"),
      slot(RANDOM_FACTION, "blu"),
      slot(RANDOM_FACTION, "grn"),
    ];
    for (const seed of [0, 1, 2, 7, 42]) {
      const ids = resolveRandomFactions(slots, FACTIONS, seeded(seed)).map((s) => s.factionId);
      expect(ids[0]).toBe("mentak");
      expect(ids).not.toContain("keleresm");
      assertNoClash(ids);
    }
  });

  it("200 seeded draws for 6 players never seat a variant next to its hero", () => {
    let keleresSeats = 0;
    for (let seed = 1; seed <= 200; seed++) {
      const ids = resolveRandomFactions(seats(6), FACTIONS, seeded(seed)).map(
        (s) => s.factionId,
      );
      expect(ids).not.toContain(RANDOM_FACTION);
      expect(new Set(ids).size).toBe(6);
      assertNoClash(ids);
      keleresSeats += ids.filter((id) => MENTOR[id] !== undefined).length;
    }
    // "Done when": Keleres is still drawable — the fix must not remove it from the game.
    expect(keleresSeats).toBeGreaterThan(0);
  });
});

describe("losowa mapa (RANDOM_MAP)", () => {
  it("jest poprawna w walidacji i mapuje się na random_map", async () => {
    const { RANDOM_MAP, validateMapString, toNewGameRequest } = await import("./useSetupStore");
    expect(validateMapString(RANDOM_MAP)).toBeNull();
    const req = toNewGameRequest([], RANDOM_MAP, new Map());
    expect(req.random_map).toBe(true);
    expect(req.map_string).toBeUndefined();
  });
});

describe("gotowa mapa z domami (applySeatFactions)", () => {
  const SEATS = ["nekro", "cabal", null, null, null, null];
  const at = (seat: number, factionId = RANDOM_FACTION): SetupSlot => ({
    ...slot(factionId, AVAILABLE_COLORS[seat]),
    seat,
  });

  it("gracz na domu dostaje jego frakcję, jawny wybór spoza mapy zostaje", () => {
    const next = applySeatFactions([at(0), at(1, "sol"), at(2)], SEATS);
    expect(next.map((s) => s.factionId)).toEqual(["nekro", "sol", RANDOM_FACTION]);
  });

  it("frakcja jedzie z miejscem: przesiadka zmienia frakcję, miejsce bez domu = Random", () => {
    const next = applySeatFactions([at(1, "nekro"), at(2, "cabal")], SEATS);
    expect(next.map((s) => s.factionId)).toEqual(["cabal", RANDOM_FACTION]);
  });

  it("jest idempotentna (ta sama referencja slotu bez zmian)", () => {
    const once = applySeatFactions([at(0)], SEATS);
    expect(applySeatFactions(once, SEATS)[0]).toBe(once[0]);
  });
});

describe("lobby settings (T-0473)", () => {
  const settings = {
    vpsToWin: 12 as const,
    speakerIndex: 1,
    undoPolicy: "host" as const,
    clock: { preset: "blitz" as const, customMinutes: 120, customIncrementSeconds: 60 },
  };

  it("resolveRandomFactions honours the pool (draw only, explicit picks stay)", () => {
    const f = (id: string) =>
      ({ id, name: id, starting_tech_amount: 0, starting_tech_options: [] }) as unknown as FactionInfo;
    const factions = [f("sol"), f("hacan"), f("winnu")];
    const slots = [slot("winnu", "red"), slot(RANDOM_FACTION, "blu"), slot(RANDOM_FACTION, "grn")];
    const out = resolveRandomFactions(slots, factions, () => 0, ["sol", "hacan"]);
    expect(out[0].factionId).toBe("winnu"); // explicit pick outside the pool stays
    expect(out.map((s) => s.factionId)).toEqual(["winnu", "sol", "hacan"]);
    // A pool smaller than the Random seats leaves the rest Random (backend draws later).
    const short = resolveRandomFactions(slots, factions, () => 0, ["sol"]);
    expect(short[1].factionId).toBe("sol");
    expect(short[2].factionId).toBe(RANDOM_FACTION);
  });

  it("rollRandomFactions draws from the store's faction pool", () => {
    useSetupStore.getState().reset();
    useSetupStore.getState().setPlayerCount(2);
    useSetupStore.getState().setFactionPool(["hacan"]);
    const factions = [
      { id: "sol", name: "sol", starting_tech_amount: 0, starting_tech_options: [] } as unknown as FactionInfo,
      { id: "hacan", name: "hacan", starting_tech_amount: 0, starting_tech_options: [] } as unknown as FactionInfo,
    ];
    useSetupStore.getState().rollRandomFactions(factions, () => 0);
    expect(useSetupStore.getState().slots.map((s) => s.factionId)).toEqual([
      "hacan",
      RANDOM_FACTION,
    ]);
  });

  it("toNewGameRequest carries VP, speaker, undo policy and clock exactly as chosen", () => {
    const a = slot("sol", "red");
    const b = slot("hacan", "blu");
    const request = toNewGameRequest([a, b], "", NO_FACTION_DATA, undefined, false, 3, settings);
    expect(request.vps_to_win).toBe(12);
    expect(request.speaker_index).toBe(1); // request order, per T-0467
    expect(request.undo_policy).toBe("host");
    expect(request.chess_clock).toEqual({ total_minutes: 60, increment_seconds: 30 });
  });

  it("clock Off is omitted from the request; random speaker is omitted too", () => {
    const request = toNewGameRequest([slot("sol", "red")], "", NO_FACTION_DATA, undefined, false, 3, {
      ...settings,
      speakerIndex: null,
      clock: { preset: "off", customMinutes: 120, customIncrementSeconds: 60 },
    });
    expect(request.chess_clock).toBeUndefined();
    expect(JSON.stringify(request)).not.toContain("chess_clock");
    expect(request.speaker_index).toBeUndefined();
    expect(request.vps_to_win).toBe(12);
  });

  it("defaults without settings: 10 VP, everyone undo, no fixed speaker", () => {
    const request = toNewGameRequest([slot("sol", "red")], "", NO_FACTION_DATA);
    expect(request.vps_to_win).toBe(10);
    expect(request.undo_policy).toBe("everyone");
    expect(request.speaker_index).toBeUndefined();
    expect(request.chess_clock).toBeUndefined();
  });

  it("custom clock is clamped to the backend ranges (1-1440 min, 0-3600 s)", () => {
    const request = toNewGameRequest([slot("sol", "red")], "", NO_FACTION_DATA, undefined, false, 3, {
      clock: { preset: "custom", customMinutes: 5000, customIncrementSeconds: -5 },
    });
    expect(request.chess_clock).toEqual({ total_minutes: 1440, increment_seconds: 0 });
  });

  it("setters validate and reset restores the lobby defaults", () => {
    const store = useSetupStore.getState();
    store.reset();
    store.setVpsToWin(14);
    store.setSpeakerIndex(2.9);
    store.setUndoPolicy("off");
    store.setClock({ preset: "custom", customMinutes: 45 });
    store.setFactionPool(["sol", "sol", "hacan"]);
    store.setDrawTwo(true);
    let state = useSetupStore.getState();
    expect(state.vpsToWin).toBe(14);
    expect(state.speakerIndex).toBe(2);
    expect(state.undoPolicy).toBe("off");
    expect(state.clock).toEqual({ preset: "custom", customMinutes: 45, customIncrementSeconds: 60 });
    expect(state.factionPool).toEqual(["sol", "hacan"]);
    expect(state.drawTwo).toBe(true);

    store.reset();
    state = useSetupStore.getState();
    expect(state.vpsToWin).toBe(10);
    expect(state.speakerIndex).toBeNull();
    expect(state.undoPolicy).toBe("everyone");
    expect(state.clock.preset).toBe("off");
    expect(state.factionPool).toBeNull();
    expect(state.drawTwo).toBe(false);
  });
});

describe("PAX remembered choice (T-0743)", () => {
  it("setPax writes the remembered default so reset keeps the choice", () => {
    useSettingsStore.getState().updateSettings({ paxDefault: false });
    useSetupStore.getState().reset();
    try {
      useSetupStore.getState().setPax(true);
      expect(useSettingsStore.getState().settings.paxDefault).toBe(true);
      useSetupStore.getState().reset();
      expect(useSetupStore.getState().pax).toBe(true);
    } finally {
      useSetupStore.getState().setPax(false);
      expect(useSettingsStore.getState().settings.paxDefault).toBe(false);
    }
  });
});

describe("swapPlayers", () => {
  it("zamienia całe sloty (osoba zachowuje miejsce, zmienia numer)", () => {
    useSetupStore.getState().reset();
    useSetupStore.getState().updateSlot(0, { name: "Ala" });
    const seat0 = useSetupStore.getState().slots[0].seat;
    useSetupStore.getState().swapPlayers(0, 1);
    const { slots } = useSetupStore.getState();
    expect(slots[1].name).toBe("Ala");
    expect(slots[1].seat).toBe(seat0);
  });
});
