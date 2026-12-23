import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";

const mocks = vi.hoisted(() => ({
  feed: {} as Record<string, unknown>,
  me: { player_id: "p2", network: true },
  playUi: vi.fn(),
}));

vi.mock("@/api/useBoardEditor", () => ({ useActivityFeed: () => ({ data: mocks.feed }) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: undefined }) }));
vi.mock("@/domains/network/useNetworkMe", () => ({ useNetworkMe: () => ({ data: mocks.me }) }));
vi.mock("@/domains/battle/battleSound", () => ({ preloadBattleSounds: () => {} }));
vi.mock("./music", () => ({ setMusicMood: () => {}, startMusic: () => {}, stopMusic: () => {} }));
vi.mock("./uiSounds", () => ({ installUiSounds: () => () => {}, playUi: mocks.playUi }));
vi.mock("./voices", () => ({
  hasVoice: () => false,
  loadVoices: () => Promise.resolve(),
  sayTransmission: () => {},
  sayVoice: () => false,
}));

import { AudioDirector } from "./AudioDirector";

const client = new QueryClient();
const page = () => (
  <QueryClientProvider client={client}>
    <MemoryRouter>
      <AudioDirector />
    </MemoryRouter>
  </QueryClientProvider>
);

/** Opens the page on an empty feed, then delivers all entries in one refresh. */
function playedFor(...batch: Partial<Activity>[]): unknown[] {
  const feed = (entries: ActivityEntry[]) => ({
    entries,
    current_seq: null,
    players: { p1: { faction: "mentak", is_bot: false }, p2: { faction: "sol", is_bot: false } },
  });
  mocks.feed = feed([]);
  const view = render(page());
  mocks.feed = feed(
    batch.map((over, i) => ({
      seq: i + 1,
      is_current: true,
      created_at: null,
      activity: {
        kind: "turn", action: "update", actor_id: null, target_id: null, subject: null,
        detail: null, round: 1, phase: "action", facts: [], ...over,
      },
    }) as ActivityEntry),
  );
  view.rerender(page());
  return mocks.playUi.mock.calls.map((call) => call[0] as unknown);
}

const myEnd: Partial<Activity> = { action: "turn.end", actor_id: "p2", target_id: "p1" };
const myNextTurn: Partial<Activity> = { action: "turn.end", actor_id: "p1", target_id: "p2" };
const research: Partial<Activity> = { action: "tech.research", actor_id: "p1" };
const pick: Partial<Activity> = { action: "strategy.pick", actor_id: "p1", subject: "7" };
const phaseStart: Partial<Activity> = { action: "phase.start", subject: "status.scoring" };

describe("AudioDirector: one interface sound per batch of feed entries (T-0894)", () => {
  beforeEach(() => mocks.playUi.mockClear());

  it.each([
    ["my end of turn alone", [myEnd], []],
    ["my end of turn + my next turn", [myEnd, myNextTurn], ["turn"]],
    ["my end of turn + another player's research", [myEnd, research], ["tech"]],
    ["my end of turn + a phase started by the host", [myEnd, phaseStart], ["activate"]],
    ["several cues: the most important one, once", [pick, phaseStart, research, research], ["tech"]],
  ])("%s", (_, batch, expected) => {
    expect(playedFor(...batch)).toEqual(expected);
  });
});
