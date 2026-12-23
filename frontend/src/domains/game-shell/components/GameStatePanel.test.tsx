/*
 * Left game-state panel (T-0502, playtest seqs 474/647 + PT-10):
 * - a REACTION window tells the viewer to decide on the pending offers ONLY when
 *   the viewer really has an offer of their own; otherwise it names who the game
 *   is waiting for;
 * - the collapsed one-line plate shortens the phase label ("Action · R2") and
 *   gives the active player's full name the remaining width, with the full name
 *   in the meta's `title`.
 */
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { GameState, PlayerData } from "@/entities/data/types";
import { PhaseControls, PlateHeader, WindowSection, plateHeaderText } from "./GameStatePanel";

type OfferRow = { id: string; player_id: string; name: string; inputs: never[] };

const offersState = vi.hoisted(() => ({ offers: [] as OfferRow[] }));
type MeRow = {
  network: boolean;
  authenticated: boolean;
  player_id: string | null;
  host: boolean;
  spectator?: boolean;
};
const meState = vi.hoisted(() => ({
  me: { network: true, authenticated: true, player_id: "p1", host: false } as MeRow | undefined,
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { pendingOffers: offersState.offers.map((o) => o.id) } }),
}));
vi.mock("@/api/useOffers", () => ({
  useOffers: () => ({ data: offersState.offers, refetch: vi.fn() }),
  useOffersActions: () => ({}),
  useOfferActions: () => ({}),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: meState.me }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({
    strategySecondary: vi.fn(),
    closeWindow: vi.fn(),
    endTurn: vi.fn(() => Promise.resolve()),
    passTurn: vi.fn(() => Promise.resolve()),
    nextPlayer: vi.fn(() => Promise.resolve()),
    phaseStep: vi.fn(() => Promise.resolve()),
  }),
  useStrategyCards: () => ({ data: [] }),
}));
vi.mock("@/shared/ui/AppModal", () => ({ AppModal: () => null }));

const playerData = [
  { color: "blue", discordId: "p2", displayName: "The Vuil'Raith", faction: "vuilraith" },
] as unknown as PlayerData[];

const reactionWindow = {
  windowType: "REACTION",
  currentResponder: "blue",
  currentResponderId: "p2",
  queue: ["blue"],
  cursor: 0,
  remaining: 1,
  responded: [],
  context: {},
  isComplete: false,
};

function offer(id: string, playerId: string): OfferRow {
  return { id, player_id: playerId, name: "Reaction offer", inputs: [] };
}

beforeEach(() => {
  offersState.offers = [];
  meState.me = { network: true, authenticated: true, player_id: "p1", host: false };
});

describe("GameStatePanel reaction line (T-0502)", () => {
  it("no own offers -> no 'Decide on the pending offers', names who we wait for", () => {
    offersState.offers = [offer("o1", "p2")];
    render(<WindowSection window={reactionWindow} playerData={playerData} variant="info" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Waiting for The Vuil'Raith.");
    expect(status).not.toHaveTextContent("Decide on the pending offers");
  });

  it("with an own offer -> the offers line is shown", () => {
    offersState.offers = [offer("o1", "p1")];
    render(<WindowSection window={reactionWindow} playerData={playerData} variant="info" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Decide on the pending offers in the offers window.");
    expect(status).not.toHaveTextContent("Waiting for");
  });
});

describe("GameStatePanel reaction line for a seatless viewer (T-0514)", () => {
  it("a spectator sees no offers line, by role", () => {
    meState.me = {
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      spectator: true,
    };
    offersState.offers = [offer("o1", "p1"), offer("o2", "p2")];
    render(<WindowSection window={reactionWindow} playerData={playerData} variant="info" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Waiting for The Vuil'Raith.");
    expect(status).not.toHaveTextContent("Decide on the pending offers");
  });

  it("while /network/me is still loading, no foreign offers are shown (attempt 2)", () => {
    meState.me = undefined;
    offersState.offers = [offer("o1", "p1"), offer("o2", "p2")];
    render(<WindowSection window={reactionWindow} playerData={playerData} variant="info" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Waiting for The Vuil'Raith.");
    expect(status).not.toHaveTextContent("Decide on the pending offers");
  });

  it("host test mode (seatless host) controls every seat, so its pending offer shows the offers line (T-0707)", () => {
    meState.me = { network: true, authenticated: true, player_id: null, host: true };
    offersState.offers = [offer("o1", "p1")];
    render(<WindowSection window={reactionWindow} playerData={playerData} variant="info" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Decide on the pending offers in the offers window.");
    expect(status).not.toHaveTextContent("Waiting for");
  });

  it("a host with a seat sees only their own seat's offer (not test mode)", () => {
    meState.me = { network: true, authenticated: true, player_id: "p1", host: true };
    offersState.offers = [offer("o1", "p2")];
    render(<WindowSection window={reactionWindow} playerData={playerData} variant="info" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Waiting for The Vuil'Raith.");
    expect(status).not.toHaveTextContent("Decide on the pending offers");
  });
});

describe("GameStatePanel PhaseControls held end-of-turn state (T-0863)", () => {
  const gameState = {
    phase: "action",
    pendingWindow: null,
    status: null,
    agendaPhase: null,
    activeSystem: null,
    productionGrant: null,
    thundersEdge: { pendingPlacement: false },
  } as unknown as GameState;

  it("enables Finish turn when a forced end left tookActionThisTurn false, disables Pass", () => {
    const activePlayer = {
      bonusAction: false,
      passed: false,
      tookActionThisTurn: false,
      turnEndedEarly: true,
    } as unknown as PlayerData;
    render(<PhaseControls gameState={gameState} activePlayer={activePlayer} canPass />);
    expect(screen.getByRole("button", { name: "Finish turn" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: /^end turn$/i })).toBeNull();
    expect(screen.getByText(/press Finish turn to hand over/)).toBeInTheDocument();
    const pass = screen.getByRole("button", { name: /^pass$/i });
    expect(pass).toBeDisabled();
    expect(pass).toHaveAttribute(
      "title",
      "The turn has ended — resolve its end-of-turn options instead of passing",
    );
  });

  it("enables End turn after an action when nothing blocks it", () => {
    const activePlayer = {
      bonusAction: false,
      passed: false,
      tookActionThisTurn: true,
      turnEndedEarly: false,
    } as unknown as PlayerData;
    render(<PhaseControls gameState={gameState} activePlayer={activePlayer} canPass />);
    expect(screen.getByRole("button", { name: /^end turn$/i })).toBeEnabled();
  });

  it("disables End turn while a production decision is open", () => {
    const activePlayer = {
      bonusAction: false,
      passed: false,
      tookActionThisTurn: true,
      turnEndedEarly: false,
    } as unknown as PlayerData;
    const blocked = {
      ...gameState,
      productionGrant: { system: "101", source: "Sling Relay" },
    } as unknown as GameState;
    render(<PhaseControls gameState={blocked} activePlayer={activePlayer} canPass />);
    const end = screen.getByRole("button", { name: /^end turn$/i });
    expect(end).toBeDisabled();
    expect(end).toHaveAttribute("title", "Finish the production decision first.");
  });

  it("disables End turn while Thunder's Edge is waiting to be placed", () => {
    const activePlayer = {
      bonusAction: false,
      passed: false,
      tookActionThisTurn: true,
      turnEndedEarly: false,
    } as unknown as PlayerData;
    const blocked = {
      ...gameState,
      thundersEdge: { pendingPlacement: true },
    } as unknown as GameState;
    render(<PhaseControls gameState={blocked} activePlayer={activePlayer} canPass />);
    const end = screen.getByRole("button", { name: /^end turn$/i });
    expect(end).toBeDisabled();
    expect(end).toHaveAttribute("title", "Place Thunder's Edge first.");
  });

  it("keeps End turn hidden while the held end-of-turn window is open", () => {
    const activePlayer = {
      bonusAction: false,
      passed: false,
      tookActionThisTurn: false,
      turnEndedEarly: true,
    } as unknown as PlayerData;
    const open = {
      ...gameState,
      pendingWindow: {
        windowType: "REACTION",
        context: { event: "turn", moment: "end" },
      },
    } as unknown as GameState;
    render(<PhaseControls gameState={open} activePlayer={activePlayer} canPass />);
    expect(screen.queryByRole("button", { name: /^(end|finish) turn$/i })).toBeNull();
    expect(screen.getByText(/^End of turn\./)).toBeInTheDocument();
  });
});

describe("GameStatePanel collapsed plate (PT-10)", () => {
  it("shortens the phase label and exposes the full faction name in the title", () => {
    const header = plateHeaderText({
      label: "Action phase",
      round: 2,
      isOpen: false,
      activeName: "The Vuil'Raith",
    });
    expect(header.label).toBe("Action · R2");
    expect(header.meta).toBe("The Vuil'Raith");

    render(
      <PlateHeader
        label={header.label}
        meta={header.meta}
        metaTitle={header.metaTitle}
        isOpen={false}
        onToggle={() => {}}
        onHandlePointerDown={() => {}}
        onResetPosition={() => {}}
      />,
    );
    expect(screen.getByText("Action · R2")).toBeInTheDocument();
    const name = screen.getByText("The Vuil'Raith");
    expect(name).toHaveAttribute("title", "The Vuil'Raith");
  });

  it("open plate keeps the full phase label and the round as meta", () => {
    const header = plateHeaderText({
      label: "Action phase",
      round: 2,
      isOpen: true,
      activeName: "The Vuil'Raith",
    });
    expect(header).toEqual({ label: "Action phase", meta: "R2" });
  });
});
