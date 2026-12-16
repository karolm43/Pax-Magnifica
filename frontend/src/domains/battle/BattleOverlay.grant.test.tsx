/*
 * T-0569 re-check: a production grant panel (--z-grant-window 3180 in #root) never covers a
 * pending battle: the battle is a FullscreenWindow in #ds-portal-root (--z-app-modal 3500), so
 * it stays rendered and nothing hides it behind a "waiting" pill.
 */
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";

const side = {
  playerId: "p1",
  faction: "sol",
  hp: 4,
  totalDice: 2,
  expectedHits: 1,
  sustainCancels: 1,
  units: [],
};

const mocks = vi.hoisted(() => ({
  view: {} as Record<string, unknown>,
  state: {
    activeCombat: { kind: "space", position: "101" },
    pendingOffers: [],
    reactionPause: null,
    heldPlay: null,
  } as Record<string, unknown>,
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn(async () => {}) }),
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: mocks.state }) }));
vi.mock("@/api/useBoardEditor", () => ({
  useBattle: () => ({ data: mocks.view }),
  useBoardEditor: () => ({
    battleAfb: vi.fn(async () => {}),
    battleAfbExtraDice: vi.fn(async () => {}),
    battleRoll: vi.fn(async () => {}),
    battleAssign: vi.fn(async () => {}),
    battleSustain: vi.fn(async () => {}),
    battleClose: vi.fn(async () => {}),
    battleAnnounceRetreat: vi.fn(async () => {}),
    battleRetreat: vi.fn(async () => {}),
  }),
}));
vi.mock("@/api/usePlayerData", () => ({ usePlayerData: () => ({ data: [] }) }));
vi.mock("@/api/useOffers", () => ({
  useOffers: () => ({ data: [] }),
  useOfferActions: () => ({ accept: vi.fn(async () => {}), decline: vi.fn(async () => {}) }),
}));
vi.mock("@/domains/dice/useDiceHold", () => ({
  useDiceHold: (view: unknown) => ({ view, holding: false }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: false, player_id: null } }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [], tiles: {} }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("./BattleFleet", () => ({ BattleFleet: () => null, resetFleetEntries: vi.fn() }));
vi.mock("./BattleCenter", () => ({ BattleCenter: () => null }));
vi.mock("./BattleVolley", () => ({
  BATTLE_BACKGROUND: { space: "", ground: "" },
  VolleyLayer: () => null,
}));
vi.mock("./ProximaVolley", () => ({ ProximaVolley: () => null }));
vi.mock("./GalvanizeRally", () => ({ GalvanizeRally: () => null }));
vi.mock("./BattleAssaultCannon", () => ({ AssaultCannonLayer: () => null }));
vi.mock("./BattleAmbience", () => ({ BattleAmbience: () => null }));
vi.mock("./BattleSignatureFx", () => ({ BattleSignatureFx: () => null }));
vi.mock("./DiceTray", () => ({ DiceTray: () => null }));
vi.mock("./DicePool", () => ({ DicePool: () => null }));
vi.mock("./battleSound", () => ({
  isBattleMuted: false,
  playBattleSound: vi.fn(),
  preloadBattleSounds: vi.fn(),
  setBattleMuted: vi.fn(),
}));
vi.mock("./flightDirector", () => ({ useFlightDirector: () => null }));

const { BattleOverlay } = await import("./BattleOverlay");

describe("BattleOverlay with a production grant panel open (T-0569 re-check)", () => {
  let marker: HTMLDivElement | null = null;

  beforeEach(() => {
    localStorage.clear();
    useAppStore.setState({ battleHidden: false, productionHidden: false });
    mocks.view = {
      active: true,
      kind: "space",
      position: "101",
      planet: null,
      nebula: false,
      attacker: { ...side },
      defender: { ...side, playerId: "p2", faction: "hacan" },
      log: [],
      retreating: [],
      retreated: {},
      step: "ROLL",
      round: 1,
      assigning: null,
      required: {},
      hitTargets: {},
      resolving: false,
      winner: null,
      announcing: null,
      effects: [],
    };
    marker = document.createElement("div");
    marker.setAttribute("data-covering-window", "");
    document.body.append(marker);
  });

  afterEach(() => {
    marker?.remove();
    marker = null;
    useAppStore.setState({ battleHidden: false, productionHidden: true });
  });

  it("keeps the battle dialog shown and renders no waiting pill while a production grant panel is visible", async () => {
    render(<BattleOverlay />);
    const dialog = await screen.findByRole("dialog", { name: /^Space combat:/ });
    expect(dialog).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Battle waiting" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Battle in progress/ })).toBeNull();
  });
});
