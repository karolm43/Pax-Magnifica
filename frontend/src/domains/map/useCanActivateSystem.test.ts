import { describe, expect, it } from "vitest";
import type { PlayerData, PlayerDataResponse } from "@/entities/data/types";
import type { Tile } from "@/entities/game/types";
import { canActivateNow, isActivationTarget } from "./useCanActivateSystem";

type GameState = PlayerDataResponse["gameState"];
const player = (over: Partial<PlayerData> = {}) =>
  ({ faction: "sol", color: "red", active: true, passed: false, ...over }) as PlayerData;
const game = (over: Record<string, unknown> = {}) =>
  ({ phase: "action", activeTurnPlayer: "red", activeSystem: null, ...over }) as GameState;

describe("canActivateNow", () => {
  it("allows the turn player with an action left", () => {
    expect(canActivateNow(player(), game())).toBe(true);
    expect(canActivateNow(player({ active: false }), game())).toBe(true);
    expect(canActivateNow(player({ tookActionThisTurn: true, actionsLeft: 1 }), game())).toBe(true);
    expect(canActivateNow(player({ passed: true, bonusAction: true }), game())).toBe(true);
  });

  it.each([
    ["another phase", player(), game({ phase: "strategy" })],
    ["another player's turn", player({ active: false }), game({ activeTurnPlayer: "blue" })],
    ["an action already taken", player({ tookActionThisTurn: true }), game()],
    ["no actions left", player({ actionsLeft: 0 }), game()],
    ["passed", player({ passed: true }), game()],
    ["an open timing window", player(), game({ pendingWindow: {} })],
    ["a tactical action under way", player(), game({ activeSystem: "101" })],
    ["no state yet", player(), undefined],
  ])("refuses: %s", (_why, who, state) => {
    expect(canActivateNow(who, state)).toBe(false);
  });
});

describe("isActivationTarget", () => {
  const tile = (commandCounters: string[], systemId = "19") =>
    ({ position: "101", systemId, commandCounters }) as Tile;

  it("refuses a system with my token (by faction or colour), allows other players' tokens", () => {
    expect(isActivationTarget(tile([]), player())).toBe(true);
    expect(isActivationTarget(tile(["hacan"]), player())).toBe(true);
    expect(isActivationTarget(tile(["sol"]), player())).toBe(false);
    expect(isActivationTarget(tile(["red"]), player())).toBe(false);
  });

  it("allows my own token with Il Na Viroset and never a missing tile", () => {
    expect(isActivationTarget(tile(["sol"]), player({ canActivateOwnTokens: true }))).toBe(true);
    expect(isActivationTarget(undefined, player())).toBe(false);
  });
});
