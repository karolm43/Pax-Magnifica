import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { StrategyCardTable } from "@/domains/game-shell/components/StrategyCardTable/StrategyCardTable";
import { useCleanView, useCleanViewStore } from "./cleanView";
import { FoldTab } from "./FoldTab";
import { useCrowdedOut, useTacticalRoom } from "./hudRoom";
import { setTableView } from "./tableNav";
import { useStepAside } from "./useTableView";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  me: { network: true, player_id: "p1", host: false },
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: mocks.gameState }) }));
vi.mock("@/api/useBoardEditor", () => ({ useStrategyCards: () => ({ data: [{ initiative: 1 }] }) }));
vi.mock("@/shared/ui/StrategyCardPicker", () => ({
  StrategyCardPicker: () => <button type="button">Leadership</button>,
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: mocks.me }),
  useCanActAs: () => (id: string | undefined) => id === "p1",
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [
      { discordId: "p1", color: "red", faction: "sol" },
      { discordId: "p2", color: "green", faction: "winnu" },
    ],
  }),
}));

function Panel() {
  const { aside, folded, toggle } = useStepAside();
  return (
    <>
      {aside && (
        <FoldTab slot="turn" name="Turn panel" open={!folded} onToggle={toggle} icon={null}>
          Your turn
        </FoldTab>
      )}
      <section aria-label="Turn actions" style={folded ? { display: "none" } : undefined} />
    </>
  );
}

beforeEach(() => {
  mocks.gameState = { phase: "strategy", activePlayer: "green" };
});
afterEach(() => {
  act(() => {
    setTableView("board");
    useCleanViewStore.setState({ clean: false });
  });
});

describe("panels in the areas view", () => {
  it("fold to a tab that opens them there; back on the board they are as before", () => {
    render(<Panel />);
    const panel = () => screen.queryByRole("region", { name: "Turn actions" });
    expect(panel()).toBeInTheDocument();
    act(() => setTableView("areas"));
    expect(panel()).toBeNull();
    const tab = screen.getByRole("button", { name: "Turn panel" });
    expect(tab).toHaveAttribute("data-fold-slot", "turn");
    expect(tab).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(tab);
    expect(panel()).toBeInTheDocument();
    act(() => setTableView("board"));
    expect(panel()).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Turn panel" })).toBeNull();
    act(() => setTableView("areas"));
    expect(panel()).toBeNull();
  });

  it("the strategy cards step aside while another player picks, never when the viewer has to", () => {
    const { rerender } = render(<StrategyCardTable />);
    act(() => setTableView("areas"));
    expect(screen.queryByRole("button", { name: "Leadership" })).toBeNull();
    mocks.gameState = { phase: "strategy", activePlayer: "red" };
    rerender(<StrategyCardTable />);
    const card = screen.getByRole("button", { name: "Leadership" });
    expect(card).toBeInTheDocument();
    expect(card.closest("[data-chrome]")).toBeNull();
  });
});

describe("the phase panel during a tactical action", () => {
  function Left({ tactical, bottom }: { tactical: boolean; bottom: number }) {
    useTacticalRoom(tactical);
    const panel = document.createElement("div");
    panel.getBoundingClientRect = () => ({ bottom }) as DOMRect;
    return <Crowd panel={panel} />;
  }
  function Crowd({ panel }: { panel: HTMLElement }) {
    return <output>{useCrowdedOut(panel) ? "folded" : "open"}</output>;
  }

  it("folds only when the tactical window would reach it, and unfolds afterwards", () => {
    const { rerender } = render(<Left tactical={false} bottom={700} />);
    expect(screen.getByRole("status")).toHaveTextContent("open");
    rerender(<Left tactical bottom={700} />); // jsdom: the window is 768 px high
    expect(screen.getByRole("status")).toHaveTextContent("folded");
    rerender(<Left tactical={false} bottom={700} />);
    expect(screen.getByRole("status")).toHaveTextContent("open");
    rerender(<Left tactical bottom={200} />);
    expect(screen.getByRole("status")).toHaveTextContent("open");
  });
});

describe("clean view", () => {
  function Map({ decision = false }: { decision?: boolean }) {
    useCleanView();
    return decision ? <div data-decision-zone="" role="group" aria-label="Decision" /> : null;
  }
  const clean = () => document.documentElement.hasAttribute("data-clean-view");
  const enter = () => act(() => useCleanViewStore.setState({ clean: true }));

  it("Esc brings the interface back", () => {
    render(<Map />);
    enter();
    expect(clean()).toBe(true);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(clean()).toBe(false);
  });

  it("a decision that arrives brings it back; one already open does not", async () => {
    const { rerender } = render(<Map decision />);
    enter();
    const other = document.body.appendChild(document.createElement("i"));
    await act(() => new Promise((done) => setTimeout(done)));
    other.remove();
    expect(clean()).toBe(true);
    rerender(<Map />);
    rerender(<Map decision />);
    await waitFor(() => expect(clean()).toBe(false));
  });

  it("the viewer's own turn brings it back, another player's does not", () => {
    mocks.gameState = { phase: "action", activeTurnPlayer: "green" };
    const { rerender } = render(<Map />);
    enter();
    rerender(<Map />);
    expect(clean()).toBe(true);
    mocks.gameState = { phase: "action", activeTurnPlayer: "red" };
    rerender(<Map />);
    expect(clean()).toBe(false);
  });
});
