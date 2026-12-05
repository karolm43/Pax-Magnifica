import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as boardFx from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { useHeroFx, fxTargets } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { SIGNATURE_FX } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { DevFxPage } from "./DevFxPage";
import { SPOT, fxBoard, fxDocument } from "./DevFxPage.board";
import { FX_CATALOG } from "./DevFxPage.catalog";

vi.mock("@/domains/battle/battleSound", async (original) => ({
  ...(await original<typeof import("@/domains/battle/battleSound")>()),
  playBattleSound: vi.fn(),
  preloadBattleSounds: vi.fn(),
}));

function renderPage(search = "") {
  const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/dev/fx${search}`]}>
        <DevFxPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** Every recipe of every `*_BOARD_FX` export: a table of recipes or a single recipe. */
function boardRecipes(): [string, unknown][] {
  return Object.entries(boardFx)
    .filter(([name]) => name.endsWith("_BOARD_FX"))
    .flatMap(([name, value]): [string, unknown][] =>
      "mark" in value
        ? [[name, value]]
        : Object.entries(value).map(([key, recipe]) => [`${name}.${key}`, recipe]),
    );
}

describe("/dev/fx catalogue", () => {
  it("has every signature and every recipe of every board table", () => {
    const listed = new Set(FX_CATALOG.map((e) => e.recipe));
    const tables: [string, unknown][] = [
      ...Object.entries(SIGNATURE_FX).map(([key, s]): [string, unknown] => [key, s.recipe]),
      ...boardRecipes(),
    ];
    expect(tables.length).toBeGreaterThan(70);
    expect(tables.filter(([, recipe]) => !listed.has(recipe as never)).map(([key]) => key)).toEqual([]);
    // One entry per recipe, each with its own address.
    expect(FX_CATALOG).toHaveLength(tables.length);
    expect(new Set(FX_CATALOG.map((e) => e.id)).size).toBe(tables.length);
  });

  it("knows the component behind every signature and hero", () => {
    const unknown = FX_CATALOG.filter(
      (e) => (e.kind === "signature" || e.kind === "hero") && (!e.faction || !e.text),
    );
    expect(unknown.map((e) => e.id)).toEqual([]);
  });

  it("gives every map effect a system to play in", () => {
    const idle = FX_CATALOG.filter((e) => {
      if (e.surface === "battle" || !("target" in e.recipe)) return false;
      const board = fxBoard(fxDocument(e.faction || "sol", e.scene));
      const owner = { faction: e.faction || "sol", color: null, ...e.run };
      return fxTargets(e.recipe, Object.values(board.tiles), owner, SPOT.stage).length === 0;
    });
    expect(idle.map((e) => e.id)).toEqual([]);
    // Builds one board per effect: about 4 s alone, more while the whole suite runs.
  }, 30_000);
});

describe("DevFxPage", () => {
  beforeEach(() => vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] }));
  afterEach(() => vi.useRealTimers());

  it("lists every entry and plays the clicked one on its surface", () => {
    renderPage();
    const list = screen.getByRole("navigation", { name: "Animations" });
    expect(within(list).getAllByRole("button")).toHaveLength(FX_CATALOG.length);

    fireEvent.click(within(list).getByRole("button", { name: /^Orbital Drop/ }));
    expect(useHeroFx.getState().run?.heroId).toBe("abilities:orbital_drop");
    expect(useHeroFx.getState().run?.recipe.mark).toBe("orbitaldrop");

    fireEvent.click(within(list).getByRole("button", { name: /^Ambush/ }));
    expect(useHeroFx.getState().run).toBeNull();
    expect(useBattleSignatureFx.getState().run?.component).toBe("abilities:ambush");
  });

  it("freezes the animation at ?at=", () => {
    const animation = { pause: vi.fn(), currentTime: 0, playbackRate: 1 };
    const original = Object.getOwnPropertyDescriptor(Element.prototype, "getAnimations");
    Element.prototype.getAnimations = () => [animation as unknown as Animation];
    try {
      renderPage("?fx=signature:abilities:star_forge&at=1400");
      expect(animation.pause).toHaveBeenCalled();
      expect(animation.currentTime).toBe(1400);
      // A still neither makes a sound nor ends.
      expect(useHeroFx.getState().run?.recipe.sounds).toBeUndefined();
      vi.advanceTimersByTime(60_000);
      expect(useHeroFx.getState().run).not.toBeNull();
    } finally {
      if (original) Object.defineProperty(Element.prototype, "getAnimations", original);
      else delete (Element.prototype as Partial<Element>).getAnimations;
    }
  });

  it("plays Short as a mark without the scene, and leaves the table alone", () => {
    const before = structuredClone(SIGNATURE_FX["abilities:star_forge"]);
    renderPage("?fx=signature:abilities:star_forge&short=1");
    const recipe = useHeroFx.getState().run?.recipe;
    expect(recipe?.ms).toBe(1200);
    expect(recipe?.dim).toBeUndefined();
    expect(SIGNATURE_FX["abilities:star_forge"]).toEqual(before);
  });

  it("shows the Yin infantry on two planets, or where ?units= puts them", () => {
    const { unmount } = renderPage("?fx=hero:yinhero&at=1300");
    expect(useHeroFx.getState().run?.heroUnits).toEqual({ arinam: 1, mr: 2 });
    expect(document.querySelectorAll('[data-part="pod"]')).toHaveLength(3);
    unmount();
    renderPage("?fx=hero:yinhero&at=1300&units=mr:3");
    const run = useHeroFx.getState().run;
    expect(run?.heroUnits).toEqual({ mr: 3 });
    expect(run?.areas?.map((a) => a.position)).toEqual([SPOT.mecatol]);
    expect(document.querySelectorAll('[data-planet="mr"] [data-part="pod"]')).toHaveLength(3);
  });

  it("is unmounted clean: no effect stays in the stores of the game", () => {
    const { unmount } = renderPage("?fx=hero:muaathero&at=100");
    expect(useHeroFx.getState().covers).toEqual({ [SPOT.stage]: "46" });
    unmount();
    expect(useHeroFx.getState().run).toBeNull();
    expect(useHeroFx.getState().covers).toEqual({});
  });
});
