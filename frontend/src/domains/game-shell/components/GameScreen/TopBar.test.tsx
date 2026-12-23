import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { TopBar } from "./TopBar";

const desk = vi.hoisted(() => ({
  discordId: "p1", faction: "sol", color: "red", tacticalCC: 3, fleetCC: 3, strategicCC: 2, tg: 1, leaders: [], fragments: [], relics: [],
  resources: 7, totResources: 9, optimalResources: 5, totOptimalResources: 6,
  influence: 4, totInfluence: 8, optimalInfluence: 4, totOptimalInfluence: 5, flexValue: 0, totFlexValue: 0,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({ useDeskPlayer: () => desk }));
vi.mock("@/domains/map/components/hooks/useTokenDrag", () => ({ useTokenDrag: () => ({ dragRef: null, ghost: null, enabled: false }) }));
vi.mock("@/domains/search/BoardSearch", () => ({ BoardSearch: () => null }));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("./ScreenMenu", () => ({ ScreenMenu: () => null }));
vi.mock("./TableStatus", () => ({ TableStatus: ({ float }: { float?: string }) => <p data-float={float}>Your move</p> }));

beforeEach(() => {
  useMainTabStore.setState({ current: "map" });
  render(<MemoryRouter><TopBar /></MemoryRouter>);
});

describe("TopBar", () => {
  it("shows the best use of the planets, and leaves it out when it says nothing new", () => {
    expect(screen.getByRole("img", { name: /^Resources: 7/ })).toHaveTextContent(/best 5.*7\/9/);
    expect(screen.getByRole("img", { name: /^Influence: 4/ })).not.toHaveTextContent("best");
  });

  it("says whose move it is on every page but the map, where the players' column does", () => {
    expect(screen.queryByText("Your move")).toBeNull();
    act(() => useMainTabStore.setState({ current: "objectives" }));
    expect(screen.getByText("Your move")).toHaveAttribute("data-float", "page");
  });
});
