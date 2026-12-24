import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { useTechTableStore } from "@/domains/technology/techTableStore";
import { TopBar } from "./TopBar";

const desk = vi.hoisted(() => ({
  discordId: "p1", faction: "sol", color: "red", tacticalCC: 3, fleetCC: 3, strategicCC: 2, tg: 1, leaders: [], fragments: [], relics: [],
  resources: 7, totResources: 9, optimalResources: 5, totOptimalResources: 6,
  influence: 4, totInfluence: 8, optimalInfluence: 4, totOptimalInfluence: 5, flexValue: 0, totFlexValue: 0,
  breakthrough: undefined as { breakthroughId: string; unlocked: boolean } | undefined,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({ useDeskPlayer: () => desk }));
vi.mock("@/domains/map/components/hooks/useTokenDrag", () => ({ useTokenDrag: () => ({ dragRef: null, ghost: null, enabled: false }) }));
vi.mock("@/domains/search/BoardSearch", () => ({ BoardSearch: () => null }));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("./ScreenMenu", () => ({ ScreenMenu: () => null }));
vi.mock("./TableStatus", () => ({ TableStatus: ({ float }: { float?: string }) => <p data-float={float}>Your move</p> }));

const DEFAULTS = {
  faction: "sol", resources: 7, totResources: 9, optimalResources: 5, totOptimalResources: 6,
  influence: 4, totInfluence: 8, optimalInfluence: 4, totOptimalInfluence: 5, flexValue: 0, totFlexValue: 0,
};

beforeEach(() => {
  Object.assign(desk, DEFAULTS, { breakthrough: undefined });
  useMainTabStore.setState({ current: "map" });
  useTechTableStore.setState({ open: false, selected: null, hosts: 0 });
});

/** Render after the desk is set for the case (each test sets its own numbers first). */
const show = () => render(<MemoryRouter><TopBar /></MemoryRouter>);

/** The dial fill of a planet stat: its `data-part="best"` gauge path. */
const gaugeOf = (stat: HTMLElement) => stat.querySelector<SVGPathElement>('[data-part="best"]');

describe("TopBar planet dials (T-0877)", () => {
  it("shows the best use as the dial number and the most at its end; equal best and most is one number", () => {
    show();
    const res = screen.getByRole("img", { name: /^Resources: best use 5/ });
    // The large number is the BEST (5), the smaller hanging number the MOST (7): swapping them fails here.
    expect(res.querySelector("b")).toHaveTextContent("5");
    expect(res.querySelector("small")).toHaveTextContent("7");
    expect(gaugeOf(res)).toHaveAttribute("stroke-dasharray", `${(5 / 7) * 100} 100`);
    // Tip rows say the same in short words, exhausted planets included (+2 of the 9 total).
    expect(res).toHaveTextContent(/Best\s*5/);
    expect(res).toHaveTextContent(/Most\s*7/);
    expect(res).toHaveTextContent(/Exhausted\s*\+2/);
    expect(res).toHaveAttribute(
      "aria-label",
      "Resources: best use 5, when each ready planet pays its better value. At most 7, when all of them pay resources. With the exhausted planets: 9.",
    );

    // Influence: best (4) equals the most (4) - one number, a full dial, no "Most" row.
    const inf = screen.getByRole("img", { name: /^Influence: 4 from your ready planets/ });
    expect(inf.querySelector("b")).toHaveTextContent("4");
    expect(inf.querySelector("small")).toBeNull();
    expect(gaugeOf(inf)).toHaveAttribute("stroke-dasharray", "100 100");
    expect(inf).not.toHaveTextContent(/Most/);
    expect(inf).toHaveTextContent(/Exhausted\s*\+4/);
  });

  it("marks mixed planets with one hexagon between the dials, and none without them", () => {
    show();
    // No flex planets in the default desk: no hexagon.
    expect(screen.queryByRole("img", { name: /Mixed planets/ })).toBeNull();
  });

  it("shows the mixed mark and counts it for either kind when flex planets are ready", () => {
    // Re-render with two mixed planets ready (flexValue 2); both kinds then have best < most.
    Object.assign(desk, { flexValue: 2, totFlexValue: 2, optimalInfluence: 3 });
    show();
    const mixed = screen.getAllByRole("img", { name: /Mixed planets: 2 more/ });
    expect(mixed).toHaveLength(1);
    expect(mixed[0]).toHaveTextContent("+2");
    expect(mixed[0]).toHaveTextContent(/Either kind\s*\+2/);

    const res = screen.getByRole("img", { name: /^Resources: best use 5/ });
    expect(res).toHaveAttribute("aria-label", expect.stringContaining("Another 2 can be either kind"));
    expect(res).toHaveTextContent(/Mixed\s*\+2/);
  });

  it("flexSpendOnly (Xxcha breakthrough): one either-kind number per dial, no best/most split, no hexagon", () => {
    Object.assign(desk, {
      faction: "xxcha",
      breakthrough: { breakthroughId: "xxchabt", unlocked: true },
      flexValue: 6,
      totFlexValue: 9,
      optimalResources: 9,
      optimalInfluence: 9,
    });
    show();
    const res = screen.getByRole("img", { name: /^Resources: 6\. Every ready planet pays/ });
    const inf = screen.getByRole("img", { name: /^Influence: 6\. Every ready planet pays/ });
    for (const dial of [res, inf]) {
      expect(dial.querySelector("b")).toHaveTextContent("6");
      expect(dial.querySelector("small")).toBeNull();
      expect(dial).toHaveTextContent(/Either kind\s*6/);
      expect(dial).not.toHaveTextContent(/\bBest\b/);
      // The total with exhausted planets is back in the tip and the aria-label (9 ready+exhausted).
      expect(dial).toHaveTextContent(/Exhausted\s*\+3/);
      expect(dial).toHaveAttribute("aria-label", expect.stringContaining("With the exhausted planets: 9."));
    }
    expect(screen.queryByRole("img", { name: /Mixed planets/ })).toBeNull();
  });
});

describe("TopBar command tokens (T-0877 round 4)", () => {
  it("renders Tactic, Fleet and Strategy in that order with their counts", () => {
    show();
    const group = screen.getByRole("group", { name: "Command tokens" });
    const tokens = Array.from(group.querySelectorAll<HTMLElement>("[data-pool]"));
    expect(tokens.map((t) => t.getAttribute("aria-label"))).toEqual([
      "Tactic tokens: 3",
      "Fleet tokens: 3",
      "Strategy tokens: 2",
    ]);
    expect(tokens.map((t) => t.getAttribute("data-pool"))).toEqual(["Tactic", "Fleet", "Strategy"]);
    for (const token of tokens) {
      expect(token.querySelector("small")).not.toBeNull();
      expect(token.querySelector("b")).not.toBeNull();
    }
  });

  it("puts the tokens into the bar over a full view with the one --low switch (no tray, no names)", () => {
    const read = (path: string) => readFileSync(resolve(__dirname, path), "utf8");
    const screenCss = read("gameScreen.css");
    // One switch: a scene, a page or the player areas set --low; the map keeps the hanging tray.
    expect(screenCss).toMatch(/:is\(\[data-off-map\], :has\(\[data-fullscreen-overlay\]\)\)[^}]*--low:\s*1/);
    expect(screenCss).toMatch(/--map-viewport-top:\s*calc\(var\(--app-header-height\) \+ 38px \* \(1 - var\(--low\)\)\)/);
    const css = read("TopBar.module.css");
    // The tokens shrink into the bar and the tray plus their names fade out with the same switch.
    expect(css).toMatch(/\.tokens \{[^}]*scale:\s*calc\(1 - 0\.39 \* var\(--low, 0\)\)/);
    expect(css).toMatch(/\.tokens > svg, \.token small \{ opacity:\s*calc\(1 - var\(--low, 0\)\)/);
  });
});

describe("TopBar", () => {
  it("has four pages, and the technologies of the table one click away on each", () => {
    show();
    const pages = within(screen.getByRole("navigation", { name: "Game pages" }));
    expect(pages.getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual(["Map", "Objectives", "Player", "Players"]);
    for (const tab of ["map", "objectives", "player", "players"] as const) {
      act(() => useMainTabStore.setState({ current: tab }));
      const techs = screen.getByRole("button", { name: "Technologies" });
      fireEvent.click(techs);
      expect(useTechTableStore.getState().open).toBe(true);
      expect(techs).toHaveAttribute("aria-pressed", "true");
      fireEvent.click(techs);
      expect(useTechTableStore.getState().open).toBe(false);
    }
  });

  it("says whose move it is on every page but the map, where the players' column does", () => {
    show();
    expect(screen.queryByText("Your move")).toBeNull();
    act(() => useMainTabStore.setState({ current: "objectives" }));
    expect(screen.getByText("Your move")).toHaveAttribute("data-float", "page");
  });
});
