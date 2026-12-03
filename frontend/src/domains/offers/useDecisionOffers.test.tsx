import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const offers = [
  { id: "cannon", player_id: "p1", name: "Assault Cannon", inputs: [] },
  { id: "salvage", player_id: "p1", name: "Salvage Operations", inputs: [] },
  { id: "other", player_id: "p2", name: "Duranium Armor", inputs: [] },
];

vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { pendingOffers: offers.map((o) => o.id) } }),
}));
vi.mock("@/api/useOffers", () => ({
  useOffers: () => ({ data: offers, refetch: vi.fn() }),
  useOfferActions: () => ({}),
}));

const { useDecisionOffers } = await import("./OffersModal");

describe("useDecisionOffers", () => {
  it("shows my decisions, one at a time", () => {
    const { result } = renderHook(() => useDecisionOffers("p1"));
    expect(result.current.first?.id).toBe("cannon");
    expect(result.current.queued).toBe(1);
  });

  it("leaves a decision to the battle window that already shows it, the rest stays", () => {
    const { result } = renderHook(() => useDecisionOffers("p1", ["cannon"]));
    expect(result.current.first?.id).toBe("salvage");
    expect(result.current.queued).toBe(0);
  });

  it("is empty when the battle window shows the only decision", () => {
    const { result } = renderHook(() => useDecisionOffers("p2", ["other"]));
    expect(result.current.first).toBeNull();
  });
});
