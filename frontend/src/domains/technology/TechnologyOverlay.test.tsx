import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getTechData } from "@/entities/lookup/tech";
import { TechnologyOverlay } from "./TechnologyOverlay";
import techStyles from "./TechnologyOverlay.module.css";
import { toResearchOptions, type TechRow } from "./techModel";

/**
 * T-0438 (docs/audit/2026-12-09/WINDOWS_REVIEW.md item 11): a technology tile shows its whole
 * name on up to two lines (the tile grows in height, not width) instead of one line cut with
 * "..."; the full name is the tile's accessible name.
 */

const scenes: HTMLElement[] = [];
afterEach(() => {
  scenes.splice(0).forEach((el) => el.remove());
  document.documentElement.removeAttribute("data-lw-max-1200");
  vi.restoreAllMocks();
});

/** A blocking scene marker enters/leaves the DOM (exploration, relic reveal, key moment). */
async function sceneUp() {
  const scene = document.createElement("div");
  scene.setAttribute("data-blocking-scene", "");
  scenes.push(scene);
  await act(async () => {
    document.body.append(scene);
    await Promise.resolve();
  });
  return scene;
}

async function sceneDown(scene: HTMLElement) {
  await act(async () => {
    scene.remove();
    await Promise.resolve();
  });
}

function renderTech() {
  const name = getTechData("pi")!.name;
  const row: TechRow = {
    id: "pi",
    name,
    color: "CYBERNETIC",
    unitUpgrade: false,
    faction: null,
    baseUpgrade: null,
    prerequisites: ["CYBERNETIC"],
    missing: {},
    status: "available",
  };
  render(
    <TechnologyOverlay
      options={toResearchOptions({ tree: [row] })}
      title="Research"
      subtitle="Choose a technology"
      playerName="Player"
      busy={false}
      onResearch={() => {}}
    />,
  );
  return { name, row };
}

describe("TechnologyOverlay under a blocking scene (T-0521)", () => {
  it("paints nothing while a scene blocks, then returns with its pick intact", async () => {
    const { name } = renderTech();
    fireEvent.click(screen.getByRole("button", { name: `${name} - Can research` }));
    const research = screen.getByRole("button", { name: `Research ${name}` });
    expect(research).toBeTruthy();
    // Silent on click (the research event answers it); hover tick kept via its primary plate.
    expect(research).toHaveAttribute("data-sound", "none");
    const dialog = screen.getByRole("dialog", { name: "Technology research" });

    const scene = await sceneUp();
    // Still mounted (same node, hidden wrapper) but not visible / not paintable.
    expect(dialog).not.toBeVisible();
    expect(screen.queryByRole("dialog", { name: "Technology research" })).toBeNull();

    await sceneDown(scene);
    expect(dialog).toBeVisible();
    expect(screen.getByRole("dialog", { name: "Technology research" })).toBeTruthy();
    // The selection made before the scene is still there.
    expect(screen.getByRole("button", { name: `${name} - Can research` })).toHaveAttribute(
      "data-selected",
    );
  });

  it("its minimized pill also waits out the scene", async () => {
    renderTech();
    fireEvent.click(screen.getByRole("button", { name: "Show board" }));
    const pill = screen.getByRole("button", { name: "Open technology research" });
    expect(pill).toBeVisible();

    const scene = await sceneUp();
    expect(pill).not.toBeVisible();
    expect(screen.queryByRole("button", { name: "Open technology research" })).toBeNull();

    await sceneDown(scene);
    expect(pill).toBeVisible();
  });

  it("Hide -> pill -> scene by keyboard: focus lands on the pill, then back inside the scene, never on <body>", async () => {
    renderTech();
    const showBoard = screen.getByRole("button", { name: "Show board" });
    showBoard.focus();
    fireEvent.click(showBoard);
    const pill = await screen.findByRole("button", { name: "Open technology research" });
    await waitFor(() => expect(pill).toHaveFocus());

    pill.focus();
    fireEvent.click(pill);
    const dialog = await screen.findByRole("dialog", { name: "Technology research" });
    await waitFor(() => {
      expect(document.activeElement).not.toBe(document.body);
      expect(dialog.contains(document.activeElement)).toBe(true);
    });
  });

  it("focus and scroll survive a scene: the portal stays mounted under `hidden` (attempt 2)", async () => {
    const { name } = renderTech();
    const tile = screen.getByRole("button", { name: `${name} - Can research` });
    tile.focus();
    expect(document.activeElement).toBe(tile);
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    const scroller = dialog.querySelector(`.${techStyles.panelScroll}`) as HTMLElement;
    expect(scroller).not.toBeNull();
    scroller.scrollTop = 42;

    const scene = await sceneUp();
    // The same DOM nodes stay connected under the hidden wrapper (a `return null` portal
    // would have unmounted them, losing focus target and scroll position alike).
    expect(dialog).not.toBeVisible();
    expect(tile.isConnected).toBe(true);
    expect(scroller.isConnected).toBe(true);

    await sceneDown(scene);
    expect(screen.getByRole("button", { name: `${name} - Can research` })).toBe(tile);
    expect(document.activeElement).toBe(tile);
    expect(scroller.scrollTop).toBe(42);
  });
});

describe("TechnologyOverlay on the scene shell (T-0564)", () => {
  // T-0878: the scene keeps the hand, so its edges are the ones battle, invasion and production share.
  it("keeps the hand on this scene, and drops the claim under another scene", async () => {
    renderTech();
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    expect(dialog.className.split(" ")).toContain(techStyles.overlay);
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    expect(dialog).toHaveAttribute("data-keeps-hand");

    // Under another scene it no longer claims the hand.
    await sceneUp();
    expect(dialog).not.toHaveAttribute("data-keeps-hand");
  });

  it("is a non-modal fullscreen scene whose last child is the shell cue anchor", () => {
    renderTech();
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    expect(dialog).not.toHaveAttribute("aria-modal");
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    // One window child (the audit measures it) plus the shell's zero-tall cue anchor.
    expect(dialog.children).toHaveLength(2);
    expect(dialog.lastElementChild).toBeTruthy();
    expect(dialog.lastElementChild!.children).toHaveLength(0);
  });

  it("shows the More below cue inside the tree when its pane is taller than the pane", async () => {
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockImplementation(function (this: HTMLElement) {
      return this.classList.contains(techStyles.panelScroll) ? 1000 : 200;
    });
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    renderTech();
    const tree = screen.getByRole("region", { name: "Technology tree" });
    const cue = await within(tree).findByRole("button", { name: "More below" });
    // The cue is a row of its own UNDER the tree's scroll box, never laid over the tiles.
    const scroller = tree.querySelector(`.${techStyles.panelScroll}`) as HTMLElement;
    expect(scroller.contains(cue)).toBe(false);
    expect(cue.closest(`.${techStyles.cueStrip}`)?.previousElementSibling).toBe(scroller);
    fireEvent.click(cue);
    expect(scroller.scrollTop).toBeGreaterThan(0);
  });

  it("at data-lw-max-1200 the More below cue hangs on .body, the box that really scrolls", async () => {
    document.documentElement.setAttribute("data-lw-max-1200", "");
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockImplementation(function (this: HTMLElement) {
      return this.classList.contains(techStyles.body) ? 1000 : 200;
    });
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    renderTech();
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    const body = dialog.querySelector(`.${techStyles.body}`) as HTMLElement;
    expect(body).not.toBeNull();
    const cue = await within(body).findByRole("button", { name: "More below" });
    expect(cue.closest(`.${techStyles.bodyCue}`)).not.toBeNull();
    fireEvent.click(cue);
    expect(body.scrollTop).toBeGreaterThan(0);
  });

  // T-0878: the rail has one width; what changes with the pick is its content and the Research button.
  it("shows a placeholder until a technology is picked, then its detail and an enabled Research", () => {
    const { name } = renderTech();
    const detail = screen.getByRole("region", { name: "Selected technology" });
    expect(within(detail).getByText("Pick a technology in the tree.")).toBeTruthy();
    expect(within(detail).queryByRole("heading")).toBeNull();
    expect(screen.getByRole("button", { name: "Research" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: `${name} - Can research` }));
    expect(within(detail).getByRole("heading", { name })).toBeTruthy();
    expect(within(detail).queryByText("Pick a technology in the tree.")).toBeNull();
    expect(screen.getByRole("button", { name: `Research ${name}` })).toBeEnabled();
  });
});

describe("TechnologyOverlay tile names (T-0438)", () => {
  it("names the tile by the full catalog name in its accessible name", () => {
    const name = getTechData("pi")!.name;
    const row: TechRow = {
      id: "pi",
      name,
      color: "CYBERNETIC",
      unitUpgrade: false,
      faction: null,
      baseUpgrade: null,
      prerequisites: ["CYBERNETIC"],
      missing: {},
      status: "available",
    };
    render(
      <TechnologyOverlay
        options={toResearchOptions({ tree: [row] })}
        title="Research"
        subtitle="Choose a technology"
        playerName="Player"
        busy={false}
        onResearch={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: `${name} - Can research` })).toBeTruthy();
  });
});

/** T-0878: symbols on the column heads, effects of any colour, the synergy, words instead of icons. */
describe("TechnologyOverlay technology symbols (T-0878)", () => {
  const tile = (over: Partial<TechRow>): TechRow => ({
    id: "st",
    name: "Sarween Tools",
    color: "CYBERNETIC",
    unitUpgrade: false,
    faction: null,
    baseUpgrade: null,
    prerequisites: [],
    missing: {},
    status: "owned",
    ...over,
  });
  const CYBERNETIC = [
    { kind: "technology", id: "st", name: "Sarween Tools" },
    { kind: "planet", id: "semlore", name: "Sem-Lore", usable: true },
    { kind: "planet", id: "lazar", name: "Lazar", usable: false },
  ];
  const renderWith = (raw: Record<string, unknown>) =>
    render(
      <TechnologyOverlay
        options={toResearchOptions({ tree: [tile({})], ...raw })}
        title="Research"
        subtitle="Choose a technology"
        playerName="Player"
        busy={false}
        onResearch={() => {}}
      />,
    );
  const breakthrough = (active: boolean) => ({
    id: "saarbt",
    name: getBreakthroughData("saarbt")!.name,
    synergy: ["PROPULSION", "WARFARE"],
    unlocked: active,
    exhausted: false,
    active,
  });

  it("shows one symbol per counted symbol and the technologies apart, in words", () => {
    renderWith({ symbol_sources: { CYBERNETIC } });
    const head = screen.getByRole("group", { name: /^Cybernetic: 2 symbols; 1 technology: Sarween Tools; 1 planet: Sem-Lore/ });
    const symbols = head.querySelector(`.${techStyles.symbols}`) as HTMLElement;
    expect([...symbols.children].map((el) => el.getAttribute("data-kind"))).toEqual(["technology", "planet"]);
    expect(symbols.textContent).toBe("");
    expect(within(head).getByText("1 tech")).toBeTruthy();
    // The total stands nowhere as a digit: it was read as the number of technologies.
    expect(head.textContent!.match(/\d+/g)).toEqual(["1"]);
    expect(within(screen.getByRole("group", { name: "Warfare: 0 symbols" })).getByText("0 techs")).toBeTruthy();
  });

  it("keeps an exhausted planet in view, outside the symbols that count", () => {
    renderWith({ symbol_sources: { CYBERNETIC } });
    const head = screen.getByRole("group", { name: /1 exhausted planet, not counted: Lazar/ });
    const word = within(head).getByText("exhausted");
    expect(word.querySelectorAll('[data-kind="exhausted"]')).toHaveLength(1);
    expect(word.closest(`.${techStyles.symbols}`)).toBeNull();
  });

  it("lists the effects of any colour above the tree with their limits", () => {
    renderWith({ relic_skips: ["prophetstears"], aida: true });
    const items = within(screen.getByRole("list", { name: "Any colour" })).getAllByRole("listitem");
    expect(items.map((li) => li.textContent)).toEqual([
      "The Prophet's Tears",
      "AI Development Algorithmunit upgrades only",
    ]);
  });

  it("has no Any colour row when nothing fits any colour", () => {
    renderWith({ breakthrough: breakthrough(true) });
    expect(screen.queryByRole("list", { name: "Any colour" })).toBeNull();
    expect(screen.queryByText("Any colour")).toBeNull();
  });

  it.each([
    [true, /Synergy: also counts as/, "Synergy active"],
    [false, /Synergy with.*locked/, "Locked - not in effect"],
  ])("shows the synergy in the heads of its two colours only (active: %s)", (active, words, status) => {
    renderWith({ breakthrough: breakthrough(active) });
    const head = (label: string) => screen.getByRole("group", { name: new RegExp(`^${label}: `) });
    expect(head("Propulsion")).toHaveTextContent(words);
    expect(within(head("Propulsion")).getByRole("img", { name: /warfare/i })).toBeTruthy();
    expect(head("Warfare")).toHaveTextContent(words);
    expect(within(head("Warfare")).getByRole("img", { name: /propulsion/i })).toBeTruthy();
    expect(head("Biotic")).not.toHaveTextContent(/synergy/i);
    expect(head("Cybernetic")).not.toHaveTextContent(/synergy/i);
    expect(screen.getByText(status)).toBeTruthy();
  });

  it("shows the breakthrough by name and synergy, without its ability text", () => {
    renderWith({ breakthrough: breakthrough(true) });
    const { name, text } = getBreakthroughData("saarbt")!;
    expect(text).toMatch(/^ACTION: /);
    expect(screen.getByText(name)).toBeTruthy();
    expect(screen.getByText(/count as the other when researching/)).toBeTruthy();
    expect(screen.queryByText(text)).toBeNull();
    expect(document.body).not.toHaveTextContent("Exhaust this card");
  });

  it("claims no symbols in a bare gain pick, which is sent none", () => {
    renderWith({ gain: { mandatory: false, tokenPool: null, tokens: 0, note: "" } });
    expect(screen.queryByRole("group", { name: /symbols?/ })).toBeNull();
    expect(screen.queryByText(/^\d+ techs?$/)).toBeNull();
    expect(screen.queryByText("No symbols")).toBeNull();
    expect(screen.getByText("Cybernetic")).toBeTruthy();
  });

  it("names the effect that gives a prerequisite", () => {
    renderWith({
      tree: [tile({ id: "td", name: "Transit Diodes", status: "available", prerequisites: ["CYBERNETIC"] })],
      symbol_sources: { CYBERNETIC: [{ kind: "effect", id: "yincommander", name: "Brother Omar" }] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Transit Diodes - Can research" }));
    const detail = screen.getByRole("region", { name: "Selected technology" });
    expect(within(detail).getByText("1 via Brother Omar")).toBeTruthy();
    expect(within(detail).queryByText(/via synergy/)).toBeNull();
  });

  it.each([
    ["owned", "Owned"],
    ["exhausted", "Exhausted"],
    ["available", "Can research"],
    ["skippable", "Skip 1"],
    ["locked", "Missing 1"],
  ] as const)("tells the state %s of a tile in words, without an icon", (status, words) => {
    renderWith({ tree: [tile({ status, missing: status === "skippable" || status === "locked" ? { BIOTIC: 1 } : {} })] });
    const button = screen.getByRole("button", { name: /^Sarween Tools - / });
    expect(button).toHaveAttribute("data-status", status);
    expect(within(button).getByText(words)).toBeTruthy();
    // The accessible name says what the tile shows.
    expect(button.getAttribute("aria-label")).toBe(`Sarween Tools - ${words}`);
    expect(button.querySelector("svg")).toBeNull();
  });

  it("a locked tile with nothing missing says Locked, never Missing 0", () => {
    renderWith({ tree: [tile({ status: "locked", missing: {} })] });
    const button = screen.getByRole("button", { name: "Sarween Tools - Locked" });
    expect(within(button).getByText("Locked")).toBeTruthy();
    expect(button.textContent).not.toContain("Missing 0");
  });

  it("in a gain pick the tile says Can gain, and its name carries the fleet token price", () => {
    const gain = { mandatory: false, tokenPool: "fleet", tokens: 3, note: "" };
    renderWith({
      gain,
      tree: [
        tile({ id: "free", name: "Free Tech", status: "available" }),
        tile({ id: "priced", name: "Priced Tech", status: "available", tokenCost: 2 }),
      ],
    });
    expect(screen.getByRole("button", { name: "Free Tech - Can gain" })).toBeTruthy();
    const priced = screen.getByRole("button", { name: "Priced Tech - remove 2 fleet tokens" });
    expect(within(priced).getByText("-2 fleet")).toBeTruthy();
  });

  it("counts a two-specialty planet once, with its symbols named", () => {
    const tiamet = { kind: "planet", id: "tiamat", name: "Tiamat", usable: true };
    const lazar = { kind: "planet", id: "lazar", name: "Lazar", usable: false };
    renderWith({ symbol_sources: { CYBERNETIC: [tiamet, tiamet, lazar, lazar] } });
    const head = screen.getByRole("group", {
      name: /^Cybernetic: 2 symbols; 1 planet: Tiamat \(2 symbols\); 1 exhausted planet, not counted: Lazar \(2 symbols\)$/,
    });
    const symbols = head.querySelector(`.${techStyles.symbols}`) as HTMLElement;
    expect([...symbols.children].map((el) => el.getAttribute("data-kind"))).toEqual([
      "planet",
      "planet",
    ]);
  });

  it("without symbol_sources (older backend) the head shows the owned technologies", () => {
    renderWith({ owned_colors: { CYBERNETIC: 1 } });
    const head = screen.getByRole("group", {
      name: /^Cybernetic: 1 symbol; 1 technology: Sarween Tools$/,
    });
    expect(within(head).getByText("1 tech")).toBeTruthy();
    expect(head.textContent).not.toContain("No symbols");
  });

  it("the wire follows the total: lasting solid, a planet dashed, beyond unlit", () => {
    renderWith({ symbol_sources: { CYBERNETIC } });
    const head = screen.getByRole("group", { name: /^Cybernetic: / });
    const column = head.closest(`.${techStyles.column}`) as HTMLElement;
    const levels = [...column.querySelectorAll(`.${techStyles.level}`)];
    expect(levels.map((l) => l.getAttribute("data-lit"))).toEqual([
      "lasting",
      "planet",
      null,
      null,
    ]);
    const tags = [...column.querySelectorAll(`.${techStyles.levelTag}`)];
    expect(tags.map((t) => t.getAttribute("data-reached"))).toEqual([
      "lasting",
      "lasting",
      "planet",
      null,
    ]);
  });

  it("the column head is focusable, so its tip opens by keyboard too", () => {
    renderWith({ symbol_sources: { CYBERNETIC } });
    const head = screen.getByRole("group", { name: /^Cybernetic: / });
    expect(head.tabIndex).toBe(0);
  });

  it("the same effect sent twice renders twice without a duplicate key", () => {
    const errors: string[] = [];
    vi.spyOn(console, "error").mockImplementation((...args: unknown[]) => {
      errors.push(args.map(String).join(" "));
    });
    const omar = { kind: "effect", id: "yincommander", name: "Brother Omar" };
    renderWith({
      tree: [
        tile({
          id: "td",
          name: "Transit Diodes",
          status: "available",
          prerequisites: ["CYBERNETIC", "CYBERNETIC"],
        }),
      ],
      symbol_sources: { CYBERNETIC: [omar, omar] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Transit Diodes - Can research" }));
    const detail = screen.getByRole("region", { name: "Selected technology" });
    expect(within(detail).getAllByText("1 via Brother Omar")).toHaveLength(2);
    expect(errors.filter((e) => e.includes("same key"))).toEqual([]);
  });
});
