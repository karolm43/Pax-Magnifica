/*
 * Diplomacy (T-0442): the exhausted planets to ready are picked by clicking them on the
 * map (up to the backend limit), not from a planet card list in the window. Chosen planets
 * show as small chips (a chip click deselects). Primary and secondary send the same payload.
 */
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { StrategyPrompt } from "../strategyPrompt";
import { useAppStore, type MapPick } from "@/state/appStore";
import { getPlanetData } from "@/entities/lookup/planets";
import { DiplomacyPrimary, DiplomacySecondary } from "./Diplomacy";

// Secondary renders the Military Support row; keep it inert (see MilitarySupport.prompt.test).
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

const shell = { hue: "#f99b1d", initiative: 3, title: "Diplomacy" };
/** Three exhausted planets the backend offers; the backend limit is 2. */
const exhausted = ["jord", "darien", "mr"];

const planetName = (id: string) => getPlanetData(id)?.name ?? id;

function prompt(
  kind: "primary" | "secondary",
  step: string | null,
  planets: string[] = exhausted,
): StrategyPrompt {
  return {
    kind,
    initiative: 3,
    step,
    draft: {},
    options: { exhausted: planets, limit: 2 },
  };
}

function renderPrimary({ busy = false, planets = exhausted }: { busy?: boolean; planets?: string[] } = {}) {
  const submit = vi.fn();
  render(
    <DiplomacyPrimary
      prompt={prompt("primary", "ready_planets", planets)}
      shell={shell}
      owner={undefined}
      players={[]}
      table={{ seating: [], speaker: null }}
      busy={busy}
      submit={submit}
    />,
  );
  return submit;
}

function renderSecondary() {
  const submit = vi.fn();
  render(
    <DiplomacySecondary
      prompt={prompt("secondary", null)}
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
const mapClick = (target: string) => act(() => pick()?.onPick(target, "planet"));

afterEach(() => {
  cleanup();
  act(() => useAppStore.setState({ mapPicks: [], mapPick: null }));
});

describe("Diplomacy - ready planets are picked on the map (T-0442)", () => {
  it("primary: two map clicks submit { planets: [a, b] }; a third is ignored; no card list", () => {
    const submit = renderPrimary();

    // The exhausted planets are the map targets; an empty selection registers as null
    // (the tutorial board-choice guide treats non-null as "clicked").
    expect(pick()?.planets).toEqual(exhausted);
    expect(pick()?.selected).toBeNull();

    mapClick("jord");
    mapClick("darien");
    expect(pick()?.selected).toEqual(["jord", "darien"]);

    // Third click: limit 2 reached, nothing changes.
    mapClick("mr");
    expect(pick()?.selected).toEqual(["jord", "darien"]);

    // No planet card list in the window - the old picker rendered PlanetCard buttons
    // with aria-pressed=false (role button) for every exhausted planet.
    expect(screen.queryAllByRole("button", { pressed: false })).toHaveLength(0);
    // The only pressed buttons are the chosen planet chips.
    const chips = within(screen.getByRole("group", { name: "Chosen planets" })).getAllByRole("button");
    expect(chips).toHaveLength(2);
    expect(chips.every((c) => c.getAttribute("aria-pressed") === "true")).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Ready 2 of 2" }));
    expect(submit).toHaveBeenCalledWith({ planets: ["jord", "darien"] });
  });

  it("primary: a chip click deselects; deselecting everything registers selected: null again", () => {
    const submit = renderPrimary();

    mapClick("jord");
    mapClick("darien");
    fireEvent.click(screen.getByRole("button", { name: planetName("jord") }));
    expect(pick()?.selected).toEqual(["darien"]);

    mapClick("darien");
    expect(pick()?.selected).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Ready nothing" }));
    expect(submit).toHaveBeenCalledWith({ planets: [] });
  });

  it("primary: no exhausted planets - no map pick, a note instead of the chips", () => {
    const submit = renderPrimary({ planets: [] });

    expect(pick()).toBeNull();
    expect(screen.getByText("You have no exhausted planets.")).toBeTruthy();
    expect(screen.queryByRole("group", { name: "Chosen planets" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Ready nothing" }));
    expect(submit).toHaveBeenCalledWith({ planets: [] });
  });

  it("primary: busy - the map pick is disabled and the confirm button is disabled", () => {
    renderPrimary({ busy: true });

    expect(pick()).toBeNull();
    expect(screen.getByRole("button", { name: "Ready nothing" })).toBeDisabled();
  });

  it("secondary: two map clicks submit { planets: [a, b] }; a third is ignored", () => {
    const submit = renderSecondary();

    mapClick("darien");
    mapClick("mr");
    mapClick("jord");
    expect(pick()?.selected).toEqual(["darien", "mr"]);

    fireEvent.click(screen.getByRole("button", { name: "Ready 2 of 2 and follow" }));
    expect(submit).toHaveBeenCalledWith({ planets: ["darien", "mr"] });
  });
});
