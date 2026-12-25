import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { OfferView } from "@/api/useOffers";
import { useBattleDecisionSlot } from "@/domains/battle/battleDecisionSlot";
import type { HeldPlayData } from "@/entities/data/types";
import { DecisionCenter } from "./AbilityPrompts";

/*
 * T-0707: whenever the top bar says the controlled seat is deciding ("deciding whether to use an
 * ability" / "making a required choice"), a decision surface exists on screen. The sweep caught
 * host test mode (network host without a seat, `controlAll`) where the Decisions column filtered
 * every offer out; a REACTION `pendingWindow` without a `reactionPause` shows its offer here too.
 */

const meRef: {
  current: {
    network: boolean;
    host?: boolean;
    player_id?: string | null;
    authenticated?: boolean;
    spectator?: boolean;
  };
} = {
  current: { network: true, host: true, player_id: null, authenticated: true, spectator: false },
};
const postHeld = vi.hoisted(() => vi.fn(() => Promise.resolve(true)));
const stubPlaySeq = vi.hoisted(() => ({ current: undefined as number | undefined }));
const deskRef: { current: { discordId: string } | null } = { current: null };
const gameStateRef: { current: Record<string, unknown> } = { current: {} };
const offersRef: { current: OfferView[] } = { current: [] };

const offer = (over: Partial<OfferView>): OfferView => ({
  id: "of15",
  player_id: "p4",
  owner_id: "p4",
  name: "Self-Assembly Routines: place a mech",
  label: "Self-Assembly Routines: place a mech",
  text: "",
  mandatory: false,
  inputs: [],
  ...over,
});

type OpenTable = { opener: string; partner: string; ready: string[]; prefilled: boolean; stamp: number };

function setState({
  me = { network: true, host: true, player_id: null, authenticated: true, spectator: false },
  offers = [],
  pendingOffers = [],
  pendingWindow = null,
  transactionTables = [],
  heldPlay = null,
}: {
  me?: typeof meRef.current;
  offers?: OfferView[];
  pendingOffers?: { id: string; playerId: string; mandatory: boolean; label: string }[];
  pendingWindow?: unknown;
  transactionTables?: OpenTable[];
  heldPlay?: HeldPlayData | null;
}) {
  meRef.current = me;
  offersRef.current = offers;
  gameStateRef.current = {
    pendingOffers,
    pendingWindow,
    reactionPause: null,
    heldPlay,
    queuedPlays: [],
    transactionTables,
  };
}

vi.mock("@tanstack/react-query", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@tanstack/react-query")>()),
  useQuery: () => ({ data: [], refetch: vi.fn() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: gameStateRef.current }),
}));
vi.mock("@/api/useOffers", () => ({
  useOffers: () => ({ data: offersRef.current, refetch: vi.fn() }),
  useOfferActions: () => ({ accept: vi.fn(), decline: vi.fn() }),
}));
vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useActivityFeed: () => ({ data: undefined }),
}));
vi.mock("@/api/useOpenWindows", () => ({
  useOpenWindows: () => ({ data: [] }),
}));
vi.mock("@/state/useGameContext", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/state/useGameContext")>()),
  useGameData: () => ({ playerData: [] }),
}));
vi.mock("@/domains/network/useNetworkMe", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/domains/network/useNetworkMe")>()),
  useNetworkMe: () => ({ data: meRef.current }),
}));
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => false,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => deskRef.current,
}));
vi.mock("@/api/useActionCard", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useActionCard")>()),
  postHeld,
  useActionCardPlayability: () => ({
    data: { sabo1: { card_id: "sabo1", playable: true, reason: null, implemented: true, reaction: true } },
  }),
}));
vi.mock("@/api/useFactionComponents", () => ({ usePromissoryPlayability: () => ({ data: undefined }) }));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({ data: { actionCards: ["sabo1"], promissoryNotes: [] } }),
}));
vi.mock("@/hooks/useFactionColors", () => ({ useFactionColors: () => ({}) }));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => ({ players: {}, systemName: (pos: string) => pos, systemHint: () => "" }),
}));
vi.mock("@/shared/audio/uiSounds", () => ({ playUi: vi.fn() }));
vi.mock("./ResearchOfferOverlay", () => ({
  isResearchOffer: (offer: OfferView) => offer.inputs.some((input) => input.kind === "research"),
  ResearchOfferOverlay: ({ offer }: { offer: OfferView }) => (
    <div role="dialog" aria-label={`Research: ${offer.name}`} />
  ),
}));
// Keep the real share row logic (tradingTableRows) for the pill count; only replace the renderer
// with a stand-in row so a column exists to minimize.
vi.mock("./TransactionOfferPrompt", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./TransactionOfferPrompt")>();
  return {
    ...actual,
    TransactionOfferPrompt: ({
      gameState,
    }: {
      gameState?: { transactionTables?: unknown[] };
    }) =>
      (gameState?.transactionTables ?? []).length > 0 ? (
        <div role="group" aria-label="Trading table with p2" data-decision-zone="" />
      ) : null,
  };
});
// A stub hand row that "plays" a card through the real `onPlay` seam, with the seq the
// row carries (T-0873) - the modal stub then shows the seq the center forwarded to it.
vi.mock("./HandReactionPrompts", () => ({
  HandReactionRows: ({
    onPlay,
  }: {
    onPlay: (play: {
      playerId: string;
      tab: "actions" | "notes";
      id: string;
      name: string;
      seq?: number;
    }) => void;
  }) => (
    <button
      type="button"
      onClick={() =>
        onPlay({ playerId: "p1", tab: "actions", id: "blitz1", name: "Blitz", seq: stubPlaySeq.current })
      }
    >
      Play stubbed Blitz
    </button>
  ),
}));
vi.mock("@/domains/game-shell/components/TurnControls/ActionCardPlayModal", () => ({
  ActionCardPlayModal: ({ seq, over }: { seq?: number; over?: boolean }) => (
    <div
      role="dialog"
      aria-label="Action card play window"
      data-seq={seq === undefined ? "none" : String(seq)}
      data-over={over}
    />
  ),
}));
vi.mock("@/domains/game-shell/components/TurnControls/FactionComponentUseModal", () => ({
  FactionComponentUseModal: () => null,
}));
vi.mock("@/domains/game-shell/components/ActivityPanel/RecentActivity", () => ({
  RecentActivity: () => null,
}));

const center = () =>
  render(
    <MemoryRouter>
      <DecisionCenter />
    </MemoryRouter>,
  );

beforeEach(() => {
  stubPlaySeq.current = undefined;
  postHeld.mockClear();
  deskRef.current = null;
  setState({});
});

afterEach(() => {
  localStorage.clear();
});

describe("DecisionCenter decision surfaces (T-0707)", () => {
  it("host test mode (network host with no seat) shows another seat's pending offer", () => {
    setState({
      offers: [offer({ id: "of15", player_id: "p4" })],
      pendingOffers: [
        { id: "of15", playerId: "p4", mandatory: false, label: "Self-Assembly Routines: place a mech" },
      ],
    });
    center();
    expect(
      screen.getByRole("group", { name: "Decision: Self-Assembly Routines: place a mech" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Place a mech/ })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Decisions" })).toBeVisible();
  });

  it("a seated network player still sees only their own seat's offer", () => {
    setState({
      me: {
        network: true,
        host: true,
        player_id: "p1",
        authenticated: true,
        spectator: false,
      },
      offers: [offer({ id: "of15", player_id: "p4" })],
      pendingOffers: [
        { id: "of15", playerId: "p4", mandatory: false, label: "Self-Assembly Routines: place a mech" },
      ],
    });
    center();
    expect(screen.queryByRole("group", { name: /Decision: Self-Assembly/ })).toBeNull();
  });

  it("host test mode shows a research offer through the full research overlay", () => {
    setState({
      offers: [
        offer({
          id: "of34",
          player_id: "p1",
          name: "Divert Funding",
          label: "Divert Funding: research another technology",
          mandatory: true,
          inputs: [
            { kind: "research", key: "research", label: "Research", hint: "", research: {} },
          ],
        }),
      ],
      pendingOffers: [
        { id: "of34", playerId: "p1", mandatory: true, label: "Divert Funding: research another technology" },
      ],
    });
    center();
    expect(screen.getByRole("dialog", { name: "Research: Divert Funding" })).toBeInTheDocument();
  });

  it("yielded to a phase window: the Decisions pill stays visible and opens the offer", async () => {
    setState({
      offers: [offer({ id: "of15", player_id: "p4" })],
      pendingOffers: [
        { id: "of15", playerId: "p4", mandatory: false, label: "Self-Assembly Routines: place a mech" },
      ],
    });
    render(
      <MemoryRouter>
        <DecisionCenter />
        <div data-phase-window="" aria-label="Status phase" />
      </MemoryRouter>,
    );
    const pill = await screen.findByRole("button", { name: /Decisions/ });
    expect(pill).toHaveTextContent("+1");
    expect(screen.queryByRole("group", { name: /Decision: Self-Assembly/ })).toBeNull();
    await act(async () => {
      fireEvent.click(pill);
      await Promise.resolve();
    });
    expect(
      await screen.findByRole("group", { name: "Decision: Self-Assembly Routines: place a mech" }),
    ).toBeInTheDocument();
  });

  it("minimized: only the opener's open table still shows the Decisions pill with +1", async () => {
    setState({
      me: { network: true, host: false, player_id: "p1", authenticated: true, spectator: false },
      transactionTables: [
        { opener: "p1", partner: "p2", ready: [], prefilled: false, stamp: 1 },
      ],
    });
    center();
    expect(await screen.findByRole("group", { name: /Trading table/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Minimize decisions to see the board" }));
    const pill = await screen.findByRole("button", { name: /Decisions/ });
    expect(pill).toHaveTextContent("+1");
    expect(screen.queryByRole("group", { name: /Trading table/ })).toBeNull();
  });

  it("yielded behind a phase window: the opener's open table yields a Decisions pill with +1", async () => {
    setState({
      me: { network: true, host: false, player_id: "p1", authenticated: true, spectator: false },
      transactionTables: [
        { opener: "p1", partner: "p2", ready: [], prefilled: false, stamp: 1 },
      ],
    });
    render(
      <MemoryRouter>
        <DecisionCenter />
        <div data-phase-window="" aria-label="Status phase" />
      </MemoryRouter>,
    );
    const pill = await screen.findByRole("button", { name: /Decisions/ });
    expect(pill).toHaveTextContent("+1");
    expect(screen.queryByRole("group", { name: /Trading table/ })).toBeNull();
  });

  it("yielded in host test mode (seatless host) counts one per open table", async () => {
    setState({
      transactionTables: [
        { opener: "p1", partner: "p2", ready: [], prefilled: false, stamp: 1 },
      ],
    });
    render(
      <MemoryRouter>
        <DecisionCenter />
        <div data-phase-window="" aria-label="Status phase" />
      </MemoryRouter>,
    );
    const pill = await screen.findByRole("button", { name: /Decisions/ });
    expect(pill).toHaveTextContent("+1");
  });

  it("a just-passed hand card opened from Decisions forwards its seq to the play window (T-0873)", () => {
    setState({
      me: {
        network: true,
        host: false,
        player_id: "p1",
        authenticated: true,
        spectator: false,
      },
    });
    stubPlaySeq.current = 77;
    center();
    fireEvent.click(screen.getByRole("button", { name: "Play stubbed Blitz" }));
    expect(screen.getByRole("dialog", { name: "Action card play window" })).toHaveAttribute(
      "data-seq",
      "77",
    );
  });

  it("a hand card in an open window forwards no seq to the play window (T-0873)", () => {
    setState({
      me: {
        network: true,
        host: false,
        player_id: "p1",
        authenticated: true,
        spectator: false,
      },
    });
    center();
    fireEvent.click(screen.getByRole("button", { name: "Play stubbed Blitz" }));
    expect(screen.getByRole("dialog", { name: "Action card play window" })).toHaveAttribute(
      "data-seq",
      "none",
    );
  });

  it("minimized: the Decisions pill stays visible and restores the offer", async () => {
    setState({
      offers: [offer({ id: "of15", player_id: "p4" })],
      pendingOffers: [
        { id: "of15", playerId: "p4", mandatory: false, label: "Self-Assembly Routines: place a mech" },
      ],
    });
    center();
    fireEvent.click(screen.getByRole("button", { name: "Minimize decisions to see the board" }));
    const pill = await screen.findByRole("button", { name: /Decisions/ });
    expect(pill).toHaveTextContent("+1");
    expect(screen.queryByRole("group", { name: /Decision: Self-Assembly/ })).toBeNull();
    await act(async () => {
      fireEvent.click(pill);
      await Promise.resolve();
    });
    expect(
      await screen.findByRole("group", { name: "Decision: Self-Assembly Routines: place a mech" }),
    ).toBeInTheDocument();
  });
});

describe("a reaction in the Decisions center (T-0908)", () => {
  const seat = { network: true, host: false, player_id: "p1", authenticated: true, spectator: false };
  const held: HeldPlayData = {
    playerId: "p2", cardId: "dh1", cardName: "Direct Hit", text: "", openedAt: 1, holdSeconds: 10, eligible: ["p1"], passed: [],
  };
  const everything = (heldPlay: HeldPlayData | null) => {
    deskRef.current = { discordId: "p1" };
    setState({
      me: seat,
      heldPlay,
      offers: [offer({ id: "of1", player_id: "p1" })],
      pendingOffers: [{ id: "of1", playerId: "p1", mandatory: false, label: "Self-Assembly Routines: place a mech" }],
      transactionTables: [{ opener: "p2", partner: "p1", ready: [], prefilled: false, stamp: 1 }],
    });
  };
  const withWindow = (extra: Record<string, string>) => (
    <MemoryRouter>
      <DecisionCenter />
      <div {...extra} aria-label="Other window" />
    </MemoryRouter>
  );

  it("Sabotage is open; the trade offer and the ability are rows below it, in this order", () => {
    everything(held);
    center();
    expect(screen.getByRole("button", { name: "Play Sabotage" })).toBeVisible();
    expect(screen.queryByRole("button", { name: /Place a mech/ })).toBeNull();
    const order = [
      screen.getByRole("status", { name: "Sabotage window" }),
      screen.getByRole("group", { name: "Trading table with p2" }),
      screen.getByRole("group", { name: /Decision: Self-Assembly/ }),
    ];
    for (const [i, box] of order.slice(1).entries())
      expect(order[i].compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Show details: Self-Assembly/ }));
    expect(screen.getByRole("button", { name: /Place a mech/ })).toBeVisible();
    expect(screen.getByRole("button", { name: "Play Sabotage" })).toBeVisible();
  });

  it("stays on the screen beside a phase window, with no pill", async () => {
    everything(held);
    render(withWindow({ "data-phase-window": "", "data-decision-zone": "" }));
    await act(async () => void (await Promise.resolve()));
    expect(screen.getByRole("button", { name: "Play Sabotage" })).toBeVisible();
    expect(screen.queryByRole("button", { name: /^Decisions/ })).toBeNull();
  });

  it("comes back when the player had minimized the panel, and stays beside its own form", () => {
    everything(null);
    const view = center();
    fireEvent.click(screen.getByRole("button", { name: "Minimize decisions to see the board" }));
    vi.useFakeTimers();
    try {
      everything(held);
      view.rerender(<MemoryRouter><DecisionCenter /></MemoryRouter>);
      act(() => void vi.advanceTimersByTime(400));
      fireEvent.click(screen.getByRole("button", { name: "Play Sabotage" }));
      expect(screen.getByRole("dialog", { name: "Action card play window" })).toBeVisible();
      expect(screen.getByRole("button", { name: "Pass" })).toBeVisible();
      expect(screen.queryByRole("group", { name: "Trading table with p2" })).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("a form opened from it says when the window is over - and only then", () => {
    vi.useFakeTimers();
    try {
      everything(held);
      const view = center();
      const show = (heldPlay: HeldPlayData | null) => {
        everything(heldPlay);
        view.rerender(<MemoryRouter><DecisionCenter /></MemoryRouter>);
        act(() => void vi.advanceTimersByTime(400));
      };
      fireEvent.click(screen.getByRole("button", { name: "Play Sabotage" }));
      const form = () => screen.getByRole("dialog", { name: "Action card play window" });
      expect(form()).toHaveAttribute("data-over", "false");
      show({ ...held, extensions: 1 });
      expect(form()).toHaveAttribute("data-over", "false");
      show({ ...held, passed: ["p1"] }); // passed beside the open form
      expect(form()).toHaveAttribute("data-over", "true");
      show(held);
      expect(form()).toHaveAttribute("data-over", "false"); // Undo
      show(null);
      expect(form()).toHaveAttribute("data-over", "true");
    } finally {
      vi.useRealTimers();
    }
  });

  it("a card played from an ordinary row does not depend on a window", () => {
    everything(null);
    center();
    fireEvent.click(screen.getByRole("button", { name: "Play stubbed Blitz" }));
    expect(screen.getByRole("dialog", { name: "Action card play window" })).toHaveAttribute("data-over", "false");
  });

  it("a client without a seat neither sees the reaction of the player at the turn nor asks for them", () => {
    vi.useFakeTimers();
    try {
      everything(held);
      meRef.current = { ...seat, player_id: null };
      center();
      act(() => void vi.advanceTimersByTime(3000));
      expect(screen.queryByRole("button", { name: "Play Sabotage" })).toBeNull();
      expect(postHeld).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
    }
  });

  it("in a battle it stands in the battle's own column, and above it while a relic is revealed", async () => {
    everything(held);
    const column = document.createElement("div");
    document.body.append(column);
    act(() => useBattleDecisionSlot.getState().setNode(column));
    try {
      const view = render(withWindow({}));
      expect(column).toContainElement(screen.getByRole("button", { name: "Play Sabotage" }));
      view.rerender(
        <MemoryRouter>
          <DecisionCenter />
          <div data-fullscreen-overlay="" data-blocking-scene="" />
        </MemoryRouter>,
      );
      await act(async () => void (await Promise.resolve()));
      expect(column).not.toContainElement(screen.getByRole("button", { name: "Play Sabotage" }));
    } finally {
      act(() => useBattleDecisionSlot.getState().setNode(null));
      column.remove();
    }
  });
});
