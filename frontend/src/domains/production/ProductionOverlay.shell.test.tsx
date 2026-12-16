import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import shellStyles from "@/ds/FullscreenWindow.module.css";
import { useAppStore } from "@/state/appStore";
import type { ProductionBody } from "./useProduction";
import styles from "./ProductionOverlay.module.css";

/*
 * T-0565 (SHELL_REVIEW SC-12..16, AG-26): the production window sits on the shared scene shell,
 * its columns hug their content, a column taller than the free area scrolls in its own box with a
 * "More below" strip UNDER that box (never over a unit card or a planet tile), and planet tiles
 * never shrink below their readable width.
 */

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { productionGrant: null, tacticalStep: "PRODUCTION" } }),
}));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ produce: vi.fn(), tacticalNextStep: vi.fn() }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ tiles: {}, playerData: [] }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({ useCanActAs: () => () => true }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", colorAlias: "blue", rgb: "0 0 255" }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({ FleetPoolWarning: () => null }));
vi.mock("@/domains/offers/CommoditiesSwitch", () => ({ CommoditiesSwitch: () => null }));
vi.mock("@/shared/ui/AutoButton/AutoButton", () => ({ AutoButton: () => null }));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/domains/player/components/PlanetCard", () => ({
  PlanetCard: ({ planetId }: { planetId: string }) => <span>{`tile ${planetId}`}</span>,
}));
vi.mock("./TradeConvoysPrompt", () => ({ TradeConvoysPrompt: () => null }));
vi.mock("./IntegratedEconomy", () => ({ IntegratedEconomySection: () => null }));

const unit = (baseType: string, name: string) => ({
  baseType,
  asyncId: baseType,
  name,
  cost: 2,
  unitsPerCost: 1,
  placement: "space",
  onBoard: 0,
  reinforcements: 4,
});

vi.mock("./useProduction", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./useProduction")>();
  return {
    ...actual,
    useProductionView: () => ({
      data: {
        active: true,
        grant: null,
        position: "000",
        playerId: "p1",
        faction: null,
        limit: 3,
        used: 0,
        remaining: 3,
        usedByType: {},
        blockaded: false,
        producers: [],
        groundZones: [],
        planets: [
          {
            planet: "jord",
            name: "Jord",
            resources: 4,
            influence: 2,
            payValue: 4,
            exhausted: false,
            inActiveSystem: true,
          },
        ],
        tradeGoods: 0,
        units: [unit("carrier", "Carrier"), unit("cruiser", "Cruiser")],
      } as unknown as ProductionBody,
    }),
    skipProductionGrant: vi.fn(),
  };
});

const { ProductionOverlay } = await import("./ProductionOverlay");

const css = readFileSync(resolve(__dirname, "ProductionOverlay.module.css"), "utf-8").replace(
  /\/\*[\s\S]*?\*\//g,
  "",
);
/** The declarations of one rule (first match), comments stripped. */
function block(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return css.match(new RegExp(`(?:^|\\n)${escaped}\\s*\\{([^}]*)\\}`))?.[1] ?? "";
}

beforeEach(() => {
  useAppStore.setState({ productionHidden: false });
});
afterEach(() => {
  vi.restoreAllMocks();
});

describe("Production on the scene shell (T-0565)", () => {
  it("uses the shared shell with one panel child and the shell's cue anchor last", async () => {
    render(<ProductionOverlay />);
    const dialog = await screen.findByRole("dialog", { name: /Production in/ });
    expect(dialog.className.split(" ")).toContain(shellStyles.sceneShell);
    expect(dialog.className.split(" ")).toContain(styles.overlay);
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    // One panel (the audit measures it) plus the zero-tall cue anchor - no backdrop sibling.
    expect(dialog.children).toHaveLength(2);
    expect(dialog.firstElementChild?.className).toBe(styles.window);
    expect(dialog.lastElementChild?.className).toBe(shellStyles.sceneCue);
    // Layout belongs to the shell: the skin sets no position / padding / overflow of its own.
    expect(block(".overlay")).not.toMatch(/position|padding|overflow|inset/);
  });

  it("clears the top bar / reaction banner and the collapsed Decisions bar", () => {
    const rule = block(".overlay[data-fullscreen-overlay]");
    expect(rule).toMatch(/padding-top:\s*max\(/);
    expect(rule).toMatch(/var\(--banner-slot-h, 0px\) \+ 46px/);
  });

  it("sizes the columns to their content: capped side columns, panels hug their content", () => {
    expect(block(".grid")).toMatch(
      /grid-template-columns:\s*minmax\(240px, 320px\) minmax\(0, 1fr\) minmax\(280px, 360px\)/,
    );
    const panel = block(".panel");
    expect(panel).toMatch(/align-self:\s*start/);
    expect(panel).toMatch(/max-height:\s*100%/);
    // The frame never scrolls or clips by itself: only its inner box scrolls.
    expect(panel).not.toMatch(/overflow/);
  });

  it("shows a More below strip under an overflowing column, never over its content", async () => {
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockReturnValue(1000);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    render(<ProductionOverlay />);
    for (const name of ["Units", "Funds", "Production capacity"]) {
      const region = await screen.findByRole("region", { name });
      const cue = await within(region).findByRole("button", { name: "More below" });
      const scroller = region.querySelector(`.${styles.panelScroll}`) as HTMLElement;
      expect(scroller.contains(cue)).toBe(false);
      expect(cue.closest(`.${styles.cueStrip}`)?.previousElementSibling).toBe(scroller);
    }
  });

  it("drops the strip when the column fits", async () => {
    render(<ProductionOverlay />);
    const units = await screen.findByRole("region", { name: "Units" });
    expect(within(units).queryByRole("button", { name: "More below" })).toBeNull();
    expect(units.querySelector(`.${styles.cueStrip}`)).toBeNull();
  });

  it("drops the strip once the column is scrolled to its end (attempt 2)", async () => {
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockReturnValue(1000);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    vi.spyOn(proto, "scrollTop", "get").mockReturnValue(800);
    render(<ProductionOverlay />);
    const units = await screen.findByRole("region", { name: "Units" });
    expect(units.querySelector(`.${styles.cueStrip}`)).toBeNull();
    // Only the inner box scrolls (the frame has no overflow of its own, see above).
    expect(block(".panelScroll")).toMatch(/overflow-y:\s*auto/);
  });

  it("puts the stepper beside the unit figures, the name row across the card (attempt 2)", async () => {
    render(<ProductionOverlay />);
    const units = await screen.findByRole("region", { name: "Units" });
    const plus = within(units).getByRole("button", { name: "More Carrier" });
    const stepper = plus.parentElement as HTMLElement;
    const card = stepper.parentElement as HTMLElement;
    expect(card.className).toBe(styles.unitCard);
    // Name row is its own grid item (not inside the figures), the figures sit right before the stepper.
    expect(within(card).getByText("Carrier").closest(`.${styles.unitInfo}`)).toBeNull();
    expect(stepper.previousElementSibling?.className).toBe(styles.unitInfo);
    const areas = block(".unitCard").match(/grid-template-areas:([^;]*);/)?.[1] ?? "";
    expect(areas.replace(/\s+/g, " ").trim()).toBe('"sprite name name" "sprite info step" "why why why"');
    // The reason line keeps a full-width row of its own.
    expect(block(".why")).toMatch(/grid-area:\s*why/);
  });

  it("keeps planet tiles at their readable width (they wrap, never shrink)", async () => {
    render(<ProductionOverlay />);
    const funds = await screen.findByRole("region", { name: "Funds" });
    const slot = within(funds).getByText("tile jord").parentElement as HTMLElement;
    expect(slot.className).toBe(styles.planetSlot);
    expect(block(".planetSlot")).toMatch(/flex:\s*none/);
    expect(block(".planets")).toMatch(/flex-wrap:\s*wrap/);
    // The slot's floor is PlanetCard's own rack width - one number in both files.
    const tileCss = readFileSync(
      resolve(__dirname, "../player/components/PlanetCard/PlanetCard.module.css"),
      "utf-8",
    );
    const tileMin = tileCss.match(/\.mainStack\s*\{[^}]*min-width:\s*(\d+)px/)?.[1];
    expect(tileMin).toBeDefined();
    expect(block(".planetSlot")).toMatch(new RegExp(`min-width:\\s*${tileMin}px`));
  });

  it("centres, covers and never tiles every backdrop layer (attempt 2)", () => {
    const before = block(".overlay::before");
    expect(before).toMatch(/background-image:[^;]*var\(--prod-backdrop/);
    // Single-value longhands repeat for every layer; the shorthand would bind to the last only.
    expect(before).toMatch(/background-position:\s*center;/);
    expect(before).toMatch(/background-size:\s*cover;/);
    expect(before).toMatch(/background-repeat:\s*no-repeat;/);
    expect(before).not.toMatch(/(^|[^-])background:/);
  });

  it("reads the instruction line in the ds text token on a dark plate", () => {
    const hint = block(".hint");
    expect(hint).toMatch(/color:\s*var\(--ds-ink\)/);
    expect(hint).toMatch(/background:/);
  });
});
