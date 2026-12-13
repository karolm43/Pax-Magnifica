/*
 * The spectator gate (T-0475): `useDeskPlayer` is the one source both the hand dock
 * (`BottomHandDock`) and the turn controls (`TurnControls`) render from, and both return
 * `null` without a desk player — so a spectator must get no desk player at all.
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { NetworkMe } from "@/domains/network/useNetworkMe";

const mocks = vi.hoisted(() => ({ me: null as NetworkMe | null }));

vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: mocks.me }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { activeTurnPlayer: "red", speaker: "red" } }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [{ faction: "sol", color: "red", discordId: "p1", displayName: "Ania" }],
  }),
}));

import { useDeskPlayer } from "./useDeskPlayer";

function Desk() {
  const player = useDeskPlayer();
  return <div>{player ? `Desk: ${player.faction}` : "No desk player"}</div>;
}

const renderDesk = () =>
  render(
    <MemoryRouter>
      <Desk />
    </MemoryRouter>,
  );

describe("useDeskPlayer spectator gate", () => {
  beforeEach(() => {
    mocks.me = null;
  });

  it("gives a spectator no desk player, so no hand or turn controls render", () => {
    mocks.me = { network: true, authenticated: true, player_id: null, host: false, spectator: true };
    renderDesk();
    expect(screen.getByText("No desk player")).toBeVisible();
  });

  it("gives a seated/local viewer the turn player as before", () => {
    mocks.me = { network: false, authenticated: true, player_id: null, host: true };
    renderDesk();
    expect(screen.getByText("Desk: sol")).toBeVisible();
  });
});
