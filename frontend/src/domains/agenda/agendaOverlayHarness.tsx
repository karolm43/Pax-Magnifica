/*
 * Shared fixtures for the Galactic Council window tests: mocked data hooks, a base agenda,
 * players and voters that a test overrides, and one render helper.
 */
import { act, cleanup, render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import type {
  AgendaPhaseData,
  AgendaVoter,
  PlayerData,
  ReactionPauseData,
} from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import { useAppStore } from "@/state/appStore";
import { useAgendaMapPick } from "./AgendaMapPick";

export type GameStateLike = {
  agendaPhase: AgendaPhaseData | null;
  canAdvancePhase: boolean;
  agendaCovertCard: AgendaPhaseData["card"];
  winnerId?: string | null;
  speaker?: string;
  activeTurnPlayer?: string;
  reactionPause?: ReactionPauseData | null;
};

type Api = Record<
  | "agendaReveal"
  | "agendaDiscard"
  | "agendaVote"
  | "agendaAbstain"
  | "agendaDecide"
  | "agendaConfirm"
  | "agendaContinue"
  | "agendaRiderOrder"
  | "nextPhase",
  ReturnType<typeof vi.fn>
>;

export const mocks = {
  gameState: {
    agendaPhase: null,
    canAdvancePhase: false,
    agendaCovertCard: null,
    winnerId: null,
  } as GameStateLike,
  webData: { playerData: [] as PlayerData[], gameRound: 4, tilePositions: [] as string[] },
  feed: {
    entries: [] as unknown[],
    players: { p1: { is_bot: false }, p2: { is_bot: false } },
    current_seq: null,
  },
  actingAs: new Set<string>(),
  api: {} as Api,
  postReactionPrefs: vi.fn(async (_actor: string, _change: unknown) => {}),
};

export const CARD = {
  id: "absol_abolishment",
  name: "Judicial Abolishment",
  type: "Law",
  target: "For/Against",
  text1: "Discard the elected law from play.",
  text2: "",
};

export function agenda(over: Partial<AgendaPhaseData> = {}): AgendaPhaseData {
  return {
    step: "VOTE",
    agendaNumber: 1,
    totalAgendas: 2,
    card: CARD,
    kind: "for_against",
    outcomes: ["for", "against"],
    unresolvable: false,
    predictions: [],
    riderChoice: null,
    revoteLaw: null,
    speakerId: "p1",
    executive: null,
    voteOrder: ["p2", "p1"],
    currentVoter: "p2",
    votes: {},
    abstained: [],
    blocked: [],
    tied: [],
    totals: { for: 0, against: 0 },
    resolvedOutcome: null,
    decidedBySpeaker: false,
    voters: {},
    history: [],
    lawsInPlay: {},
    deckSize: 10,
    deckSeeded: true,
    discardSize: 2,
    ...over,
  };
}

export function voter(over: Partial<AgendaVoter> = {}): AgendaVoter {
  return {
    planets: [
      { planet: "mr", influence: 6, exhausted: false },
      { planet: "jord", influence: 2, exhausted: true },
    ],
    available: 6,
    total: 8,
    extra: 0,
    predictive: { owned: false, ready: false, votes: 0 },
    ...over,
  };
}

function player(id: string, name: string, over: Partial<PlayerData> = {}): PlayerData {
  return {
    discordId: id,
    displayName: name,
    color: id === "p1" ? "red" : "blue",
    faction: id === "p1" ? "sol" : "hacan",
    totalVps: 3,
    isSpeaker: id === "p1",
    planets: [],
    commodities: 2,
    ...over,
  } as unknown as PlayerData;
}

export function actAs(...ids: string[]) {
  mocks.actingAs.clear();
  ids.forEach((id) => mocks.actingAs.add(id));
}

export function show(
  over: Partial<AgendaPhaseData> = {},
  gameOver: Partial<GameStateLike> = {},
) {
  mocks.gameState = {
    agendaPhase: agenda(over),
    canAdvancePhase: true,
    agendaCovertCard: null,
    winnerId: null,
    ...gameOver,
  };
}

/** Resets the mocks and the stores between tests. Register with `beforeEach`. */
export function resetAgendaWindow() {
  mocks.api = {
    agendaReveal: vi.fn(),
    agendaDiscard: vi.fn(),
    agendaVote: vi.fn(),
    agendaAbstain: vi.fn(),
    agendaDecide: vi.fn(),
    agendaConfirm: vi.fn(),
    agendaContinue: vi.fn(),
    agendaRiderOrder: vi.fn(),
    nextPhase: vi.fn(),
  };
  Object.values(mocks.api).forEach((fn) => fn.mockResolvedValue(undefined));
  mocks.postReactionPrefs.mockReset();
  mocks.postReactionPrefs.mockResolvedValue(undefined);
  mocks.webData = {
    playerData: [player("p1", "Sol"), player("p2", "Hacan")],
    gameRound: 4,
    tilePositions: [],
  };
  setVariantData(null);
  useAppStore.setState({ agendaHidden: false });
  useAgendaMapPick.setState({ picking: false, picked: null });
  actAs();
}

export function renderWindow(ui: ReactElement) {
  // One tree per render: a test may show the window twice (acting, then waiting).
  cleanup();
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

export const settle = () => act(async () => {});
