import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { StrictMode } from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type {
  Objective,
  PlayerData,
  StatusObjectiveOption,
  StatusPhaseData,
} from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import type { NetworkMe } from "@/domains/network/useNetworkMe";
import { useRevealScreen } from "@/state/revealScreen";
import { MORE_BELOW_SLACK } from "@/shared/ui/MoreBelow";
import { ObjectiveRow, ScoreStep, StatusPhasePanel, StepTip } from "./StatusPhasePanel";
import styles from "./StatusPhasePanel.module.css";

vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("../TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.desk,
}));

/** Full-panel renders (PT-11/PT-19): the data hooks return the fixtures set per test. */
const mocks = vi.hoisted(() => ({
  gameState: null as unknown,
  webData: null as unknown,
  desk: undefined as PlayerData | undefined,
  textsLoading: false,
  redistribute: vi.fn(),
  reveal: vi.fn(async () => {}),
  me: { network: false, host: true, authenticated: true, player_id: null } as NetworkMe,
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));

vi.mock("@/api/usePlayerData", () => ({
  useGameDocument: () => ({ data: mocks.webData, isLoading: mocks.textsLoading }),
  usePlayerData: (_gameId: string, opts?: { select?: (d: never) => unknown }) => ({
    data: opts?.select && mocks.webData ? opts.select(mocks.webData as never) : mocks.webData,
  }),
}));

vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({
    statusScore: vi.fn(),
    statusFinishScoring: vi.fn(),
    statusReveal: mocks.reveal,
    statusRedistribute: mocks.redistribute,
  }),
  useFleetPool: () => ({ data: undefined }),
}));

vi.mock("@/domains/network/useNetworkMe", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/domains/network/useNetworkMe")>();
  return {
    ...actual,
    useCanActAs: () => (id: string) => actual.canActAs(mocks.me, id),
    useNetworkMe: () => ({ data: mocks.me }),
  };
});

/**
 * An objective not coded for the content set (a PAX card with no logic) is inert: the backend
 * sends `manual: false`, so the row must not claim "confirm manually" (R67 §67.8).
 */
function option(over: Partial<StatusObjectiveOption> = {}): StatusObjectiveOption {
  return {
    key: "raise_fleet",
    progress: null,
    threshold: 0,
    ready: false,
    manual: false,
    spend: null,
    ...over,
  };
}

function show(value: StatusObjectiveOption) {
  return render(
    <ObjectiveRow
      name="Raise a Fleet"
      points={1}
      option={value}
      stage="orange"
      scored={false}
      busy={false}
      onScore={() => {}}
    />,
  );
}

describe("ObjectiveRow manual confirmation", () => {
  it("does not offer manual confirmation for an inert objective", () => {
    show(option());
    expect(screen.queryByText("confirm manually")).toBeNull();
    expect(screen.getByRole("button", { name: "Not yet" })).toBeDisabled();
  });

  it("still offers manual confirmation when the backend marks the objective manual", () => {
    show(option({ manual: true, threshold: 5 }));
    expect(screen.getByText("confirm manually")).toBeInTheDocument();
  });
});

/**
 * T-0437 (docs/audit/2026-12-09/WINDOWS_REVIEW.md N6): "Score nothing" sat under the status
 * window's bottom edge. It now lives in a sticky footer of the scrolling well.
 */
const css = readFileSync(resolve(__dirname, "StatusPhasePanel.module.css"), "utf8");

function rule(selector: string): string {
  const start = css.lastIndexOf(`\n${selector} {`);
  expect(start, `${selector} rule exists`).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("}", start));
}

const scorer = { discordId: "p1", faction: "letnev", totalVps: 0 } as unknown as PlayerData;

function status(): StatusPhaseData {
  const many = Array.from({ length: 5 }, (_, i) => option({ key: `objective_${i}` }));
  return {
    step: "SCORE_OBJECTIVES",
    scoredPublic: [],
    scoredSecret: [],
    done: [],
    unassignedCc: {},
    fleetExcess: {},
    scoreablePublic: {},
    scoreableSecret: {},
    publicOptions: { p1: many },
    secretOptions: { p1: [option({ key: "secret_0" })] },
    homeControlled: { p1: true },
    log: [],
    isComplete: false,
    custodiansRemoved: false,
  };
}

describe("ScoreStep finish bar (T-0437, N6)", () => {
  it("puts Score nothing in its own footer group after every objective row", () => {
    const onFinish = vi.fn();
    render(
      <ScoreStep
        scorer={scorer}
        status={status()}
        objectivesByKey={new Map()}
        busy={false}
        onScore={() => {}}
        onFinish={onFinish}
      />,
    );
    const bar = screen.getByRole("group", { name: "Finish scoring" });
    const finish = within(bar).getByRole("button", { name: "Score nothing" });
    // The footer is the last thing in the section: every row sits above it.
    const rows = screen.getAllByRole("button", { name: "Not yet" });
    expect(rows).toHaveLength(6);
    for (const row of rows) {
      expect(row.compareDocumentPosition(bar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    expect(bar.parentElement?.lastElementChild).toBe(bar);
    fireEvent.click(finish);
    expect(onFinish).toHaveBeenCalledTimes(1);
  });

  it("keeps the footer stuck to the bottom of the scrolling well on an opaque floor", () => {
    expect(rule(".well")).toMatch(/overflow-y:\s*auto/);
    const bar = rule(".finishBar");
    expect(bar).toMatch(/position:\s*sticky/);
    expect(bar).toMatch(/bottom:\s*0/);
    expect(bar).toMatch(/background:\s*var\(--ds-ground\)/);
    // The bar spans the section's own padding, read from the section's variables.
    expect(rule(".section")).toMatch(/padding:\s*16px var\(--section-pad-x\) var\(--section-pad-bottom\)/);
    expect(bar).toMatch(
      /margin:\s*-6px calc\(-1 \* var\(--section-pad-x\)\) calc\(-1 \* var\(--section-pad-bottom\)\)/,
    );
  });
});

/**
 * PT-15 (T-0488): the Status scoring step shows the PAX (variant) text of a public objective,
 * not the official card text.
 */
describe("ScoreStep - PAX public objective text (PT-15)", () => {
  afterEach(() => {
    cleanup();
    setVariantData(null);
  });

  it("shows the PAX variant text and hides the official one", () => {
    setVariantData({
      variants: ["pax"],
      badges: {},
      entries: {
        public_objectives: {
          corner: {
            alias: "corner",
            text: "PAX TEXT: control 3 planets sharing a trait.",
          },
        },
      },
      decks: {},
    });
    const withCorner: StatusPhaseData = {
      ...status(),
      publicOptions: { p1: [option({ key: "corner" })] },
      secretOptions: { p1: [] },
    };
    render(
      <ScoreStep
        scorer={scorer}
        status={withCorner}
        objectivesByKey={new Map()}
        busy={false}
        onScore={() => {}}
        onFinish={() => {}}
      />,
    );
    expect(screen.getByText(/PAX TEXT: control 3 planets sharing a trait/)).toBeTruthy();
    expect(
      screen.queryByText(/Control 4 planets that each have the same planet trait/),
    ).toBeNull();
  });
});

/**
 * PT-15 (T-0488, attempt 2): the step tooltip's "revealed" card also shows the PAX text of
 * the newly revealed public objective, not the official one.
 */
describe("StepTip revealed card - PAX public objective text (PT-15)", () => {
  afterEach(() => {
    cleanup();
    setVariantData(null);
  });

  it("shows the PAX variant text for the revealed objective", () => {
    setVariantData({
      variants: ["pax"],
      badges: {},
      entries: {
        public_objectives: {
          corner: {
            alias: "corner",
            text: "PAX TEXT: control 3 planets sharing a trait.",
          },
        },
      },
      decks: {},
    });
    const withReveal: StatusPhaseData = {
      ...status(),
      log: [{ step: 2, label: "revealed", objective: "corner" }],
    };
    const objectivesByKey = new Map<string, Objective>([
      [
        "corner",
        { key: "corner", name: "Corner the Market", pointValue: 1 } as unknown as Objective,
      ],
    ]);
    render(
      <StepTip
        n={2}
        state="done"
        status={withReveal}
        nameOf={(id) => id}
        objectivesByKey={objectivesByKey}
        custodiansRemoved={false}
      />,
    );
    expect(screen.getByText("Revealed")).toBeTruthy();
    expect(screen.getByText(/PAX TEXT: control 3 planets sharing a trait/)).toBeTruthy();
    expect(
      screen.queryByText(/Control 4 planets that each have the same planet trait/),
    ).toBeNull();
  });
});

/** Full StatusPhasePanel fixtures for PT-11 (fleet meter) and PT-19 (game-over reason). */
function panelPlayer(): PlayerData {
  return {
    discordId: "p1",
    faction: "letnev",
    color: "red",
    totalVps: 10,
    tacticalCC: 2,
    fleetCC: 3,
    strategicCC: 1,
  } as unknown as PlayerData;
}

function panelGameState(over: Record<string, unknown>) {
  return {
    phase: "status.scoring",
    activeTurnPlayer: "red",
    winnerId: null,
    endReason: null,
    maxRounds: 10,
    status: {
      step: "REDISTRIBUTE",
      scoredPublic: [],
      scoredSecret: [],
      done: [],
      unassignedCc: { p1: 0 },
      fleetExcess: {},
      fleetShips: { p1: { "101": 2 } },
      scoreablePublic: {},
      scoreableSecret: {},
      publicOptions: {},
      secretOptions: {},
      homeControlled: { p1: true },
      log: [],
      isComplete: false,
      custodiansRemoved: false,
    },
    ...over,
  };
}

function panelWebData() {
  return {
    playerData: [panelPlayer()],
    objectives: { allObjectives: [] },
    gameRound: 10,
    vpsToWin: 10,
    tilePositions: ["101:18"],
  };
}

function renderPanel() {
  return render(
    <MemoryRouter>
      <StatusPhasePanel />
    </MemoryRouter>,
  );
}

afterEach(cleanup);

describe("Reading the status reveal", () => {
  const reveal = {
    ...panelGameState({}).status,
    log: [
      { step: 2, label: "revealed", objective: "corner" },
      { step: 3, label: "drew_action_cards", drawn: { p1: 1, p2: 2 } },
      { step: 4, label: "removed_command_tokens", returned: { p1: 1 } },
    ],
  };
  const panel = () => <StrictMode><MemoryRouter><StatusPhasePanel /></MemoryRouter></StrictMode>;
  const next = () => screen.getByRole("button", { name: "Continue" });
  const allocations = { name: "Command token allocations" };
  const scoring = { ...reveal, step: "SCORE_OBJECTIVES", log: [] };
  const waiting = { ...reveal, step: "REVEAL_OBJECTIVE", revealStage: 2, log: [] };

  afterEach(() => {
    sessionStorage.clear();
    mocks.reveal.mockClear();
    mocks.textsLoading = false;
    mocks.me = { network: false, host: true, authenticated: true, player_id: null };
    setVariantData(null);
  });

  it("holds the variant face after scoring until a local Continue, including across reloads", () => {
    mocks.webData = panelWebData();
    setVariantData({
      variants: ["pax"], badges: {}, decks: {},
      entries: { public_objectives: { corner: { alias: "corner", text: "PAX requirement" } } },
    });
    mocks.gameState = panelGameState({ status: scoring });
    const view = render(panel());
    expect(screen.getByRole("button", { name: "Score nothing" })).toBeVisible();
    mocks.gameState = panelGameState({ status: waiting });
    view.rerender(panel());
    expect(screen.getByRole("article", { name: "Hidden objective" })).toBeVisible();
    mocks.gameState = panelGameState({ status: reveal });
    view.rerender(panel());
    expect(screen.getByRole("article", { name: /Corner the Market/i })).toHaveTextContent("PAX requirement");
    expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Reveal");
    expect(screen.queryByRole("group", allocations)).toBeNull();
    expect(screen.getByRole("complementary")).toHaveTextContent("3 action cards drawn");
    expect(screen.getByRole("complementary")).toHaveTextContent("1 command token returned");
    view.unmount();
    const reload = render(panel());
    fireEvent.click(next());
    expect(mocks.redistribute).not.toHaveBeenCalled();
    expect(screen.getByRole("group", allocations)).toBeVisible();
    reload.unmount();
    mocks.gameState = panelGameState({ status: { ...reveal } });
    render(panel());
    expect(screen.getByRole("group", allocations)).toBeVisible();
    expect(screen.queryByRole("article")).toBeNull();
  });

  describe("while the card lies face down", () => {
    const seat = (player_id: string | null, spectator = false): NetworkMe => ({
      network: true, host: false, authenticated: true, player_id, spectator,
    });
    const table = () => {
      const other = { ...panelPlayer(), discordId: "p2", faction: "sol", color: "blue" };
      mocks.webData = { ...panelWebData(), playerData: [panelPlayer(), other] };
      mocks.gameState = panelGameState({ speaker: "red", status: waiting });
    };
    const revealButton = () => screen.queryByRole("button", { name: "Reveal" });

    it("the speaker's click asks the server and turns nothing by itself", () => {
      table();
      mocks.me = seat("p1");
      const view = render(panel());
      expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Reveal");
      fireEvent.click(revealButton()!);
      expect(mocks.reveal).toHaveBeenCalledExactlyOnceWith("p1");
      expect(screen.getByRole("article", { name: "Hidden objective" })).toBeVisible();
      expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
      const revealed = { ...reveal.log[0], player: "p1" };
      mocks.gameState = panelGameState({ speaker: "red", status: { ...reveal, log: [revealed] } });
      view.rerender(panel());
      expect(screen.getByRole("article", { name: /Corner the Market/i })).toBeVisible();
      expect(screen.getByRole("complementary")).toHaveTextContent(/Revealed by .*letnev/i);
      expect(revealButton()).toBeNull();
      expect(next()).toBeVisible();
    });

    it.each([
      ["another player", seat("p2")],
      ["a spectator", seat(null, true)],
    ])("%s waits for the speaker and sees the card turn with everybody", (_who, me) => {
      table();
      mocks.me = me;
      const view = render(panel());
      expect(revealButton()).toBeNull();
      expect(screen.getByRole("status")).toHaveTextContent(/Waiting for.*to reveal/);
      expect(screen.getByRole("article", { name: "Hidden objective" })).toBeVisible();
      mocks.gameState = panelGameState({ speaker: "red", status: reveal });
      view.rerender(panel());
      expect(screen.getByRole("article", { name: /Corner the Market/i })).toBeVisible();
      expect(next()).toBeVisible();
    });

    it("undoing back to the face-down card forgets the revealed one", () => {
      table();
      mocks.gameState = panelGameState({ speaker: "red", status: reveal });
      const view = render(panel());
      fireEvent.click(next());
      mocks.gameState = panelGameState({ speaker: "red", status: waiting });
      view.rerender(panel());
      expect(screen.getByRole("article", { name: "Hidden objective" })).toBeVisible();
      mocks.gameState = panelGameState({ speaker: "red", status: reveal });
      view.rerender(panel());
      expect(next()).toBeVisible();
    });

    it("tells the rest of the screen when to keep the name, and that the card is open", () => {
      const finished = new Promise(() => {});
      Element.prototype.getAnimations = () => [{ finished } as unknown as Animation];
      try {
        table();
        const view = render(panel());
        expect(useRevealScreen.getState()).toEqual({ held: { round: 10, late: false }, cardOpen: false });
        mocks.gameState = panelGameState({ speaker: "red", status: reveal });
        view.rerender(panel());
        expect(useRevealScreen.getState()).toEqual({ held: { round: 10, late: false }, cardOpen: true });
        fireEvent.click(next());
        expect(useRevealScreen.getState()).toEqual({ held: null, cardOpen: false });
      } finally {
        delete (Element.prototype as Partial<Element>).getAnimations;
      }
    });

    it("turns without the animation under reduced motion", () => {
      const card = readFileSync(
        resolve(__dirname, "../../../cards/components/ObjectiveDetailsCard/ObjectiveDetailsCard.module.css"),
        "utf8",
      );
      expect(card).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.turn \{ animation: none; \}/);
    });
  });

  it("a page opened after the reveal waits for the PAX texts before it turns the card", () => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ status: reveal });
    mocks.textsLoading = true;
    const view = render(panel());
    expect(screen.getByRole("article", { name: "Hidden objective" })).toBeVisible();
    mocks.textsLoading = false;
    setVariantData({
      variants: ["pax"], badges: {}, decks: {},
      entries: { public_objectives: { corner: { alias: "corner", text: "PAX requirement" } } },
    });
    view.rerender(panel());
    expect(screen.getByRole("article", { name: /Corner the Market/i })).toHaveTextContent("PAX requirement");
  });

  it("keeps the spectator's card even if the table has moved on", () => {
    mocks.me = { network: true, host: false, authenticated: true, player_id: null, spectator: true };
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ status: { ...reveal, done: ["p1"] } });
    const view = render(panel());
    expect(next()).toBeVisible();
    mocks.gameState = panelGameState({ phase: "strategy", status: null });
    view.rerender(panel());
    fireEvent.click(next());
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it.each([10, 11])("drops a stale card as soon as round %i returns to scoring", (gameRound) => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ status: reveal });
    const view = render(panel());
    expect(next()).toBeVisible();
    mocks.webData = { ...panelWebData(), gameRound };
    mocks.gameState = panelGameState({ status: scoring });
    view.rerender(panel());
    expect(screen.queryByRole("article")).toBeNull();
    expect(screen.getByRole("button", { name: "Score nothing" })).toBeVisible();
    mocks.gameState = panelGameState({ phase: "action", status: null });
    view.rerender(panel());
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("shows the same reveal again on redo after undoing Continue back to scoring", () => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ status: reveal });
    const view = render(panel());
    fireEvent.click(next());
    mocks.gameState = panelGameState({ status: scoring });
    view.rerender(panel());
    expect(screen.getByRole("button", { name: "Score nothing" })).toBeVisible();
    mocks.gameState = panelGameState({ status: reveal });
    view.rerender(panel());
    expect(next()).toBeVisible();
  });

  it("keeps only one acknowledgement and forgets it in a new local game in the same tab", () => {
    mocks.webData = { ...panelWebData(), gameName: "local", gameRound: 9 };
    mocks.gameState = panelGameState({ status: reveal });
    const view = render(panel());
    const size = sessionStorage.length;
    fireEvent.click(next());
    mocks.webData = { ...panelWebData(), gameName: "local" };
    view.rerender(panel());
    fireEvent.click(next());
    expect(sessionStorage.length).toBe(size + 1);
    view.unmount();

    mocks.gameState = panelGameState({ status: scoring });
    render(panel()).unmount();
    mocks.gameState = panelGameState({ status: reveal });
    render(panel());
    expect(next()).toBeVisible();
  });

  it("keeps waiting draws and fleet excess visible with the recap", () => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ status: {
      ...reveal, deferredDraws: ["p1"], fleetExcess: { p1: { "101": 1 } },
    } });
    render(panel());
    expect(next()).toBeVisible();
    expect(screen.getByRole("status", { name: "Action card draw waiting" })).toBeVisible();
    expect(screen.getByRole("complementary")).toHaveTextContent("Fleet pool exceeded");
  });

  it("explains the pending deal after Continue until the token step arrives", () => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ status: {
      ...scoring, step: "REVEAL_OBJECTIVE", log: [reveal.log[0], { step: 3, label: "action_card_deal_pending" }],
    } });
    const view = render(panel());
    fireEvent.click(next());
    expect(screen.getByRole("status")).toHaveTextContent("A player is deciding how to deal the action cards.");
    expect(screen.queryByRole("button", { name: "Score nothing" })).toBeNull();
    mocks.gameState = panelGameState({ status: reveal });
    view.rerender(panel());
    expect(screen.getByRole("group", allocations)).toBeVisible();
  });

  it.each([
    ["round_limit", reveal.log],
    ["no_objectives", reveal.log],
    ["no_objectives", []],
  ] as const)("never delays a %s victory", (endReason, log) => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({ winnerId: "p1", endReason, status: { ...reveal, step: "COMPLETE", log } });
    renderPanel();
    expect(screen.getByRole("complementary")).toHaveTextContent("Game over");
    expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
  });
});

describe("Status token layout", () => {
  it("takes its place from the phase slot: action column to right column, clamped after drag (T-0740)", () => {
    const panel = rule(".panel");
    // The component keeps only its look; the place is declared once in windowSlots.css.
    expect(panel).not.toMatch(/(^|\n)\s*(left|top):/);
    expect(panel).toMatch(/width: var\(--frame-w, 1100px\)/);
    const slots = readFileSync(resolve(__dirname, "../../../../styles/windowSlots.css"), "utf8");
    const phase = slots.slice(slots.indexOf('[data-window-slot="phase"] {'));
    const body = phase.slice(0, phase.indexOf("}"));
    expect(body).toMatch(/--start: var\(--slot-top\)/);
    expect(body).toMatch(/--frame-w: min\(1100px, var\(--slot-phase-w\)\)/);
    expect(body).toMatch(/top: clamp\(var\(--start\), var\(--drag-y, var\(--start\)\)/);
    expect(body).toMatch(/left: clamp\(var\(--slot-edge\), var\(--drag-x, var\(--centre-x\)\)/);
    expect(slots).toMatch(/--slot-phase-w: calc\(var\(--slot-centre-end\) - var\(--slot-action-x\)\)/);
  });

  afterEach(() => {
    mocks.me = { network: false, host: true, authenticated: true, player_id: null };
    mocks.desk = undefined;
  });

  it("puts the desk player's allocation first even when the host can act for every seat", () => {
    const desk = { ...panelPlayer(), discordId: "p3", faction: "sol", color: "blue" };
    mocks.desk = desk;
    mocks.webData = {
      ...panelWebData(),
      playerData: [panelPlayer(), { ...panelPlayer(), discordId: "p2", color: "green" }, desk],
    };
    const game = panelGameState({});
    mocks.gameState = { ...game, status: { ...game.status, unassignedCc: { p1: 2, p2: 1, p3: 0 } } };
    renderPanel();
    const allocations = screen.getByRole("group", { name: "Command token allocations" });
    const buttons = within(allocations).getAllByRole("button", { name: "Confirm" });
    expect(buttons).toHaveLength(3);
    expect(buttons[0]).toBeEnabled();
    expect(buttons[1]).toBeDisabled();
    expect(buttons[2]).toBeDisabled();
  });

  it.each(["p2", null])("only offers the network viewer's allocation (seat %s)", (seat) => {
    mocks.me = { network: true, host: false, authenticated: true, player_id: seat, spectator: !seat };
    mocks.webData = {
      ...panelWebData(),
      playerData: [panelPlayer(), { ...panelPlayer(), discordId: "p2", faction: "sol", color: "blue" }],
    };
    const game = panelGameState({});
    mocks.gameState = { ...game, status: { ...game.status, unassignedCc: { p1: 2, p2: 0 } } };
    renderPanel();
    const allocations = screen.queryByRole("group", { name: "Command token allocations" });
    if (seat) {
      expect(allocations).toHaveClass(styles.solo);
      expect(screen.getByRole("button", { name: "Confirm" })).toBeEnabled();
      expect(screen.getByRole("group", { name: "Command token pools" })).toBeVisible();
    } else {
      expect(allocations).toBeNull();
      expect(screen.queryByRole("button", { name: "Confirm" })).toBeNull();
      expect(screen.getByRole("status")).toHaveTextContent("Waiting for");
    }
  });

  it.each([
    [1, styles.solo],
    [2, styles.pairs],
    [3, styles.trios],
    [4, styles.pairs],
    [5, styles.trios],
    [6, styles.trios],
  ] as const)("centres %i pending allocations, excluding finished seats", (count, layout) => {
    mocks.webData = {
      ...panelWebData(),
      playerData: Array.from({ length: count + 1 }, (_, i) => ({
        ...panelPlayer(), discordId: `p${i}`,
      })),
    };
    const game = panelGameState({});
    mocks.gameState = { ...game, status: { ...game.status, done: ["p0"] } };
    renderPanel();
    const allocations = screen.getByRole("group", { name: "Command token allocations" });
    expect(allocations).toHaveClass(layout);
    expect(within(allocations).getAllByRole("group", { name: "Command token pools" })).toHaveLength(count);
    expect(within(allocations).getAllByRole("button", { name: "Confirm" })).toHaveLength(count);
  });
});

describe("StatusPhasePanel - fleet meter system name and game-over reason (PT-11, PT-19)", () => {
  it("names the system in the fleet-pool meter instead of the raw position", () => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({});
    renderPanel();
    // Tile 18 is Mecatol Rex; position 101 holds it on this board.
    expect(screen.getByText(/Largest fleet: 2 in Mecatol Rex/)).toBeTruthy();
    expect(screen.queryByText(/in 101/)).toBeNull();
  });

  it("says the game ended because no objectives remain", () => {
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({
      winnerId: "p1",
      endReason: "no_objectives",
      status: { ...(panelGameState({}).status as object), step: "SCORE_OBJECTIVES" },
    });
    renderPanel();
    const line = screen.getByText(/Game over/);
    expect(line.textContent).toContain("wins.");
    expect(line.textContent).toContain("No public objectives remain");
    expect(line.textContent).not.toContain("victory points");
  });
});

/**
 * T-0499 (K): a tall Status well (many objective rows, a second row of token cards) hid its
 * lower content - a sliced Confirm, unseen secrets - with no sign that more was below. The well
 * now measures itself (`useMoreBelow`) and shows the shared cue in its own row under the well,
 * so the sticky finish bar inside the well is never covered by it.
 */
describe("StatusPhasePanel - more-below cue on the well (T-0499 K)", () => {
  const CLIENT = 200;
  let scrollTop = 0;
  let scrollHeight = 0;

  function geometry() {
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockImplementation(() => scrollHeight);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(CLIENT);
    vi.spyOn(proto, "scrollTop", "get").mockImplementation(() => scrollTop);
    vi.spyOn(proto, "scrollTop", "set").mockImplementation((value: number) => {
      scrollTop = value;
    });
  }

  function wellOf() {
    const panel = screen.getByLabelText("Status phase");
    // Header, steps, then the well is the panel's first <div> child (the cue row follows it).
    const well = Array.from(panel.children).find((el) => el.tagName === "DIV");
    expect(well, "well element").toBeTruthy();
    return well as HTMLElement;
  }

  afterEach(() => {
    vi.restoreAllMocks();
    scrollTop = 0;
    scrollHeight = 0;
  });

  it("shows the cue while the well overflows and scrolls the well on click", () => {
    geometry();
    scrollHeight = 600;
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({});
    renderPanel();
    expect(screen.getByRole("button", { name: "More below" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "More below" }));
    // jsdom has no element scrollBy: the hook falls back to scrollTop (70% of the box).
    expect(scrollTop).toBe(CLIENT * 0.7);
    scrollTop = scrollHeight - CLIENT;
    fireEvent.scroll(wellOf());
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });

  it("shows no cue when the content fits the well", () => {
    geometry();
    scrollHeight = CLIENT + MORE_BELOW_SLACK;
    mocks.webData = panelWebData();
    mocks.gameState = panelGameState({});
    renderPanel();
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });

  it("gives the cue its own non-shrinking row under the well, never over the finish bar", () => {
    const bar = rule(".moreBar");
    expect(bar).toMatch(/flex:\s*none/);
    expect(bar).toMatch(/justify-content:\s*center/);
    // The header and steps stay put too: only the well gives up room when the cue appears.
    expect(rule(".header")).toMatch(/flex:\s*none/);
    expect(rule(".steps")).toMatch(/flex:\s*none/);
    expect(rule(".well")).toMatch(/flex:\s*1 1 auto/);
    expect(rule(".well")).toMatch(/min-height:\s*0/);
  });
});
