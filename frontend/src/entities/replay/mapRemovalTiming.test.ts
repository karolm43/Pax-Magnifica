import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import type { GameData } from "@/entities/game/types";
import type { EntityStack } from "@/entities/positioning";
import { MAP_UNIT_REMOVED_MS, buildMapReplayPlan } from "./historicalMapTransitions";

/**
 * T-0166: the board no longer waits after a unit's death flash. A replay holds a destroyed stack for
 * `MAP_UNIT_REMOVED_MS` - the T-0165 flare in `UnitStack.module.css` (`mapUnitRemoved`) - instead of
 * the old 780 ms; the CSS rule is read here so the two numbers cannot drift apart.
 */

const css = readFileSync(
  resolve(__dirname, "../../domains/map/components/UnitStack.module.css"),
  "utf8",
);

/** One minimal system with the given stacks (tile-local x/y). */
function tile(units: EntityStack[]): GameData {
  return {
    tiles: {
      "000": {
        position: "000",
        systemId: "1",
        properties: { x: 0, y: 0 },
        entityPlacements: units,
        commandCounters: [],
        planets: {},
        tokens: [],
      },
    },
    originalFactionColorMap: {},
  } as unknown as GameData;
}

const cruiser = {
  entityType: "unit",
  entityId: "ca",
  faction: "sol",
  count: 1,
  x: 150,
  y: 150,
} as EntityStack;

describe("map removal wait (T-0166)", () => {
  it("equals the board's death flash declared in the CSS", () => {
    expect(css).toMatch(new RegExp(`mapUnitRemoved ${MAP_UNIT_REMOVED_MS}ms ease-out`));
  });

  it("ends the replay when the flare ends, not 780 ms later", () => {
    const plan = buildMapReplayPlan(tile([cruiser]), tile([]));
    const removed = plan.transitions.find(
      (transition) => transition.kind === "removed" && !transition.residualAsset,
    );
    expect(removed).toBeDefined();
    expect(plan.durationMs).toBe((removed!.delayMs ?? 0) + MAP_UNIT_REMOVED_MS);
  });
});
