import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TableStatus } from "./TableStatus";

const world = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  reasons: [] as unknown[],
  me: {} as Record<string, unknown>,
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: world.state }) }));
vi.mock("@/api/usePlayerData", () => ({ usePlayerData: () => ({ data: world.reasons }) }));
vi.mock("@/domains/network/useNetworkMe", () => ({ useNetworkMe: () => ({ data: world.me }) }));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [
      { discordId: "p1", faction: "sol", color: "red" },
      { discordId: "p2", faction: "hacan", color: "blue" },
      { discordId: "p3", faction: "xxcha", color: "green" },
    ],
    tiles: { NE3c: { systemId: "23" } },
  }),
}));

const why = (playerId: string, summary: string, reasonCode = "turn", blocking = true) => ({ playerId, summary, reasonCode, blocking });
const head = () => {
  render(<MemoryRouter><TableStatus /></MemoryRouter>);
  return screen.getByRole("status");
};

describe("TableStatus: whose move it is and why", () => {
  beforeEach(() => {
    world.state = { phase: "action" };
    world.reasons = [];
    world.me = { network: true, host: false, player_id: "p1" };
  });

  it("says it is your move and what for", () => {
    world.reasons = [why("p1", "taking a turn")];
    const status = head();
    expect(status).toHaveTextContent("Your movetaking a turn");
    expect(status).toHaveAttribute("data-mine");
  });

  it("names everyone the table waits for, with one shared reason, and leaves out who answers later", () => {
    world.reasons = [
      why("p2", "following Technology", "follow"),
      why("p3", "following Technology", "follow"),
      why("p1", "following Technology", "follow", false),
    ];
    const status = head();
    expect(status).toHaveTextContent("Hacan, Xxchafollowing Technology");
    expect(status).not.toHaveTextContent("Sol");
    expect(status).not.toHaveAttribute("data-mine");
  });

  it("never says who may still react", () => {
    world.reasons = [why("p2", "may react: After an agenda is revealed", "react")];
    const status = head();
    expect(status).toHaveTextContent("Reaction window: After an agenda is revealed");
    expect(status).not.toHaveTextContent("Hacan");
  });

  it("a local game plays every seat, so the player is named instead of 'Your move'", () => {
    world.me = { network: false };
    world.reasons = [why("p2", "taking a turn")];
    const status = head();
    expect(status).toHaveTextContent("Hacantaking a turn");
    expect(status).not.toHaveTextContent("Your move");
  });

  it("says what is going on: the system of the tactical action, and the combat in it once it starts", () => {
    world.state = { phase: "action", activeSystem: "NE3c", pendingWindow: { isComplete: false, remaining: 3 } };
    const status = head();
    expect(status).toHaveTextContent("Tactical action in Saudor");
    expect(status).toHaveTextContent("3 answers still to come");
  });

  it.each(["tab", "page"] as const)("a plate of its own (%s) is there only while it has something to say", (float) => {
    const { rerender } = render(<MemoryRouter><TableStatus float={float} /></MemoryRouter>);
    expect(screen.queryByRole("status")).toBeNull();
    world.reasons = [why("p1", "taking a turn")];
    rerender(<MemoryRouter><TableStatus float={float} /></MemoryRouter>);
    expect(screen.getByRole("status")).toHaveTextContent("Your move");
  });

  it("names both sides of a combat", () => {
    world.state = { phase: "action", activeSystem: "NE3c", activeCombat: { system: "NE3c", round: 2, participantColors: ["red", "blue"] } };
    const status = head();
    expect(status).toHaveTextContent("Combat in Saudor, round 2: Sol against Hacan");
    expect(status).not.toHaveTextContent("Tactical action");
  });
});
