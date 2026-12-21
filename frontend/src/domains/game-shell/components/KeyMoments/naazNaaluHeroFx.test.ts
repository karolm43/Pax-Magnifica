import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityKind } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX, fxTargets } from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

/**
 * T-0219: Perfect Synthesis (Naaz-Rokha, `naazhero`) and C-Radium Geometry (Naalu, `naaluhero`)
 * play over every system the hero's own faction holds - the revelation and the psionic mist do not
 * attach to one system the way a token or a breach does. This pins that target, the mark each one
 * draws and the timing of its sounds, as `crimsonFx.test.ts` / `ralnelFx.test.ts` do for theirs.
 */

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind: ActivityKind = "misc"): ActivityEntry {
  return {
    seq: 52,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "component.use",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 5,
      phase: "status",
      facts,
    },
  };
}

function tile(
  position: string,
  space: Record<string, string[]> = {},
  ground: Record<string, string[]> = {},
): Tile {
  const units = (m: Record<string, string[]>) =>
    Object.fromEntries(
      Object.entries(m).map(([faction, ids]) => [
        faction,
        ids.map((entityId) => ({ entityId, entityType: "unit" as const, count: 1 })),
      ]),
    );
  return {
    position,
    systemId: "19",
    unitsByFaction: units(space),
    planets: { arinam: { unitsByFaction: units(ground) } },
    properties: { x: 0, y: 0 },
  } as unknown as Tile;
}

const isHero = (id: string) => id.endsWith("hero");

/** The hero moment of one purge, with its systems resolved by the recipe. */
function targetsOf(heroId: string, faction: string, board: Tile[]): string[] {
  const [hero] = momentsForEntry(
    entry([fact({ type: "leader", player_id: "p1", value: heroId, detail: "purged" })]),
    isHero,
  );
  const owner = { faction, color: null, areas: hero.kind === "hero" ? hero.areas : [] };
  return fxTargets(HERO_BOARD_FX[heroId], board, owner, null).sort();
}

const board = [
  tile("101", { letnev: ["dd"] }),
  tile("102", { naaz: ["cv"] }),
  tile("103", {}, { naaz: ["gf"] }),
  tile("104", { naalu: ["dd"] }),
  tile("105", {}, { naalu: ["fd"] }),
  tile("106"),
];

describe("Naaz-Rokha and Naalu hero board effects (RULES.md 64.4)", () => {
  it("Perfect Synthesis scans every Naaz-Rokha system, on the forge mark", () => {
    expect(targetsOf("naazhero", "naaz", board)).toEqual(["102", "103"]);

    const recipe = HERO_BOARD_FX.naazhero;
    expect(recipe.target).toBe("units");
    // No `area`: the scan follows the faction's pieces, not the feed's areas.
    expect(recipe.area).toBeUndefined();
    expect(recipe.mark).toBe("forge");
    expect(recipe.sweep).toBe("scan");
    // The scan is the whole effect - no flash, quake or tile reveal underneath it.
    expect(recipe.flashAt ?? recipe.quake ?? recipe.revealAt).toBeUndefined();
    // A sound per pass (mech step, cannon, sustain), climbing and gone before the sweep ends.
    const at = recipe.sounds?.map((s) => s.at) ?? [];
    expect(at).toEqual([...at].sort((a, b) => a - b));
    expect(at.length).toBeGreaterThanOrEqual(3);
    expect(at[0]).toBeGreaterThan(0);
    expect(at[at.length - 1]).toBeLessThan(recipe.ms);
    // Every other hero has its own mark.
    const others = Object.entries(HERO_BOARD_FX).filter(([id]) => id !== "naazhero");
    expect(others.some(([, r]) => r.mark === "forge")).toBe(false);
  });

  it("C-Radium Geometry spreads the mist over every Naalu system, on the psi mark", () => {
    expect(targetsOf("naaluhero", "naalu", board)).toEqual(["104", "105"]);

    const recipe = HERO_BOARD_FX.naaluhero;
    expect(recipe.target).toBe("units");
    expect(recipe.area).toBeUndefined();
    expect(recipe.mark).toBe("psi");
    expect(recipe.sweep).toBe("mist");
    // Quiet: the mist arrives with the effect and nothing shakes the board.
    expect(recipe.flashAt ?? recipe.quake ?? recipe.revealAt).toBeUndefined();
    expect(recipe.sounds?.[0]?.at).toBe(0);
    const at = recipe.sounds?.map((s) => s.at) ?? [];
    expect(at.length).toBeGreaterThan(1);
    expect(at[at.length - 1]).toBeLessThan(recipe.ms);
    const others = Object.entries(HERO_BOARD_FX).filter(([id]) => id !== "naaluhero");
    expect(others.some(([, r]) => r.mark === "psi")).toBe(false);
  });

  it("the two heroes target their own pieces only, never each other's", () => {
    // Guards the fixture above: each pick is keyed by the hero's faction, so swapping them yields
    // the other faction's systems, not everything on the board.
    expect(targetsOf("naazhero", "naalu", board)).toEqual(["104", "105"]);
    expect(targetsOf("naaluhero", "naaz", board)).toEqual(["102", "103"]);
  });

  it("God-Mode edits play nothing", () => {
    const purged = fact({ type: "leader", player_id: "p1", value: "naazhero", detail: "purged" });
    expect(momentsForEntry(entry([purged]), isHero)).toHaveLength(1);
    expect(momentsForEntry(entry([purged], "godmode"), isHero)).toEqual([]);
  });
});
