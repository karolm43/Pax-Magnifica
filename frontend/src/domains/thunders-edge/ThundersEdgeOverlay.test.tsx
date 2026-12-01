import type { ReactNode } from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { ThundersEdgeView } from "./useThundersEdge";

// Decision docks of Thunder's Edge belong to one player: a watcher must not see them
// (nor get the map highlight of the candidate systems).
const me = { seat: "p1" };
const mapPick = vi.fn<(...args: unknown[]) => void>();

vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => (playerId: string | null | undefined) => playerId === me.seat,
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { thundersEdge: { pendingIngress: true, pendingPlacement: true } } }),
}));
vi.mock("@/domains/strategy/mapPick", () => ({
  useMapPick: (...args: unknown[]) => {
    mapPick(...args);
  },
}));
vi.mock("@/domains/strategy/PromptDock", () => ({
  PromptDock: ({ label, children }: { label: string; children: ReactNode }) => (
    <section aria-label={label}>{children}</section>
  ),
}));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Someone" }),
}));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));

const view: ThundersEdgeView = {
  slices: [],
  freeSlices: [],
  canPerform: false,
  blockReason: "",
  fractureInPlay: true,
  fractureEnteredBy: "p1",
  lastRoll: null,
  pendingIngress: [{ color: "WARFARE", remaining: 1, candidates: ["101"] }],
  placementPlayer: "p1",
  placementTargets: ["202"],
  placementCounts: { p1: 3 },
  placementLeaders: ["p1"],
  thundersEdgePosition: null,
  payment: { resources: {}, influence: {}, tradeGoods: 0, specialtyPlanets: [] },
  players: { p1: "sol", p2: "hacan" },
  log: [],
};

vi.mock("./useThundersEdge", () => ({
  useThundersEdge: () => ({ data: view }),
  useThundersEdgeActions: () => ({ placeIngress: vi.fn(), placeThundersEdge: vi.fn() }),
}));

const { ThundersEdgeOverlay } = await import("./ThundersEdgeOverlay");

function renderOverlay() {
  return render(
    <MemoryRouter>
      <ThundersEdgeOverlay />
    </MemoryRouter>,
  );
}

describe("ThundersEdgeOverlay — only the deciding player sees the docks", () => {
  beforeEach(() => mapPick.mockClear());

  it("shows the ingress and placement docks to the player who decides", () => {
    me.seat = "p1";
    renderOverlay();
    expect(screen.getByRole("region", { name: "Ingress tokens" })).toBeTruthy();
    expect(screen.getByRole("region", { name: "Thunder's Edge" })).toBeTruthy();
    expect(mapPick).toHaveBeenCalled();
  });

  it("hides both docks and their map highlights from another player", () => {
    me.seat = "p2";
    renderOverlay();
    expect(screen.queryByRole("region", { name: "Ingress tokens" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Thunder's Edge" })).toBeNull();
    expect(mapPick).not.toHaveBeenCalled();
  });
});
