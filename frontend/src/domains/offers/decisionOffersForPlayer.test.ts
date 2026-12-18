/*
 * The one offer selector behind `useDecisionOffers` (T-0502, T-0514):
 * - a viewer WITH a seat sees only their own offers;
 * - an empty/missing seat (spectator, seatless host) sees NO offers - a falsy seat
 *   must never mean "show everything";
 * - local/solo and God-Mode/dev surfaces opt in explicitly with `showAll`;
 * - an offer another window already shows (battle pick notes) is excluded, so a
 *   battle offer is listed exactly once.
 */
import { describe, expect, it, vi } from "vitest";
import type { OfferView } from "@/api/useOffers";

vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { pendingOffers: [] } }),
}));
vi.mock("@/api/useOffers", () => ({
  useOffers: () => ({ data: [], refetch: vi.fn() }),
  useOfferActions: () => ({}),
}));

const { controlsAllSeats, decisionOffersForPlayer } = await import("./OffersModal");

const offer = (id: string, playerId: string): OfferView => ({
  id,
  player_id: playerId,
  owner_id: playerId,
  name: id,
  label: id,
  text: "",
  mandatory: false,
  inputs: [],
});

const offers = [offer("cannon", "p1"), offer("salvage", "p1"), offer("armor", "p2")];

describe("decisionOffersForPlayer (T-0514)", () => {
  it("a seated viewer sees only their own offers", () => {
    expect(decisionOffersForPlayer(offers, "p1").map((o) => o.id)).toEqual([
      "cannon",
      "salvage",
    ]);
  });

  it("an empty/missing seat (spectator, seatless host) sees no offers", () => {
    expect(decisionOffersForPlayer(offers, "")).toEqual([]);
    expect(decisionOffersForPlayer(offers, null)).toEqual([]);
    expect(decisionOffersForPlayer(offers, undefined)).toEqual([]);
  });

  it("an explicit showAll opt-in (local/solo, God-Mode) sees every offer", () => {
    expect(decisionOffersForPlayer(offers, null, [], { showAll: true }).map((o) => o.id)).toEqual([
      "cannon",
      "salvage",
      "armor",
    ]);
  });

  it("a battle offer already shown in the battle window is listed once (excluded here)", () => {
    expect(
      decisionOffersForPlayer(offers, "p1", ["cannon"]).map((o) => o.id),
    ).toEqual(["salvage"]);
    expect(decisionOffersForPlayer(offers, "p2", ["armor"])).toEqual([]);
    expect(
      decisionOffersForPlayer(offers, null, ["cannon"], { showAll: true }).map((o) => o.id),
    ).toEqual(["salvage", "armor"]);
  });

  it("no offers in, no offers out", () => {
    expect(decisionOffersForPlayer(undefined, "p1")).toEqual([]);
    expect(decisionOffersForPlayer([], "p1")).toEqual([]);
  });

  it("controlsAllSeats: local play and host test mode only (T-0707)", () => {
    expect(controlsAllSeats(undefined)).toBe(false);
    expect(controlsAllSeats({ network: false })).toBe(true);
    expect(controlsAllSeats({ network: true, host: true, player_id: null })).toBe(true);
    expect(controlsAllSeats({ network: true, host: true, player_id: "p1" })).toBe(false);
    expect(controlsAllSeats({ network: true, host: false, player_id: null })).toBe(false);
    expect(controlsAllSeats({ network: true, host: true, player_id: "" })).toBe(true);
    expect(controlsAllSeats({ network: true, host: true, player_id: null, spectator: true })).toBe(false);
    expect(controlsAllSeats({ network: false, spectator: true })).toBe(false);
  });
});
