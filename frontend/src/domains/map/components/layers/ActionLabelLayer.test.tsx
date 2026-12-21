import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityAction, ActivityEntry, ActivityFact, ActivityFeed } from "@/api/boardQueries";
import type { Tile } from "@/entities/game/types";
import type { NetworkMe } from "@/domains/network/useNetworkMe";
import { useSettingsStore } from "@/state/appStore";
import { ActionLabelLayer } from "./ActionLabelLayer";
import { LABEL_MS, MAX_LABELS, labelFromEntry, placeLabel } from "./actionLabels";

const feedRef: { current: ActivityFeed | undefined } = { current: undefined };
const meRef: { current: NetworkMe | undefined } = { current: undefined };

vi.mock("@/api/boardQueries", async (orig) => ({
  ...(await orig<typeof import("@/api/boardQueries")>()),
  useActivityFeed: () => ({ data: feedRef.current }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { activeSystem: "202" } }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: meRef.current }),
}));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({
  useActivityContext: (players: ActivityFeed["players"] | undefined) => ({
    players: players ?? {},
    systemName: (pos: string) => `System ${pos}`,
    systemHint: () => "",
  }),
}));

const tile = (position: string, x: number, planets: string[] = []): Tile =>
  ({
    position,
    planets: Object.fromEntries(planets.map((p) => [p, {}])),
    properties: { x, y: 100 },
  }) as unknown as Tile;

const TILES = [tile("101", 0, ["lodor"]), tile("202", 400), tile("303", 800), tile("404", 1200)];

const PLAYERS: ActivityFeed["players"] = {
  p1: { faction: "sol", color: "blue", display_name: "Me", is_bot: false, faction_name: "Me" },
  p2: { faction: "hacan", color: "red", display_name: "Red", is_bot: false, faction_name: "Red" },
};

let seq = 0;
function entry(action: ActivityAction, actor: string, subject: string | null, extra: {
  detail?: string | null;
  facts?: (Partial<ActivityFact> & Pick<ActivityFact, "type">)[];
} = {}): ActivityEntry {
  seq += 1;
  return {
    seq,
    is_current: false,
    created_at: null,
    activity: {
      kind: "tactical",
      action,
      actor_id: actor,
      target_id: null,
      subject,
      detail: extra.detail ?? null,
      round: 1,
      phase: "action",
      facts: (extra.facts ?? []).map((f) => ({
        player_id: actor,
        value: null,
        delta: null,
        detail: null,
        ...f,
      })),
    },
  };
}

function feed(entries: ActivityEntry[]): ActivityFeed {
  return { entries, players: PLAYERS, current_seq: null };
}

function renderLayer() {
  const view = render(
    <MemoryRouter>
      <ActionLabelLayer tiles={TILES} contentSize={{ width: 2000, height: 1000 }} mapZoom={1} />
    </MemoryRouter>,
  );
  const push = (...entries: ActivityEntry[]) => {
    const prev = feedRef.current ?? feed([]);
    feedRef.current = { ...prev, entries: [...prev.entries, ...entries] };
    view.rerender(
      <MemoryRouter>
        <ActionLabelLayer tiles={TILES} contentSize={{ width: 2000, height: 1000 }} mapZoom={1} />
      </MemoryRouter>,
    );
  };
  return { ...view, push };
}

beforeEach(() => {
  vi.useFakeTimers();
  seq = 0;
  // History present when the page opens is not news.
  feedRef.current = feed([entry("turn.next", "p2", null)]);
  meRef.current = { network: true, authenticated: true, player_id: "p1", host: false };
  useSettingsStore.getState().updateSettings({ adminFastMode: false });
});

afterEach(() => {
  vi.useRealTimers();
});

describe("ActionLabelLayer", () => {
  it("shows another player's activation next to its system, then fades it away", () => {
    const { push } = renderLayer();
    expect(screen.queryByRole("status")).toBeNull();

    push(entry("tactical.activate", "p2", "202"));
    const label = screen.getByRole("status");
    expect(label).toHaveAccessibleName("Red activated (System 202)");
    expect(label).toHaveTextContent("Red");
    expect(label).toHaveTextContent("activated");
    expect(label).toHaveStyle({ left: `${400 + 345 / 2}px` });

    act(() => {
      vi.advanceTimersByTime(LABEL_MS - 1);
    });
    expect(screen.getByRole("status")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("shows no label for the viewer's own action", () => {
    const { push } = renderLayer();
    push(entry("tactical.activate", "p1", "202"));
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("does not replay history present when the page opens", () => {
    feedRef.current = feed([entry("tactical.activate", "p2", "202")]);
    renderLayer();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("merges the activation with the ships that moved in (one label per system)", () => {
    const { push } = renderLayer();
    push(entry("tactical.activate", "p2", "202"));
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    push(
      entry("tactical.move", "p2", "101", {
        facts: [
          { type: "moved", value: "cruiser", delta: 2, detail: "202" },
          { type: "moved", value: "carrier", delta: 1, detail: "202" },
        ],
      }),
    );
    const labels = screen.getAllByRole("status");
    expect(labels).toHaveLength(1);
    expect(labels[0]).toHaveTextContent("activated with 2 cruisers, 1 carrier");
    // The merged label restarts its time.
    act(() => {
      vi.advanceTimersByTime(LABEL_MS - 1);
    });
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("names the exploration card and the planet's system", () => {
    const { push } = renderLayer();
    push(entry("explore.draw", "p2", "mysterycard", { detail: "lodor" }));
    const label = screen.getByRole("status");
    expect(label).toHaveAccessibleName(/explored .*: .*\(System 101\)/i);
  });

  it("is skipped entirely in admin fast mode", () => {
    useSettingsStore.getState().updateSettings({ adminFastMode: true });
    const { push } = renderLayer();
    push(entry("tactical.activate", "p2", "202"));
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("in a local game, a bot's action is labelled and a human seat's is not", () => {
    meRef.current = { network: false, authenticated: true, player_id: null, host: true };
    feedRef.current = {
      ...feed(feedRef.current!.entries),
      players: { ...PLAYERS, p2: { ...PLAYERS.p2, is_bot: true } },
    };
    const { push } = renderLayer();
    push(entry("tactical.activate", "p1", "303"));
    push(entry("tactical.activate", "p2", "202"));
    expect(screen.getAllByRole("status")).toHaveLength(1);
  });
});

describe("placeLabel", () => {
  const draft = (position: string) =>
    labelFromEntry(entry("tactical.activate", "p2", position), TILES, null)!;

  it("keeps at most a few labels, dropping the oldest", () => {
    let labels = placeLabel([], draft("101"), 1);
    labels = placeLabel(labels, draft("202"), 2);
    labels = placeLabel(labels, draft("303"), 3);
    labels = placeLabel(labels, draft("404"), 4);
    expect(labels).toHaveLength(MAX_LABELS);
    expect(labels.map((l) => l.position)).toEqual(["202", "303", "404"]);
  });

  it("produce names the units", () => {
    const d = labelFromEntry(
      entry("tactical.produce", "p2", "202", { facts: [{ type: "units", value: "infantry", delta: 2 }] }),
      TILES,
      null,
    );
    expect(d?.text).toBe("produced 2 infantry");
  });
});
