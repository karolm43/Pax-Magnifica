import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Popover } from "@/ds";
import type { GameSetup } from "@/entities/data/types";
import { StrategyCardTable } from "@/domains/game-shell/components/StrategyCardTable/StrategyCardTable";
import { GameSetupOverlay } from "@/domains/setup/GameSetupOverlay";
import { AppModal } from "@/shared/ui/AppModal";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { DecisionRank, MANDATORY_RANK, TRADE_RANK } from "@/shared/ui/DecisionFrame/decisionRows";
import { buttonClass } from "@/ds";
import { DecisionColumn } from "./DecisionColumn";

/** Game the strategy table / Game setup read (T-0496); outside those tests nothing is open. */
const game: { phase: string; setup: GameSetup | null } = { phase: "action", setup: null };

vi.mock("@/api/useGameState", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useGameState")>()),
  useGameState: () => ({
    data: {
      phase: game.phase,
      setup: game.setup,
      activePlayer: "red",
      speaker: "red",
      seatingOrder: ["red"],
      strategyPickCount: 1,
    },
    isPending: false,
  }),
}));
vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useStrategyCards: () => ({
    data: [
      {
        initiative: 1,
        id: "pok1leadership",
        name: "Leadership",
        primary_texts: [],
        secondary_texts: [],
        colour_hex_code: null,
        trade_goods: 0,
        picked_by: null,
        exhausted: false,
      },
    ],
  }),
  useBoardEditor: () => ({
    pickStrategyCard: vi.fn(),
    nextPhase: vi.fn(),
    skipPhase: vi.fn(),
    setSpeaker: vi.fn(),
    setupSecret: vi.fn(),
    setupHome: vi.fn(),
    setupSkip: vi.fn(),
  }),
}));
vi.mock("@/state/useGameContext", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/state/useGameContext")>()),
  useGameData: () => ({
    playerData: [
      { discordId: "p-red", color: "red", faction: "sol", displayName: "Federation of Sol", scs: [] },
    ],
  }),
}));
vi.mock("@/domains/network/useNetworkMe", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/domains/network/useNetworkMe")>()),
  useCanActAs: () => () => true,
  useNetworkMe: () => ({ data: { network: false, spectator: false } }),
}));

afterEach(() => {
  game.phase = "action";
  game.setup = null;
});

/** A row source with nothing to show (no invite, no open window): renders nothing. */
function Nothing() {
  return null;
}

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false } },
});

/** The column with one required decision, next to the game's own windows. */
function ColumnBesideGame() {
  return (
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <DecisionColumn
          required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
          optional={<Nothing />}
          onMinimize={() => {}}
        />
        <StrategyCardTable />
        <GameSetupOverlay />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

const flush = () =>
  act(async () => {
    await Promise.resolve();
  });

describe("DecisionColumn (DecisionCenter layout)", () => {
  /** Sabotage, a trade offer and an optional ability at once; the frames mount in the wrong order on purpose. */
  function Three({ reaction = true, other = false }: { reaction?: boolean; other?: boolean }) {
    return (
      <>
        <DecisionColumn
          live={reaction}
          reactions={reaction && <DecisionFrame ariaLabel="Sabotage window" title="Sabotage" pinned shortcuts={false} onUse={onReact} useLabel="Play Sabotage" />}
          required={
            <>
              <DecisionRank value={TRADE_RANK}>
                <DecisionFrame ariaLabel="Trading table" title="Trade" shortcuts={false} onUse={() => {}} useLabel="Open the table" />
              </DecisionRank>
              <DecisionRank value={MANDATORY_RANK}>
                <DecisionFrame ariaLabel="Decision: Magen" title="Magen" required onUse={onMandatory} useLabel="Confirm" />
              </DecisionRank>
            </>
          }
          optional={<DecisionFrame ariaLabel="Available now: hero" title="Hero" shortcuts={false} onUse={() => {}} useLabel="Use hero" />}
          onMinimize={() => {}}
        />
        {other && <div data-fullscreen-overlay="" data-blocking-scene="" />}
      </>
    );
  }
  const onReact = vi.fn();
  const onMandatory = vi.fn();
  const open = () =>
    ["Play Sabotage", "Confirm", "Open the table", "Use hero"].filter((name) =>
      screen.queryByRole("button", { name: new RegExp(`^${name}`) }),
    );

  it("a reaction is open and everything else is a row; without it the mandatory decision opens (T-0908)", () => {
    const view = render(<Three />);
    expect(open()).toEqual(["Play Sabotage"]);
    expect(screen.queryByRole("button", { name: /Hide details: Sabotage/ })).toBeNull(); // cannot be folded
    // Enter does not reach a folded row.
    fireEvent.keyDown(window, { key: "Enter" });
    expect(onMandatory).not.toHaveBeenCalled();
    // A click opens one row, and the reaction stays.
    fireEvent.click(screen.getByRole("button", { name: "Show details: Trade" }));
    expect(open()).toEqual(["Play Sabotage", "Open the table"]);
    fireEvent.click(screen.getByRole("button", { name: "Show details: Hero" }));
    expect(open()).toEqual(["Play Sabotage", "Use hero"]);
    fireEvent.click(screen.getByRole("button", { name: "Hide details: Hero" }));
    expect(open()).toEqual(["Play Sabotage"]);
    view.unmount();
    render(<Three reaction={false} />);
    expect(open()).toEqual(["Confirm"]);
  });

  it("gold only on what the game waits for: not on a trade offer or a card one may also use (T-0909)", () => {
    render(<Three />);
    const gold = (name: RegExp) => screen.getByRole("button", { name }).className.includes(buttonClass("primary", "sm"));
    expect(gold(/^Play Sabotage/)).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Show details: Magen" }));
    expect(gold(/^Confirm/)).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Show details: Trade" }));
    expect(gold(/^Open the table/)).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Show details: Hero" }));
    expect(gold(/^Use hero/)).toBe(false);
  });

  it("a reaction that arrives folds the row the player had open", async () => {
    const view = render(<Three reaction={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Show details: Trade" }));
    expect(open()).toEqual(["Open the table"]);
    view.rerender(<Three />);
    await flush();
    expect(open()).toEqual(["Play Sabotage"]);
  });

  it("with a scene or a window open the reaction stays open and cannot be minimized (T-0908)", async () => {
    const view = render(<Three other />);
    await flush();
    const column = screen.getByRole("region", { name: "Decisions" });
    expect(column).not.toHaveAttribute("data-collapsed");
    expect(column).toHaveAttribute("data-live");
    expect(open()).toEqual(["Play Sabotage"]);
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
    view.rerender(<Three other reaction={false} />);
    await flush();
    expect(column).toHaveAttribute("data-collapsed");
  });

  it("nothing pending: no column at all (no idle box, nothing for screen readers)", () => {
    render(<DecisionColumn required={<Nothing />} optional={<Nothing />} onMinimize={() => {}} />);
    expect(screen.queryByRole("region", { name: "Decisions" })).toBeNull();
    expect(screen.queryByText(/Nothing to decide/)).toBeNull();
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
  });

  it("required decisions are expanded above the optional section", () => {
    render(
      <DecisionColumn
        required={<DecisionFrame ariaLabel="Decision: Assault Cannon" title="Assault Cannon" required onUse={() => {}} useLabel="Confirm" />}
        optional={
          <DecisionFrame
            ariaLabel="Available now: Sardakk hero"
            title="Sardakk hero"
            text="After you move ships into a system, you may do something."
            onUse={() => {}}
            useLabel="Use Sardakk hero"
            shortcuts={false}
          />
        }
      />,
    );
    expect(screen.getByRole("region", { name: "Decisions" })).toBeInTheDocument();
    const required = screen.getByRole("group", { name: "Required decisions" });
    const optional = screen.getByRole("region", { name: "Optional decisions" });
    expect(required.compareDocumentPosition(optional) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // Required: full frame with its button.
    expect(screen.getByRole("button", { name: /^Confirm/ })).toBeInTheDocument();
    // Optional: a collapsed row until clicked.
    expect(screen.queryByRole("button", { name: "Use Sardakk hero" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show details: Sardakk hero" }));
    expect(screen.getByRole("button", { name: "Use Sardakk hero" })).toBeInTheDocument();
  });

  it("only optional prompts: no empty required box; the section collapses from its heading", () => {
    render(
      <DecisionColumn
        required={<Nothing />}
        optional={
          <>
            <DecisionFrame ariaLabel="Available now: A" title="A" />
            <DecisionFrame ariaLabel="Available now: B" title="B" />
          </>
        }
      />,
    );
    expect(screen.queryByRole("group", { name: "Required decisions" })).toBeNull();
    const head = screen.getByRole("button", { name: /Optional/ });
    expect(head).toHaveTextContent("2");
    expect(head).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("group", { name: "Available now: A" })).toBeInTheDocument();
    fireEvent.click(head);
    expect(head).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("group", { name: "Available now: A" })).toBeNull();
  });

  it("collapses to its bar while another window is open; the bar shows it on demand (T-0435)", async () => {
    function Screen({ fleetPool }: { fleetPool: boolean }) {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
            optional={<DecisionFrame ariaLabel="Available now: B" title="B" />}
            onMinimize={() => {}}
          />
          <AppModal floating opened={fleetPool} onClose={() => {}} title="Fleet pool exceeded">
            pick ships
          </AppModal>
        </>
      );
    }
    const view = render(<Screen fleetPool={false} />);
    const region = screen.getByRole("region", { name: "Decisions" });
    expect(region).not.toHaveAttribute("data-collapsed");
    expect(screen.getByRole("group", { name: "Decision: A" })).toBeInTheDocument();

    // MutationObserver callbacks are microtasks: the async act lets them run.
    await act(async () => {
      view.rerender(<Screen fleetPool />);
      await Promise.resolve();
    });
    expect(screen.getByRole("dialog", { name: "Fleet pool exceeded" })).toBeInTheDocument();
    expect(region).toHaveAttribute("data-collapsed");
    expect(screen.queryByRole("group", { name: "Decision: A" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
    const show = screen.getByRole("button", { name: "Show decisions (2 waiting)" });
    expect(show).toHaveAttribute("aria-expanded", "false");

    // Expanding by click still works while the other window stays open.
    fireEvent.click(show);
    expect(region).not.toHaveAttribute("data-collapsed");
    expect(screen.getByRole("group", { name: "Decision: A" })).toBeInTheDocument();

    // The other window closes, then opens again: the column yields again.
    await act(async () => {
      view.rerender(<Screen fleetPool={false} />);
      await Promise.resolve();
    });
    expect(region).not.toHaveAttribute("data-collapsed");
    await act(async () => {
      view.rerender(<Screen fleetPool />);
      await Promise.resolve();
    });
    expect(region).toHaveAttribute("data-collapsed");
  });

  it("collapsed: Enter / Esc do not answer the offer the player cannot see (T-0435 review 1)", async () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    function Screen({ fleetPool }: { fleetPool: boolean }) {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={onUse} onSkip={onSkip} />}
            optional={<Nothing />}
          />
          <AppModal
            floating
            opened={fleetPool}
            onClose={() => {}}
            closeOnEscape={false}
            withCloseButton={false}
            title="Fleet pool exceeded"
          >
            pick ships
          </AppModal>
        </>
      );
    }
    const view = render(<Screen fleetPool />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("region", { name: "Decisions" })).toHaveAttribute("data-collapsed");
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).not.toHaveBeenCalled();
    expect(onSkip).not.toHaveBeenCalled();
    // The other window closes: the offer is shown again and its keys work again.
    await act(async () => {
      view.rerender(<Screen fleetPool={false} />);
      await Promise.resolve();
    });
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("the Report a bug window does not fold the column (T-0922)", async () => {
    render(
      <>
        <DecisionColumn
          required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
          optional={<Nothing />}
          onMinimize={() => {}}
        />
        <AppModal opened onClose={() => {}} title="Report a bug">
          <div data-bug-report-window="">form</div>
        </AppModal>
      </>,
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("dialog", { name: "Report a bug" })).toBeInTheDocument();
    const column = screen.getByRole("region", { name: "Decisions", hidden: true });
    expect(column).not.toHaveAttribute("data-collapsed");
    expect(screen.getByRole("group", { name: "Decision: A", hidden: true })).toBeInTheDocument();
  });

  it("an open ds Popover or its own decision frames do not collapse it", async () => {
    render(
      <>
        <DecisionColumn
          required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
          optional={<Nothing />}
        />
        <Popover opened>
          <Popover.Target>
            <button type="button">Help</button>
          </Popover.Target>
          <Popover.Dropdown>
            <p>How fleet pools work</p>
          </Popover.Dropdown>
        </Popover>
      </>,
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByText("How fleet pools work")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Decisions" })).not.toHaveAttribute("data-collapsed");
  });

  it("docked in the battle window: the decisions without a bar to drag or minimize", () => {
    render(
      <DecisionColumn
        docked
        required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
        optional={<Nothing />}
        onMinimize={() => {}}
      />,
    );
    expect(screen.getByRole("region", { name: "Decisions" })).toHaveAttribute("data-docked");
    expect(screen.getByRole("group", { name: "Decision: A" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
  });

  it("yields to the strategy card table, and comes back while the table is minimized (T-0496 H)", async () => {
    const view = render(<ColumnBesideGame />);
    await flush();
    const column = screen.getByRole("region", { name: "Decisions" });
    expect(column).not.toHaveAttribute("data-collapsed");

    game.phase = "strategy";
    await act(async () => {
      view.rerender(<ColumnBesideGame />);
      await Promise.resolve();
    });
    expect(screen.getByRole("region", { name: "Strategy Cards on the table" })).toBeInTheDocument();
    expect(column).toHaveAttribute("data-collapsed");
    expect(screen.getByRole("button", { name: "Show decisions (1 waiting)" })).toBeInTheDocument();

    // Only the table's bar is left: no window to give way to.
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Collapse strategy cards" }));
      await Promise.resolve();
    });
    expect(column).not.toHaveAttribute("data-collapsed");
  });

  it("yields to the Game setup window (T-0496 I)", async () => {
    game.setup = {
      stage: "CUSTODIANS",
      speakerId: "p-red",
      chooserId: null,
      pending: [],
      simultaneous: false,
      candidatesFor: null,
      players: [
        { id: "p-red", name: "Red", color: "red", faction: "sol", isBot: false, chosen: true },
      ],
      candidates: [],
      custodiansPlaced: false,
      stage1Hidden: 5,
      stage2Hidden: 5,
    };
    render(<ColumnBesideGame />);
    await flush();
    expect(screen.getByRole("dialog", { name: "Game setup" })).toBeInTheDocument();
    // The setup window is modal: the column is outside the accessibility tree, so `hidden: true`.
    const column = screen.getByRole("region", { name: "Decisions", hidden: true });
    expect(column).toHaveAttribute("data-collapsed");
    expect(screen.getByRole("group", { name: "Decision: A", hidden: true })).not.toBeVisible();
  });

  it("cards cut at the lower edge: a 'More below' row under the scrolling body (T-0496 E)", async () => {
    render(
      <DecisionColumn
        required={
          <>
            <DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />
            <DecisionFrame ariaLabel="Decision: B" title="B" onUse={() => {}} />
          </>
        }
        optional={<Nothing />}
      />,
    );
    await flush();
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();

    // jsdom has no layout: the body (the scroller) reports 600 px of cards in a 200 px slot.
    const body = screen.getByRole("group", { name: "Required decisions" }).parentElement as HTMLElement;
    Object.defineProperty(body, "scrollHeight", { configurable: true, value: 600 });
    Object.defineProperty(body, "clientHeight", { configurable: true, value: 200 });
    const scrollBy = vi.fn();
    body.scrollBy = scrollBy;
    await act(async () => {
      fireEvent.scroll(body);
      await Promise.resolve();
    });
    const cue = screen.getByRole("button", { name: "More below" });
    // Its own row: never on top of a card's sticky Skip / Use footer.
    expect(body.contains(cue)).toBe(false);
    fireEvent.click(cue);
    expect(scrollBy).toHaveBeenCalledWith({ top: 140, behavior: "smooth" });

    // Scrolled to the end: the cue goes.
    body.scrollTop = 400;
    await act(async () => {
      fireEvent.scroll(body);
      await Promise.resolve();
    });
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });
});
