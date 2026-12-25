import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import { momentsForEntry, phaseNotice, phaseSweep } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind: ActivityEntry["activity"]["kind"] = "tactical"): ActivityEntry {
  return {
    seq: 7,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "component.use",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 2,
      phase: "action",
      facts,
    },
  };
}

const isHero = (id: string) => id.endsWith("hero");

describe("momentsForEntry (RULES.md 64)", () => {
  it("bohater purge'owany = moment bohatera; agent/commander nie", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "arborechero", detail: "purged" }),
      fact({ type: "leader", player_id: "p1", value: "arborecagent", detail: "exhausted" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      { kind: "hero", seq: 7, player: "p1", leaderId: "arborechero" },
    ]);
  });

  it("efekt leaders:<bohater> + purge = jeden moment", () => {
    const e = entry([
      fact({ type: "effect", player_id: "p1", value: "leaders:letnevhero", detail: "round" }),
      fact({ type: "leader", player_id: "p1", value: "letnevhero", detail: "purged" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      { kind: "hero", seq: 7, player: "p1", leaderId: "letnevhero" },
    ]);
  });

  it("Nova Seed: wymieniony kafel jedzie z momentem bohatera (stary kafel do wybuchu)", () => {
    const e = entry([
      fact({ type: "tile_replaced", value: "305", detail: "26>81" }),
      fact({ type: "leader", player_id: "p1", value: "muaathero", detail: "purged" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      { kind: "hero", seq: 7, player: "p1", leaderId: "muaathero", replaced: [{ position: "305", from: "26" }] },
    ]);
  });

  it("Geoform: bohater dołączony do planety (bez purge) = moment z planetą", () => {
    const e = entry([
      fact({ type: "attached", value: "titanshero", detail: "elysium" }),
      fact({ type: "attached", value: "dmz", detail: "elysium" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      { kind: "hero", seq: 7, player: "p1", leaderId: "titanshero", planets: ["elysium"] },
    ]);
  });

  it("fakty area: miejsca działania bohatera (własne vs rywali)", () => {    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "solhero", detail: "purged" }),
      fact({ type: "area", player_id: "p1", value: "101", detail: "token_removed" }),
      fact({ type: "area", player_id: "p2", value: "102", detail: "loss" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      {
        kind: "hero",
        seq: 7,
        player: "p1",
        leaderId: "solhero",
        areas: [
          { position: "101", self: true, kind: "token_removed" },
          { position: "102", self: false, kind: "loss" },
        ],
      },
    ]);
  });

  it("hero_planet facts with a count: the planets and the number of infantry really placed", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "yinhero", detail: "purged" }),
      fact({ type: "hero_planet", player_id: "p1", value: "arinam", delta: 2 }),
      fact({ type: "hero_planet", player_id: "p1", value: "meer", delta: 1 }),
      fact({ type: "hero_planet", player_id: "p1", value: "arinam", delta: 2 }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      {
        kind: "hero",
        seq: 7,
        player: "p1",
        leaderId: "yinhero",
        planets: ["arinam", "meer"],
        heroUnits: { arinam: 2, meer: 1 },
      },
    ]);
  });

  it("hero_ship facts name the ships the hero really moved, base type after base type", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "l1z1xhero", detail: "purged" }),
      fact({ type: "hero_ship", player_id: "p1", value: "flagship", delta: 1 }),
      fact({ type: "hero_ship", player_id: "p1", value: "dreadnought", delta: 2 }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      {
        kind: "hero",
        seq: 7,
        player: "p1",
        leaderId: "l1z1xhero",
        heroShips: { flagship: 1, dreadnought: 2 },
      },
    ]);
  });

  it("Rin's swaps: one card per `tech` fact of the hero's player (T-0161)", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "jolnarhero", detail: "purged" }),
      fact({ type: "tech_lost", player_id: "p1", value: "nm" }),
      fact({ type: "tech_lost", player_id: "p1", value: "pa" }),
      fact({ type: "tech_lost", player_id: "p1", value: "sdn" }),
      fact({ type: "tech", player_id: "p1", value: "gd" }),
      fact({ type: "tech", player_id: "p1", value: "dxa" }),
      fact({ type: "tech", player_id: "p1", value: "aida" }),
      fact({ type: "tech", player_id: "p2", value: "x89" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      { kind: "hero", seq: 7, player: "p1", leaderId: "jolnarhero", heroTechs: 3 },
    ]);
    // Every technology kept: no count, the tank stays empty.
    const kept = entry([fact({ type: "leader", player_id: "p1", value: "jolnarhero", detail: "purged" })]);
    expect(momentsForEntry(kept, isHero)).toEqual([
      { kind: "hero", seq: 7, player: "p1", leaderId: "jolnarhero" },
    ]);
  });

  it("odblokowanie bohatera nie jest użyciem", () => {
    const e = entry([fact({ type: "leader", player_id: "p1", value: "solhero", detail: "unlocked" })]);
    expect(momentsForEntry(e, isHero)).toEqual([]);
  });

  it("przełom przed Fracture w jednym wpisie", () => {
    const e = entry([
      fact({ type: "fracture_entered", player_id: "p2" }),
      fact({ type: "breakthrough_unlocked", player_id: "p2", value: "solbt" }),
    ]);
    const moments = momentsForEntry(e, isHero);
    expect(moments.map((m) => m.kind)).toEqual(["breakthrough", "fracture"]);
    // The scene names the card from the fact (T-0105), not just the player's faction.
    expect(moments[0]).toMatchObject({ kind: "breakthrough", player: "p2", breakthroughId: "solbt" });
  });

  it("God-Mode: tylko Fracture", () => {
    const e = entry(
      [
        fact({ type: "fracture_entered", player_id: "p2" }),
        fact({ type: "leader", player_id: "p1", value: "solhero", detail: "purged" }),
        fact({ type: "custodians_removed" }),
      ],
      "godmode",
    );
    expect(momentsForEntry(e, isHero)).toEqual([{ kind: "fracture", seq: 7, player: "p2" }]);
  });

  it("Custodians: zdejmujący = gracz z +VP", () => {
    const e = entry([
      fact({ type: "custodians_removed" }),
      fact({ type: "vp", player_id: "p3", delta: 1 }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([{ kind: "custodians", seq: 7, player: "p3" }]);
  });

  it("Stellar Converter: relic purged + destroyed planet = converter moment", () => {
    const e = entry([
      fact({ type: "relic", player_id: "p1", value: "stellarconverter", detail: "lost" }),
      fact({ type: "planet_destroyed", value: "lodor", detail: "205" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([
      { kind: "converter", seq: 7, player: "p1", planet: "lodor", position: "205" },
    ]);
  });

  it("Creuss wormhole token placed / moved = wormhole moment (position, origin)", () => {
    const placed = entry([fact({ type: "faction_token", player_id: "p1", value: "creussalpha", detail: "space", position: "205" })]);
    expect(momentsForEntry(placed, isHero)).toEqual([
      { kind: "wormhole", seq: 7, player: "p1", token: "creussalpha", position: "205", from: null },
    ]);
    const moved = entry([
      fact({ type: "faction_token", player_id: "p1", value: "creussbeta", detail: "space", position: "301" }),
      fact({ type: "faction_token_removed", player_id: "p1", value: "creussbeta", detail: "space", position: "205" }),
    ]);
    expect(momentsForEntry(moved, isHero)).toEqual([
      { kind: "wormhole", seq: 7, player: "p1", token: "creussbeta", position: "301", from: "205" },
    ]);
    // Sleeper tokens (Titans) are not wormholes.
    const sleeper = entry([fact({ type: "faction_token", player_id: "p1", value: "sleeper", detail: "wellon", position: "205" })]);
    expect(momentsForEntry(sleeper, isHero)).toEqual([]);
  });

  it("Hil Colish moved: its delta wormhole = wormhole moment (whdelta, from -> to)", () => {
    const moved = entry([
      fact({ type: "unit_wormhole", player_id: "p1", value: "delta", position: "104" }),
      fact({ type: "unit_wormhole_removed", player_id: "p1", value: "delta", position: "103" }),
    ]);
    expect(momentsForEntry(moved, isHero)).toEqual([
      { kind: "wormhole", seq: 7, player: "p1", token: "whdelta", position: "104", from: "103" },
    ]);
    // Destroyed / returned: the wormhole only closes - no portal opens.
    const gone = entry([fact({ type: "unit_wormhole_removed", player_id: "p1", value: "delta", position: "103" })]);
    expect(momentsForEntry(gone, isHero)).toEqual([]);
  });

  it("Singularity Reactor: hero moment with BOTH swapped tiles, no wormhole moment", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "ghosthero", detail: "purged" }),
      fact({ type: "tile_replaced", value: "102", detail: "26>01" }),
      fact({ type: "tile_replaced", value: "105", detail: "01>26" }),
      fact({ type: "faction_token", player_id: "p1", value: "creussgamma", detail: "space", position: "105" }),
      fact({ type: "faction_token_removed", player_id: "p1", value: "creussgamma", detail: "space", position: "102" }),
    ]);
    const moments = momentsForEntry(e, isHero);
    expect(moments).toHaveLength(1);
    expect(moments[0]).toMatchObject({
      kind: "hero",
      leaderId: "ghosthero",
      replaced: [
        { position: "102", from: "26" },
        { position: "105", from: "01" },
      ],
    });
  });

  it("The Silver Flame destroying a home system is not the converter moment", () => {
    const e = entry([
      fact({ type: "relic", player_id: "p1", value: "thesilverflame", detail: "lost" }),
      fact({ type: "planet_destroyed", value: "jord", detail: "103" }),
    ]);
    expect(momentsForEntry(e, isHero)).toEqual([]);
  });
});

describe("phaseSweep", () => {
  it("brak zmiany fazy = brak paska", () => {
    expect(phaseSweep({ phase: "action", round: 2 }, { phase: "action", round: 2 })).toBeNull();
  });

  it("faza strategii = nowa runda", () => {
    expect(phaseSweep({ phase: "agenda", round: 2 }, { phase: "strategy", round: 3 })).toEqual({
      id: "round-3-strategy",
      variant: "round",
      title: "Round 3",
      subtitle: "Strategy Phase",
    });
  });

  it("zwykła faza: nazwa + runda", () => {
    expect(phaseSweep({ phase: "strategy", round: 3 }, { phase: "action", round: 3 })).toMatchObject({
      variant: "action",
      title: "Action Phase",
      subtitle: "Round 3",
    });
  });

  it("faza bez paska (setup, finished)", () => {
    expect(phaseSweep({ phase: "agenda", round: 9 }, { phase: "finished", round: 9 })).toBeNull();
  });

  it.each<Record<string, number>>([{}, { infantry: 1 }])("Parasite waits for the X-89 outcome and keeps the actual loss: %j", (lost) => {
    const note = fact({ type: "ability_used", player_id: "p1", value: "technologies:parasite-obs", position: "101" });
    expect(momentsForEntry(entry([note]), isHero)).toEqual([]);
    const answer = { ...note, lost, planet: "meer", victim: "p2" };
    expect(momentsForEntry(entry([note, answer]), isHero)).toMatchObject([{
      boardMark: "parasite", positions: ["101"], planets: ["meer"], victim: "p2", lost,
    }]);
  });

  it("uses only the chosen Nanomachines branch, gathering repairs in one run", () => {
    const note = fact({ type: "ability_used", player_id: "p1", value: "technologies:nanomachines" });
    expect(momentsForEntry(entry([note]), isHero)).toEqual([]);
    expect(momentsForEntry(entry([{ ...note, detail: "places 1 PDS on Meer", position: "101" }]), isHero))
      .toMatchObject([{ boardMark: "nanomachines", positions: ["101"], units: [{ units: { pds: 1 } }] }]);
    const repair = fact({ type: "repaired", player_id: "p1", position: "101", value: "mech", detail: "meer", delta: 1 });
    expect(momentsForEntry(entry([{ ...note, detail: "repairs 0 damaged unit(s)" }]), isHero)).toEqual([]);
    expect(momentsForEntry(entry([{ ...note, detail: "repairs 3 damaged unit(s)" }, repair,
      { ...repair, position: "205", value: "dreadnought", detail: "space", delta: 2 },
      { ...repair, player_id: "p2", position: "202" }]), isHero)).toMatchObject([{
      boardMark: "nanomachines", detail: "repair", positions: ["101", "205"],
      units: [{ planet: "meer", units: { mech: 1 } }, { planet: null, units: { dreadnought: 2 } }],
    }]);
    expect(momentsForEntry(entry([{ ...note, detail: "discards 1 action card and draws 1" }]), isHero))
      .toMatchObject([{ boardMark: "nanomachines", detail: "cards", units: [] }]);
  });
});

describe("phaseNotice (T-0276)", () => {
  it("announces a plain phase change", () => {
    expect(phaseNotice({ phase: "strategy", round: 3 }, { phase: "action", round: 3 })).toBe(
      "Action Phase begins",
    );
    expect(phaseNotice({ phase: "action", round: 3 }, { phase: "status", round: 3 })).toBe(
      "Status Phase begins",
    );
  });

  it("announces a new round as 'Round N begins'", () => {
    expect(phaseNotice({ phase: "agenda", round: 2 }, { phase: "strategy", round: 3 })).toBe(
      "Round 3 begins",
    );
  });

  it("stays silent when the main phase does not change", () => {
    expect(phaseNotice({ phase: "action", round: 2 }, { phase: "action", round: 2 })).toBeNull();
    expect(phaseNotice({ phase: "agenda", round: 9 }, { phase: "finished", round: 9 })).toBeNull();
  });
});
