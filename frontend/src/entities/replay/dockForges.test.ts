import { describe, expect, it } from "vitest";
import type { GameData } from "@/entities/game/types";
import type { EntityStack } from "@/entities/positioning";
import { buildMapReplayPlan } from "./historicalMapTransitions";
import { FORGE_MS, forgeStartMs, forgesEndMs, planDockForges } from "./dockForges";

/**
 * T-0143 review: a U1 dock's production moment runs longer than the 760 ms `added` slot of the
 * units it produced, so the replay must last until the forge ends (it unmounts at `durationMs`).
 */
function board(faction: string, owned: string[], units: EntityStack[]): GameData {
  return {
    tiles: {
      "101": {
        position: "101",
        systemId: "1",
        properties: { x: 0, y: 300 },
        entityPlacements: units,
        commandCounters: [],
        planets: {},
        tokens: [],
      },
    },
    playerData: [{ faction, color: "red", unitsOwned: owned }],
    originalFactionColorMap: {},
  } as unknown as GameData;
}

const unit = (entityId: string, faction: string, x: number): EntityStack =>
  ({ entityType: "unit", entityId, faction, count: 1, x, y: 150 }) as EntityStack;

function produce(faction: string, owned: string[]) {
  const dock = unit("sd", faction, 120);
  const current = board(faction, owned, [dock, unit("ca", faction, 200)]);
  return { plan: buildMapReplayPlan(board(faction, owned, [dock]), current), current };
}

describe("replay length with a faction dock", () => {
  it.each(["saar_spacedock", "saar_spacedock2", "cabal_spacedock2", "bastion_spacedock2"])(
    "%s: the replay lasts until the forge ends",
    (dockId) => {
      const faction = dockId.split("_")[0];
      const { plan, current } = produce(faction, [dockId, "cruiser"]);
      const added = plan.transitions.filter((t) => t.kind === "added");
      expect(added).toHaveLength(1);
      const forges = planDockForges(plan.transitions, current);
      expect(forges).toHaveLength(1);
      const end = forgeStartMs(forges[0]) + FORGE_MS[forges[0].look];
      expect(forgesEndMs(forges)).toBe(end);
      // Longer than the produced unit's own slot: the dock decides the length.
      expect(end).toBeGreaterThan((added[0].delayMs ?? 0) + 760);
      expect(plan.durationMs).toBeGreaterThanOrEqual(end);
    },
  );

  it("a plain dock keeps the plain replay length", () => {
    const plain = produce("letnev", ["spacedock", "cruiser"]).plan;
    const added = plain.transitions.find((t) => t.kind === "added")!;
    expect(plain.durationMs).toBe((added.delayMs ?? 0) + 760);
    expect(forgesEndMs([])).toBe(0);
  });
});
