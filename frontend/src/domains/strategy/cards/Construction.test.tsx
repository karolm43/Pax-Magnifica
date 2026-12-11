/*
 * Construction (T-0325): when the reserve is empty, a board source in a space area
 * ("<position>|space", e.g. a Saar floating factory) is picked by clicking its system on
 * the map - just like a planet source by clicking the planet. Planet sources (bare planet
 * ids, the existing Construction contract) keep working unchanged.
 */
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { StrategyPrompt } from "../strategyPrompt";
import { useAppStore, type MapPick } from "@/state/appStore";
import { ConstructionSecondary } from "./Construction";

// Position 102 is the Mecatol Rex tile (system 112) on the test board.
vi.mock("@/state/useGameContext", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/state/useGameContext")>()),
  useGameData: () => ({ tiles: { "102": { systemId: "112" } } }),
}));

// The secondary shell renders the Military Support prompt; keep it inert (see
// MilitarySupport.prompt.test.tsx).
vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useActivityFeed: () => ({ data: { players: {} } }),
}));

vi.mock("@/api/useFactionComponents", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useFactionComponents")>()),
  usePromissoryPlayability: () => ({ data: {} }),
}));

vi.mock("@/domains/network/useNetworkMe", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/domains/network/useNetworkMe")>()),
  useNetworkMe: () => ({ data: { network: false, authenticated: true, player_id: null, host: true } }),
}));

vi.mock("@/domains/game-shell/components/TurnControls/ActionCardPlayModal", () => ({
  ActionCardPlayModal: () => null,
}));

const shell = { hue: "#0071b8", initiative: 4, title: "Construction" };

function prompt(boardSources: string[]): StrategyPrompt {
  return {
    kind: "secondary",
    initiative: 4,
    step: null,
    draft: {},
    options: {
      placeable: { jord: ["pds"] },
      board_sources: { pds: boardSources },
    },
  };
}

function renderSecondary(boardSources: string[]) {
  const submit = vi.fn();
  render(
    <ConstructionSecondary
      prompt={prompt(boardSources)}
      shell={shell}
      responder={undefined}
      players={[]}
      busy={false}
      submit={submit}
      back={vi.fn()}
    />,
  );
  return submit;
}

/** The active map-pick entry - the same `onPick` the map click would call. */
const pick = (): MapPick | null => useAppStore.getState().mapPick;
const mapClick = (target: string, kind: "planet" | "system") =>
  act(() => pick()?.onPick(target, kind));

afterEach(() => {
  cleanup();
  act(() => useAppStore.setState({ mapPicks: [], mapPick: null }));
});

describe("Construction - board source in a space area (T-0325)", () => {
  it("(a) only a space source: clicking the system sets '<position>|space' and enables Follow", () => {
    const submit = renderSecondary(["102|space"]);

    // First click picks the planet to build on; then the source targets glow on the map.
    expect(pick()?.planets).toEqual(["jord"]);
    mapClick("jord", "planet");
    expect(pick()?.planets).toEqual([]);
    expect(pick()?.systems).toEqual(["102"]);
    expect(screen.getByRole("button", { name: "Follow" })).toBeDisabled();

    mapClick("102", "system");

    expect(screen.getByText(/Moving from/)).toBeTruthy();
    expect(screen.getByText(/Mecatol Rex \(space\)/)).toBeTruthy();
    const follow = screen.getByRole("button", { name: "Follow" });
    expect(follow).toBeEnabled();

    fireEvent.click(follow);
    expect(submit).toHaveBeenCalledWith({ planet: "jord", structure: "pds", source: "102|space" });
  });

  it("(b) a planet source still works by a planet click", () => {
    const submit = renderSecondary(["darien"]);

    mapClick("jord", "planet");
    expect(pick()?.planets).toEqual(["darien"]);
    expect(pick()?.systems).toEqual([]);

    mapClick("darien", "planet");

    expect(screen.getByText(/Moving from/)).toBeTruthy();
    expect(screen.getByText(/Darien/)).toBeTruthy();
    expect(screen.queryByText(/\(space\)/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Follow" }));
    expect(submit).toHaveBeenCalledWith({ planet: "jord", structure: "pds", source: "darien" });
  });

  it("(c) mixed sources: both the planet and the system are clickable map targets", () => {
    const submit = renderSecondary(["darien", "102|space"]);

    mapClick("jord", "planet");
    expect(pick()?.planets).toEqual(["darien"]);
    expect(pick()?.systems).toEqual(["102"]);

    // Space first: the hex click picks the space-area source.
    mapClick("102", "system");
    expect(screen.getByText(/Mecatol Rex \(space\)/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Follow" })).toBeEnabled();

    // Then the planet click replaces it with the planet source.
    mapClick("darien", "planet");
    expect(screen.getByText(/Moving from/)).toBeTruthy();
    expect(screen.getByText(/Darien/)).toBeTruthy();
    expect(screen.queryByText(/\(space\)/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Follow" }));
    expect(submit).toHaveBeenCalledWith({ planet: "jord", structure: "pds", source: "darien" });
  });
});
