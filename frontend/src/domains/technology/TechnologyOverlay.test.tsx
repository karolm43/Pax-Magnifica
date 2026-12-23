import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getTechData } from "@/entities/lookup/tech";
import { TechnologyOverlay } from "./TechnologyOverlay";
import techStyles from "./TechnologyOverlay.module.css";
import { toResearchOptions, type TechRow } from "./techModel";

/**
 * T-0438 (docs/audit/2026-12-09/WINDOWS_REVIEW.md item 11): a technology tile shows its whole
 * name on up to two lines (the tile grows in height, not width) instead of one line cut with
 * "..."; the full name is the tile's accessible name.
 */

const css = readFileSync(resolve(__dirname, "TechnologyOverlay.module.css"), "utf8");
const block = (selector: string) =>
  new RegExp(`\\n${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";

const scenes: HTMLElement[] = [];
afterEach(() => {
  scenes.splice(0).forEach((el) => el.remove());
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
      playerRgb="0 0 0"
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
  it("clears the top bar / reaction banner through its own padding-top on the shell (attempt 2)", () => {
    renderTech();
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    expect(dialog.className.split(" ")).toContain(techStyles.overlay);
    const rule = block(".overlay[data-fullscreen-overlay]");
    expect(rule).toMatch(/padding-top:\s*max\(/);
    expect(rule).toMatch(/var\(--map-viewport-top, 0px\) \+ var\(--hand-dock-clear, 54px\) - 24px/);
    expect(rule).toMatch(/var\(--banner-slot-h, 0px\) \+ 46px/);
  });

  it("keeps the outer scroll cue after the research panel when the dialog overflows", async () => {
    vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockImplementation(function (this: HTMLElement) {
      return this.getAttribute("role") === "dialog" ? 1000 : 200;
    });
    vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(200);
    renderTech();
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    expect(dialog).not.toHaveAttribute("aria-modal");
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    // One panel child (the audit measures it) plus the zero-tall cue anchor.
    expect(dialog.children).toHaveLength(2);
    const cue = await within(dialog).findByRole("button", { name: "More below" });
    expect(dialog.lastElementChild).toContainElement(cue);
    // The layer is the shell's default (--z-overlay-window): no literal z-index of our own.
    expect(block(".overlay")).not.toMatch(/z-index|position|padding|overflow/);
  });

  it("shows the More below cue inside the tree when it is taller than its pane", async () => {
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockReturnValue(1000);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    renderTech();
    const tree = screen.getByRole("region", { name: "Technology tree" });
    const cue = await within(tree).findByRole("button", { name: "More below" });
    // Attempt 2: the cue is a row of its own UNDER the scroll box, never laid over the tiles.
    const scroller = tree.querySelector(`.${techStyles.panelScroll}`) as HTMLElement;
    expect(scroller.contains(cue)).toBe(false);
    expect(cue.closest(`.${techStyles.cueStrip}`)?.previousElementSibling).toBe(scroller);
    // The tree frame never clips on its own: only its inner box scrolls.
    expect(block(".panel")).not.toMatch(/overflow/);
  });

  it("collapses the detail pane to a strip until a technology is picked", () => {
    const { name } = renderTech();
    const detail = screen.getByRole("region", { name: "Selected technology" });
    const grid = detail.parentElement as HTMLElement;
    expect(grid).toHaveAttribute("data-detail", "empty");
    expect(within(detail).getByText("Pick a technology in the tree.")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: `${name} - Can research` }));
    expect(grid).toHaveAttribute("data-detail", "open");
    expect(within(detail).getByRole("heading", { name })).toBeTruthy();
    expect(css).toMatch(/\.grid\[data-detail="empty"\]\s*\{[^}]*grid-template-columns:\s*minmax\(0, 1fr\) 200px/);
    // Selected state ("open"): no override, the base grid gives the full 2.2fr / 1fr detail column.
    expect(css).not.toMatch(/\.grid\[data-detail="open"\]/);
    expect(block(".grid")).toMatch(/grid-template-columns:\s*minmax\(0, 2\.2fr\) minmax\(330px, 1fr\)/);
  });
});

describe("TechnologyOverlay tile names (T-0438)", () => {
  it("names the tile by the full catalog name and wraps it to two lines", () => {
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
        playerRgb="0 0 0"
        playerName="Player"
        busy={false}
        onResearch={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: `${name} - Can research` })).toBeTruthy();

    const tileName = block(".tileName");
    expect(tileName).toMatch(/-webkit-line-clamp:\s*2/);
    expect(tileName).not.toMatch(/text-overflow|white-space:\s*nowrap/);
    // Width comes from the grid column; only the height may grow.
    expect(block(".tile")).toMatch(/min-height:\s*52px/);
    expect(block(".tile")).not.toMatch(/(^|[^-])height:\s*\d/);
  });
});
