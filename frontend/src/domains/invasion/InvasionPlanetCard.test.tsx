import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InvasionPlanetCard, type PlanetActions } from "./InvasionPlanetCard";
import type { InvasionPlanet, InvasionView } from "./useInvasion";
import { StrikeLayer } from "./InvasionFx";
import { getPlanetData } from "@/entities/lookup/planets";
import { getPlanetTileArt } from "@/entities/lookup/planetTileArt";

// Hooks the card and its `invasionUi` helpers read: a local (non-network) game at the
// Sol seat, so every hit decision is "mine" and the player lookups resolve by faction.
vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { speaker: null } }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    planetIdToPlanetTile: {},
    tiles: {},
    playerData: [
      { faction: "sol", color: "red" },
      { faction: "letnev", color: "blue" },
    ],
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: false } }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({ faction: "sol", color: "red" }),
}));
vi.mock("@/domains/dice/HoldRollButton", () => ({
  HoldRollButton: ({
    children,
    disabled,
  }: {
    children?: React.ReactNode;
    disabled?: boolean;
  }) => (
    <button type="button" disabled={disabled}>
      {children}
    </button>
  ),
}));
vi.mock("@/domains/dice/diceStage", () => ({
  soloHold: () => () => undefined,
  useDiceStage: () => ({ throwDice: () => ({ pauseMs: 0 }) }),
}));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({
  CircularFactionIcon: () => null,
}));

const unit = (
  baseType: string,
  asyncId: string,
  name: string,
  count: number,
  extra: Partial<InvasionPlanet["forces"][string][number]> = {},
) => ({
  baseType,
  asyncId,
  name,
  count,
  damaged: 0,
  sustain: false,
  baseHitsOn: 8,
  ...extra,
});

// T-0498 S2 sweep state: 19 defenders on the planet (17 infantry + 2 mech) while
// Space Cannon Defense is open - the Fire / Don't fire buttons must stay reachable.
const info: InvasionPlanet = {
  planet: "faunus",
  owner: "letnev",
  shielded: false,
  hasShield: false,
  hasSpaceCannon: true,
  forces: {
    letnev: [
      unit("infantry", "gf", "Infantry", 17, { damaged: 2 }),
      unit("mech", "mf", "Mech", 2, { sustain: true, baseHitsOn: 6 }),
    ],
    sol: [unit("infantry", "gf", "Infantry", 3)],
  },
  structures: {
    letnev: [unit("pds", "pds", "PDS", 1, { baseHitsOn: 6 })],
  },
  committed: { infantry: 3 },
  contested: true,
  bombardable: true,
};

const view: InvasionView = {
  custodians: null,
  active: true,
  simple: false,
  source: "",
  phase: "SPACE_CANNON_DEFENSE",
  position: "000",
  attacker: "sol",
  cargo: [],
  planets: [info],
  bombard: {
    plasmaDice: 0,
    groups: [],
    targets: ["faunus"],
    done: true,
    pending: [],
  },
  defense: [
    {
      planet: "faunus",
      shooters: [
        {
          baseType: "pds",
          asyncId: "pds",
          name: "PDS",
          owner: "letnev",
          count: 1,
          hitsOn: 6,
          dicePerUnit: 1,
          key: "pds-faunus",
          plasmaDice: 0,
        },
      ],
      extraDice: [],
      status: "open",
      hits: 0,
      required: 0,
    },
  ],
  combatPlanets: [],
  inCombat: false,
  results: [],
  log: [],
  combatResults: {},
};

const actions: PlanetActions = {
  busy: false,
  stage: {},
  bombardPlan: {},
  bombardTargets: {},
  onPickTarget: vi.fn(),
  onBump: vi.fn(),
  onLandAll: vi.fn(),
  onPickPlanet: vi.fn(),
  onFight: vi.fn(),
  onDeclare: vi.fn(),
  onDefenseFire: vi.fn(),
  onDefensePass: vi.fn(),
  dragging: false,
  onDrag: vi.fn(),
  bombardEditable: false,
  onBombardMove: vi.fn(),
  onAssignBombard: vi.fn(),
  onAssignDefense: vi.fn(),
  rollBatch: { from: 0, ms: 0 },
};

describe("InvasionPlanetCard with 19 defenders (T-0498 S2)", () => {
  it("groups identical defenders into count chips instead of one token per unit", () => {
    render(<InvasionPlanetCard view={view} info={info} actions={actions} />);

    const defenders = screen.getByRole("region", { name: "Defending forces" });
    // 17 infantry + 2 mechs read as two grouped rows, not nineteen tokens.
    expect(within(defenders).getAllByRole("listitem")).toHaveLength(2);
    expect(
      within(defenders).getByRole("listitem", { name: /17 Infantry, 2 damaged/ }),
    ).toBeTruthy();
    expect(within(defenders).getByText("17×")).toBeTruthy();
    expect(within(defenders).getByText("2×")).toBeTruthy();

    const landed = screen.getByRole("region", { name: "Landed forces" });
    expect(within(landed).getAllByRole("listitem")).toHaveLength(1);
    expect(within(landed).getByText("3×")).toBeTruthy();
  });

  it("keeps the Space Cannon Defense buttons in the document and enabled", () => {
    render(<InvasionPlanetCard view={view} info={info} actions={actions} />);

    const fire = screen.getByRole("button", { name: /^Fire$/ });
    const dontFire = screen.getByRole("button", { name: /Don't fire/ });
    expect(fire).toBeInTheDocument();
    expect(fire).toHaveProperty("disabled", false);
    expect(dontFire).toBeInTheDocument();
    expect(dontFire).toHaveProperty("disabled", false);
  });
});

describe("InvasionPlanetCard on a planet that is not a sphere (T-0919)", () => {
  const roll = {
    ...view,
    phase: "BOMBARDMENT",
    log: [],
  } as InvasionView;
  const rock = (id: string) => ({ ...info, planet: id, hasShield: true, shielded: true });
  const clipped = (root: HTMLElement) =>
    [...root.querySelectorAll<HTMLElement>("div")].filter((d) => d.style.clipPath);

  it.each(["lisisii", "neutera"])("cuts %s and keeps the shield dome round", (id) => {
    const { container } = render(
      <InvasionPlanetCard view={roll} info={rock(id)} actions={actions} />,
    );
    // The picture and its light; the dome is outside both and has no cut of its own.
    expect(clipped(container)).toHaveLength(2);
    const dome = container.querySelector<HTMLElement>('[data-state="up"]')!;
    expect(dome.style.clipPath).toBe("");
    expect(clipped(container).some((layer) => layer.contains(dome))).toBe(false);
  });

  it("leaves a round planet without a cut", () => {
    const { container } = render(
      <InvasionPlanetCard view={roll} info={rock("faunus")} actions={actions} />,
    );
    expect(clipped(container)).toHaveLength(0);
  });

  it("cuts the hits to the shape", () => {
    const strike = (entryId: number) => (
      <StrikeLayer
        entry={{ passed: false, rolls: [{ baseType: "dreadnought", count: 1, hitsOn: 5, dice: [9] }] } as never}
        entryId={entryId}
        startMs={0}
        from="orbit"
        shipCount={1}
        globeR={80}
        art={getPlanetTileArt(getPlanetData("lisisii")!)}
      />
    );
    const { container, rerender } = render(strike(0));
    rerender(strike(1));
    expect(clipped(container)).toHaveLength(1);
  });
});

/**
 * The layout half of T-0498 cannot be seen in jsdom (no layout engine), so the CSS
 * contract is asserted on the stylesheet text, like `unitDeath.test.ts` does:
 * F - the hint carries a dark scrim; S2 - the force lists scroll inside the card
 * (a small `min-height` floor + `overflow-y: auto`) while the footer never shrinks.
 */
describe("InvasionOverlay.module.css layout contract (T-0498)", () => {
  const css = readFileSync(resolve(__dirname, "InvasionOverlay.module.css"), "utf8");
  const block = (selector: string) =>
    css.match(new RegExp(`\\${selector}\\s*\\{([^}]*)\\}`))?.[1] ?? "";

  it("F: the hint has a scrim background and the brightest ink over the planet art", () => {
    const hint = block(".hint");
    expect(hint).toMatch(/background:\s*var\(--ds-ground\)/);
    expect(hint).toMatch(/color:\s*var\(--ds-ink-hi\)/);
  });

  it("keeps the orbit, paired forces and controls on the same tracks during landing", () => {
    expect(block(".orbitFrame")).toContain("grid-row: 2");
    expect(block(".orbitFrame")).toContain("container-type: size");
    expect(block(".sides")).toContain("grid-row: 3");
    expect(block(".foot")).toContain("grid-row: 4");
    expect(css).not.toContain("[data-landing-panel] .stage");
    // T-0877: the top clearance is the shared scene-shell rule (battle, invasion, production),
    // and the frame reaches the lower edge instead of ending above the hand.
    const shell = readFileSync(resolve(__dirname, "../../ds/FullscreenWindow.module.css"), "utf8");
    expect(shell).toContain("max(var(--map-viewport-top, 0px), var(--banner-slot-h, 0px))");
    expect(shell).toMatch(/\[data-keeps-hand\]\) \{[^}]*inset: max\(var\(--map-viewport-top[^}]*\) 0 0;/);
    expect(block(".overlay")).not.toContain("--hand-dock-clear");
  });

  it("S2: reserves the full picker and action height even with just one defender", () => {
    const single = { ...info, forces: { ...info.forces, letnev: [unit("infantry", "gf", "Infantry", 1)] } };
    const defense = [{ ...view.defense[0], extraDice: [{ key: "plasma", name: "Plasma Scoring", dice: 1 }] }];
    render(<InvasionPlanetCard view={{ ...view, defense, planets: [single] }} info={single} actions={actions} />);
    const picker = screen.getByRole("radiogroup", { name: /Plasma Scoring/ });
    const footer = picker.closest("[data-defense-open]");
    expect(footer).toContainElement(screen.getByRole("button", { name: "Fire" }));
    expect(footer).toContainElement(screen.getByRole("button", { name: "Don't fire" }));
    // Both the stacked and side-by-side grids must give the live decision its intrinsic height.
    expect(css).toMatch(/\.planet:has\(> \.foot\[data-defense-open\]\)\s*\{[^}]*--defense-height: max-content;/);
    expect(block(".planet")).toContain("var(--defense-height, 92px)");
    expect(css.split("@container (height < 470px)")[1]).toMatch(
      /\.planet\s*\{[^}]*grid-template-rows:[^;]*minmax\(0, 1fr\) var\(--defense-height, 80px\);/,
    );
  });

  it("S2: the force sides shrink and scroll, the footer never does", () => {
    // A small floor (heading + first chip row), not the content minimum: the sides must
    // be able to shrink below a full garrison's height and scroll, never pushing `.foot` out.
    const floor = Number(block(".sides").match(/min-height:\s*(\d+)px/)?.[1]);
    expect(floor).toBeGreaterThan(0);
    expect(floor).toBeLessThanOrEqual(120);
    expect(block(".sides")).toMatch(/overflow-y:\s*auto/);
    expect(block(".foot")).toMatch(/flex:\s*none/);
  });
});
