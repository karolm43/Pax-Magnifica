import { StrictMode, type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { techs } from "@/entities/data/tech";
import type { PlayerData } from "@/entities/data/types";
import type { GameData } from "@/entities/game/types";
import { getTechData } from "@/entities/lookup/tech";
import { setVariantData } from "@/entities/lookup/variantData";
import { GameDataContext } from "@/state/GameContextProvider";
import { genericTechs, tableTechs } from "./tableTechs";
import { TechTableScene } from "./TechTable";
import { useTechTableStore } from "./techTableStore";
import { TechnologyOverlay } from "./TechnologyOverlay";
import { toResearchOptions } from "./techModel";

const me = vi.hoisted(() => ({ seat: undefined as unknown, spectator: false }));
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => me.seat }));
vi.mock("@/domains/network/useIsSpectator", () => ({ useIsSpectator: () => me.spectator }));

const seat = (faction: string, over: Partial<PlayerData> = {}) =>
  ({ faction, color: "red", scs: [], techs: [], exhaustedTechs: [], factionTechs: [], notResearchedFactionTechs: [], ...over }) as unknown as PlayerData;

const SOL = seat("sol", { scs: [2], techs: ["amd", "gd"], exhaustedTechs: ["amd"] });
const HACAN = seat("hacan", { scs: [1], techs: ["amd", "det"] });

const store = () => useTechTableStore.getState();
const inGame = (players: PlayerData[], node: ReactNode) => (
  <GameDataContext.Provider value={{ playerData: players } as unknown as GameData}>{node}</GameDataContext.Provider>
);
const names = (ids: string[]) => ids.map((id) => getTechData(id)!.name);

beforeEach(() => {
  me.seat = SOL;
  me.spectator = false;
  useTechTableStore.setState({ open: false, selected: null, hosts: 0 });
});
afterEach(() => {
  setVariantData(null);
  document.querySelectorAll("[data-blocking-scene]").forEach((el) => el.remove());
});

describe("tableTechs", () => {
  it("has every technology of any faction once, in its newest printing", () => {
    const ids = genericTechs().map((t) => t.id);
    // 6 of each colour and 9 unit upgrades: the engine's pool for the official game.
    expect(ids).toHaveLength(33);
    expect(ids).toContain("x89c4");
    for (const old of ["x89", "x89_base", "md_base", "md_c1"]) expect(ids).not.toContain(old);
    expect(new Set(genericTechs().map((t) => t.name)).size).toBe(33);
  });

  it("adds the faction technologies of the seated players only, researched or not, and any other held one", () => {
    const own = techs.filter((t) => t.faction === "hacan").map((t) => t.alias);
    expect(own.length).toBeGreaterThan(1);
    const foreign = techs.find((t) => t.faction === "nekro")!.alias;
    const rows = tableTechs([seat("sol", { techs: ["amd", foreign] }), seat("hacan", { factionTechs: own.slice(0, 1), notResearchedFactionTechs: own.slice(1) })]);
    expect(rows.map((r) => r.id)).toEqual(expect.arrayContaining([...own, foreign]));
    expect(rows).toHaveLength(33 + own.length + 1);
  });

  it.each([3, 8])("with %i players names every owner and whose copy is exhausted", (n) => {
    const factions = ["sol", "hacan", "letnev", "saar", "xxcha", "yin", "winnu", "muaat"].slice(0, n);
    const players = factions.map((f, i) => seat(f, { techs: ["nm"], exhaustedTechs: i % 2 ? ["nm"] : [] }));
    const row = tableTechs(players).find((r) => r.id === "nm")!;
    expect(row.owners.map((o) => o.player.faction)).toEqual(factions);
    expect(row.owners.map((o) => o.exhausted)).toEqual(factions.map((_, i) => i % 2 === 1));
  });

  it("a technology that only PAX has stands in the tree of a PAX game", () => {
    const player = seat("nekro", { techs: ["absol_techquantumcore"] });
    expect(tableTechs([player]).some((r) => r.id === "absol_techquantumcore")).toBe(false);
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      decks: {},
      entries: {
        technologies: {
          absol_techquantumcore: { alias: "absol_techquantumcore", name: "Quantumcore", types: ["CYBERNETIC", "WARFARE"], source: "absol", text: "x" },
        },
      },
    });
    const row = tableTechs([player]).find((r) => r.id === "absol_techquantumcore");
    expect(row).toMatchObject({ name: "Quantumcore", owners: [{ player, exhausted: false }] });
    expect(row!.color).not.toBeNull();
  });
});

describe("TechTableScene", () => {
  const open = (id?: string) => act(() => store().show(id));

  it("marks the technologies changed by PAX, and only those", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET], badges: {}, decks: {},
      entries: { technologies: { st: { alias: "st", name: "Transit Diodes (PAX)", text: "PAX text." } } },
    });
    render(inGame([SOL], <TechTableScene />));
    open();
    const changed = screen.getByRole("button", { name: /^Transit Diodes \(PAX\)/ });
    expect(screen.getAllByRole("img", { name: "Changed by PAX" })).toEqual([within(changed).getByRole("img", { name: "Changed by PAX" })]);
  });

  it("says on each technology who has it, in turn order, and which ones nobody has", () => {
    render(inGame([SOL, HACAN], <TechTableScene />));
    expect(screen.queryByRole("dialog")).toBeNull();
    open();
    const scene = within(screen.getByRole("dialog", { name: "Technologies" }));
    const [amd, det, gd, ps] = names(["amd", "det", "gd", "ps"]);
    const both = scene.getByRole("button", { name: `${amd} - owned by Hacan, Sol (exhausted)` });
    expect(both).toHaveAttribute("data-status", "exhausted");
    expect(within(both).getByTitle("Sol: exhausted")).toHaveAttribute("data-exhausted");
    expect(within(both).getByTitle("Hacan")).not.toHaveAttribute("data-exhausted");
    expect(scene.getByRole("button", { name: `${gd} - owned by Sol` })).toHaveAttribute("data-status", "owned");
    expect(scene.getByRole("button", { name: `${det} - owned by Hacan` })).toHaveAttribute("data-status", "others");
    expect(scene.getByRole("button", { name: `${ps} - nobody has it` })).toHaveAttribute("data-status", "nobody");
  });

  it("a click only reads: the card and its owners, no way to take the technology", () => {
    render(inGame([SOL, HACAN], <TechTableScene />));
    open();
    const scene = within(screen.getByRole("dialog", { name: "Technologies" }));
    fireEvent.click(scene.getByRole("button", { name: /^Antimass Deflectors/ }));
    const owners = within(scene.getByRole("region", { name: "Technology card" })).getAllByRole("listitem");
    expect(owners.map((li) => li.textContent)).toEqual(["HacanReady", "Sol (you)Exhausted"]);
    expect(scene.queryByRole("button", { name: /^(Research|Gain|Decline|Back)/ })).toBeNull();
  });

  it("opens on the asked technology, also one nobody has", () => {
    render(inGame([SOL], <TechTableScene />));
    open("asc");
    const card = within(screen.getByRole("region", { name: "Technology card" }));
    expect(card.getAllByText(names(["asc"])[0]).length).toBeGreaterThan(0);
    expect(card.getByText("Nobody has this technology.")).toBeVisible();
  });

  it("an observer has no technologies of their own, though the board is seen from a seat", () => {
    me.spectator = true;
    render(inGame([SOL, HACAN], <TechTableScene />));
    open("gd");
    const scene = within(screen.getByRole("dialog", { name: "Technologies" }));
    expect(scene.getByRole("button", { name: /^Gravity Drive/ })).toHaveAttribute("data-status", "others");
    expect(scene.queryByText(/yours/)).toBeNull();
    expect(scene.queryByText(/\(you\)/)).toBeNull();
  });

  it("closes with Escape and gives the focus back", () => {
    render(inGame([SOL], <><button type="button">Before</button><TechTableScene /></>));
    screen.getByRole("button", { name: "Before" }).focus();
    open();
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Before" })).toHaveFocus();
  });

  const cover = async () => {
    const scene = document.createElement("div");
    scene.setAttribute("data-blocking-scene", "");
    await act(async () => { document.body.append(scene); await Promise.resolve(); });
    return () => act(async () => { scene.remove(); await Promise.resolve(); });
  };

  it("waits under a scene that owns the screen, and the focus comes back to the same technology", async () => {
    render(inGame([SOL], <TechTableScene />));
    open();
    screen.getByRole("button", { name: /^Gravity Drive/ }).focus();
    const uncover = await cover();
    expect(screen.queryByRole("dialog")).toBeNull();
    (document.activeElement as HTMLElement).blur(); // a browser takes the focus off a hidden element, jsdom does not
    await uncover();
    expect(screen.getByRole("dialog", { name: "Technologies" })).toBeVisible();
    expect(screen.getByRole("button", { name: /^Gravity Drive/ })).toHaveFocus();
  });

  it("opened under such a scene, it takes the keyboard when the scene ends", async () => {
    render(inGame([SOL], <><button type="button">Before</button><TechTableScene /></>));
    screen.getByRole("button", { name: "Before" }).focus();
    const uncover = await cover();
    open();
    (document.activeElement as HTMLElement).blur(); // focusing a hidden element does nothing in a browser
    await uncover();
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("the whole table during a research (T-0880)", () => {
  const research = vi.fn();
  const row = { id: "pi", name: getTechData("pi")!.name, color: "CYBERNETIC", unitUpgrade: false, faction: null, baseUpgrade: null, prerequisites: [], missing: {}, status: "available" };
  // The planets of the payment ask for the game state.
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } });
  const both = (shown: boolean) => (
    <StrictMode>
      <QueryClientProvider client={client}>
      {inGame([SOL, HACAN], (
        <>
          <TechTableScene />
          {shown && (
            <TechnologyOverlay options={toResearchOptions({ tree: [row], cost: 4, planets: { jord: 4 }, trade_goods: 3 })} title="Research" subtitle="Choose" playerName="Sol" busy={false} onResearch={research} />
          )}
        </>
      ))}
      </QueryClientProvider>
    </StrictMode>
  );
  const onlyWindow = () => {
    const dialogs = screen.getAllByRole("dialog");
    expect(dialogs).toHaveLength(1);
    expect(dialogs[0]).toHaveAccessibleName("Technology research");
    return within(dialogs[0]);
  };

  beforeEach(() => research.mockClear());
  /** Picks the technology and adds a trade good by hand to the planet that already pays the cost. */
  const pick = () => {
    fireEvent.click(onlyWindow().getByRole("button", { name: `${row.name} - Can research` }));
    fireEvent.click(onlyWindow().getByRole("button", { name: "Spend more trade goods" }));
  };
  const expectPickKept = () => {
    expect(research).not.toHaveBeenCalled();
    fireEvent.click(onlyWindow().getByRole("button", { name: `Research ${row.name}` }));
    expect(research).toHaveBeenCalledExactlyOnceWith({ tech: "pi", skips: [], planets: ["jord"], trade_goods: 1 });
  };

  it("is the second view of the one window: reading another technology there leaves the pick and its payment", () => {
    render(both(true));
    pick();
    fireEvent.click(onlyWindow().getByRole("radio", { name: "Whole table" }));
    fireEvent.click(onlyWindow().getByRole("button", { name: /^Gravity Drive/ }));
    expect(store().selected).toBe("gd");
    expect(onlyWindow().queryByRole("button", { name: /^Research/ })).toBeNull();
    fireEvent.click(onlyWindow().getByRole("radio", { name: "My research" }));
    expectPickKept();
  });

  it("put aside with a pick, then the table opened and closed: the pick and its payment are still there", () => {
    render(both(true));
    pick();
    fireEvent.click(screen.getByRole("button", { name: "Show board" }));
    act(() => store().show("asc"));
    act(() => store().close());
    fireEvent.click(screen.getByRole("button", { name: "Open technology research" }));
    expectPickKept();
  });

  it("asked for from the top bar while the research stands aside, it opens there; closing brings the pill back", () => {
    render(both(true));
    fireEvent.click(screen.getByRole("button", { name: "Show board" }));
    act(() => store().show("asc"));
    expect(onlyWindow().getByRole("region", { name: "Technology card" })).toBeVisible();
    act(() => store().close());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Open technology research" })).toBeVisible();
  });

  it("a research that begins while the table is read takes its place; after it the table opens alone again", () => {
    const view = render(both(false));
    act(() => store().show());
    expect(screen.getByRole("dialog", { name: "Technologies" })).toBeVisible();
    view.rerender(both(true));
    expect(onlyWindow().getByRole("region", { name: "Technology tree" })).toBeVisible();
    view.rerender(both(false));
    expect(screen.queryByRole("dialog")).toBeNull();
    act(() => store().show());
    expect(screen.getAllByRole("dialog").map((d) => d.getAttribute("aria-label"))).toEqual(["Technologies"]);
  });
});
