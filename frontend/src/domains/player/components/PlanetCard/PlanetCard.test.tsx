import { StrictMode } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { PlanetCard } from "./PlanetCard";

const world = vi.hoisted(() => ({ spent: [] as string[] }));
vi.mock("@/state/useGameContext", async (original) => ({
  ...(await original<object>()),
  useGameData: () => ({
    // Another player's planet: the state is read through whoever controls it.
    playerData: [
      { discordId: "p1", faction: "sol", exhaustedPlanetAbilities: [] },
      { discordId: "p2", faction: "hacan", exhaustedPlanetAbilities: world.spent },
    ],
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({ useBoardEditor: () => ({}) }));
vi.mock("@/domains/network/useNetworkMe", () => ({ useIsHost: () => false }));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({ useDeskPlayer: () => null }));

const show = (props: Partial<Parameters<typeof PlanetCard>[0]> = {}) =>
  render(<StrictMode><PlanetCard planetId="jord" {...props} /></StrictMode>);
const target = () => useAppStore.getState().scrollToPlanetId;

beforeEach(() => {
  world.spent = [];
  useAppStore.setState({ scrollToPlanetId: null });
});

describe("PlanetCard click", () => {
  it("a click opens the information and leaves the map alone", () => {
    show();
    fireEvent.click(screen.getByText("Jord"));
    expect(screen.getByText("Faction homeworld")).toBeInTheDocument();
    expect(target()).toBeNull();
  });

  it("Shift + click moves the map and opens nothing", () => {
    show();
    fireEvent.click(screen.getByText("Jord"), { shiftKey: true });
    expect(target()).toBe("jord");
    expect(screen.queryByText("Faction homeworld")).toBeNull();
  });

  it.each(["jord", "avernus"])("while paying a click only picks, Shift included (%s)", (planetId) => {
    const onPick = vi.fn();
    show({ planetId, onPick });
    const card = screen.getByRole("button", { name: /Jord|Avernus/ });
    fireEvent.click(card);
    fireEvent.click(card, { shiftKey: true });
    expect(onPick).toHaveBeenCalledTimes(2);
    expect(target()).toBeNull();
  });

  it("a legendary planet follows the same rule, and its tab opens only the ability", () => {
    show({ planetId: "avernus" });
    fireEvent.click(screen.getByText("Ability"));
    expect(screen.getByText(/Planet ability/)).toBeInTheDocument();
    expect(target()).toBeNull();
    fireEvent.click(screen.getByText("Avernus", { selector: "[class*=planetName]" }), { shiftKey: true });
    expect(target()).toBe("avernus");
  });
});

describe("a spent legendary ability", () => {
  it("reads Exhausted in its own card while the planet is ready, and is normal again once readied", () => {
    world.spent = ["avernus"];
    const { unmount } = show({ planetId: "avernus", isExhausted: false });
    expect(screen.getByTitle(/: exhausted$/)).toBeInTheDocument();
    fireEvent.click(screen.getByText("Ability"));
    expect(screen.getByText("Exhausted")).toBeInTheDocument();
    unmount();

    world.spent = [];
    show({ planetId: "avernus", isExhausted: true });
    expect(screen.queryByTitle(/: exhausted$/)).toBeNull();
    fireEvent.click(screen.getByText("Ability"));
    expect(screen.queryByText("Exhausted")).toBeNull();
  });

  it("reads Exhausted in the planet's details", () => {
    world.spent = ["avernus"];
    show({ planetId: "avernus", isExhausted: false });
    fireEvent.click(screen.getByText("Avernus", { selector: "[class*=planetName]" }));
    expect(screen.getByText("Exhausted")).toBeInTheDocument();
  });
});
