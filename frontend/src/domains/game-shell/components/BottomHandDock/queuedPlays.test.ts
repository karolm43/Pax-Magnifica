import { describe, expect, it } from "vitest";
import { isTileQueued, queuedTileKeys } from "./queuedPlays";

describe("queuedTileKeys (RULES.md 54.17 backend contract)", () => {
  it("maps each backend kind onto its hand tab", () => {
    const keys = queuedTileKeys([
      { kind: "action_card", id: "sabo1", name: "Sabotage" },
      { kind: "promissory", id: "red_sftt", name: "Support for the Throne" },
      { kind: "component", id: "relic:stormScepter", name: "Storm Scepter" },
    ]);
    expect(isTileQueued(keys, "actions", "sabo1")).toBe(true);
    expect(isTileQueued(keys, "notes", "red_sftt")).toBe(true);
    // Component ids are "<kind>:<component>"; relic tiles carry the bare component id.
    expect(isTileQueued(keys, "relics", "stormScepter")).toBe(true);
    expect(isTileQueued(keys, "relics", "relic:stormScepter")).toBe(true);
    expect(isTileQueued(keys, "actions", "red_sftt")).toBe(false);
    expect(isTileQueued(keys, "notes", "sabo1")).toBe(false);
  });

  it("empty or missing queue (another player's view) marks nothing", () => {
    expect(isTileQueued(queuedTileKeys([]), "actions", "sabo1")).toBe(false);
    expect(isTileQueued(queuedTileKeys(undefined), "actions", "sabo1")).toBe(false);
    expect(isTileQueued(queuedTileKeys(null), "notes", "red_sftt")).toBe(false);
  });
});
