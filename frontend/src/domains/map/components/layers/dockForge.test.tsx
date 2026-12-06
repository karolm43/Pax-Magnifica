import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameData } from "@/entities/game/types";
import type { EntityStack } from "@/entities/positioning";
import type { MapUnitTransition } from "@/entities/replay/types";
import { destroyerLookOf, dockLookOf, resolveFactionUnit } from "@/shared/ui/Unit/factionUnit";
import { battleScaleOf, engineLengthFactor } from "@/shared/ui/Unit/engines";
import { GameDataContext } from "@/state/GameContextProvider";
import { UnitStack } from "../UnitStack";
import { DockThrusters } from "../UnitStack/DockThrusters";
import { DockForge } from "./DockForge";
import { FORGE_LEAD_MS, forgeLookFor, planDockForges } from "@/entities/replay/dockForges";

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const forgeCss = readFileSync(resolve(__dirname, "DockForge.module.css"), "utf8");
const mapCss = readFileSync(resolve(__dirname, "../UnitStack.module.css"), "utf8");
const flightCss = readFileSync(resolve(__dirname, "../UnitStack/FlightEngines.module.css"), "utf8");

/**
 * T-0143 (rule U1, motion only): Floating Factory (Saar), Dimensional Tear (Cabal) and 4X41C
 * "Helios" (Bastion), I and II. Docks never fight, so the look is the production moment on the
 * map, the Floating Factory's thrusters in flight and a faint static II halo.
 */
const LOOKS = [
  { faction: "saar", look: "ffac" },
  { faction: "cabal", look: "tear" },
  { faction: "bastion", look: "helios" },
] as const;

describe("faction docks resolve I vs II", () => {
  it.each(LOOKS)("$faction: I without the upgrade, II with it", ({ faction, look }) => {
    const one = resolveFactionUnit("sd", faction, { unitsOwned: [`${faction}_spacedock`] });
    const two = resolveFactionUnit("sd", faction, { unitsOwned: [`${faction}_spacedock2`] });
    expect(dockLookOf(one)).toBe(`${look}:1`);
    expect(dockLookOf(two)).toBe(`${look}:2`);
    // Docks are never in the battle window: no size step.
    expect(battleScaleOf(two)).toBe(1);
  });

  it("only the Floating Factory has a drive, II longer", () => {
    const len = (f: string, id: string) => engineLengthFactor(resolveFactionUnit("sd", f, { unitsOwned: [id] }));
    expect(len("saar", "saar_spacedock2")).toBeGreaterThan(len("saar", "saar_spacedock"));
  });

  it("leaves plain docks and other faction units without a dock look", () => {
    expect(dockLookOf(resolveFactionUnit("sd", "letnev", { unitsOwned: ["spacedock"] }))).toBeNull();
    expect(dockLookOf(resolveFactionUnit("dd", "argent", { unitsOwned: ["argent_destroyer"] }))).toBeNull();
    expect(destroyerLookOf(resolveFactionUnit("sd", "saar", { unitsOwned: ["saar_spacedock"] }))).toBeNull();
  });
});

/** Game context + a query client with queries off (UnitStack reads the game state). */
function Board({ data, children }: { data: GameData; children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
  return (
    <QueryClientProvider client={client}>
      <GameDataContext.Provider value={data}>{children}</GameDataContext.Provider>
    </QueryClientProvider>
  );
}

const stack = (entityId: string, faction: string, x = 0, y = 0): EntityStack =>
  ({ entityId, entityType: "unit", count: 1, faction, x, y }) as EntityStack;

const added = (entityId: string, faction: string, delayMs: number, position = "101"): MapUnitTransition => ({
  kind: "added",
  stack: stack(entityId, faction, 500, 400),
  toX: 500,
  toY: 400,
  locationKey: [position, "space", faction, "unit", entityId].join("\u0000"),
  delayMs,
});

function board(faction: string, owned: string[], dockFaction = faction) {
  return {
    playerData: [{ faction, color: "red", unitsOwned: owned }],
    tiles: {
      "101": { properties: { x: 400, y: 300 }, entityPlacements: [stack("sd", dockFaction, 60, 80)] },
    },
  } as unknown as GameData;
}

describe("production moment planning", () => {
  it.each(LOOKS)("$faction: one forge on the dock, from the first produced unit", ({ faction, look }) => {
    const transitions = [added("ca", faction, 900), added("ff", faction, 760)];
    const forges = planDockForges(transitions, board(faction, [`${faction}_spacedock2`]));
    expect(forges).toHaveLength(1);
    expect(forges[0]).toMatchObject({ look: `${look}:2`, faction, delayMs: 760, x: 460, y: 380 });
    expect(forgeLookFor(transitions[0], forges)).toBe(`${look}:2`);
  });

  it("plays nothing for a plain dock, another faction's dock, a new dock or a move", () => {
    expect(planDockForges([added("ca", "letnev", 0)], board("letnev", ["spacedock"]))).toEqual([]);
    expect(planDockForges([added("ca", "saar", 0)], board("saar", ["saar_spacedock"], "letnev"))).toEqual([]);
    expect(planDockForges([added("ca", "saar", 0, "202")], board("saar", ["saar_spacedock"]))).toEqual([]);
    expect(
      planDockForges([added("sd", "saar", 0), added("ff", "saar", 0)], board("saar", ["saar_spacedock"])),
    ).toEqual([]);
    const moved = { ...added("ca", "saar", 0), kind: "moved" as const };
    expect(planDockForges([moved], board("saar", ["saar_spacedock"]))).toEqual([]);
    expect(forgeLookFor(moved, [])).toBeNull();
  });

  it("marks only produced unit stacks, never a token or attachment that appears there", () => {
    const transitions = [added("ca", "saar", 100)];
    const forges = planDockForges(transitions, board("saar", ["saar_spacedock"]));
    expect(forges).toHaveLength(1);
    const residual = { ...added("ca", "saar", 100), residualAsset: true };
    const token = { ...added("ca", "saar", 100), stack: { ...stack("ca", "saar", 500, 400), entityType: "token" } as EntityStack };
    expect(forgeLookFor(transitions[0], forges)).toBe("ffac:1");
    expect(forgeLookFor(residual, forges)).toBeNull();
    expect(forgeLookFor(token, forges)).toBeNull();
  });
});

describe("production moment drawing", () => {
  const draw = (look: string) =>
    render(
      <DockForge forge={{ key: "k", faction: "saar", look: look as never, x: 10, y: 20, delayMs: 1000 }} />,
    ).container.querySelector("[data-dock-forge]") as HTMLElement;

  it("tags the look, starts just before the units appear, and II draws more", () => {
    for (const look of ["ffac", "tear", "helios"]) {
      const one = draw(`${look}:1`);
      const two = draw(`${look}:2`);
      expect(one.getAttribute("data-dock")).toBe(`${look}:1`);
      expect(one.style.getPropertyValue("--forge-delay")).toBe(`${1000 - FORGE_LEAD_MS}ms`);
      expect(two.children.length).toBeGreaterThan(one.children.length);
    }
  });

  it("the produced stack carries the dock look only as an added transition", () => {
    const data = board("cabal", ["cabal_spacedock", "cruiser"]);
    const c = render(
      <Board data={data}>
        <UnitStack stack={stack("ca", "cabal", 500, 400)} stackKey="a" colorAlias="red" mapTransition={added("ca", "cabal", 0)} dockForge="tear:1" />
        <UnitStack stack={stack("ca", "cabal", 500, 400)} stackKey="b" colorAlias="red" dockForge="tear:1" />
      </Board>,
    ).container;
    expect(c.querySelectorAll('[data-dock-forge="tear:1"]')).toHaveLength(1);
  });
});

describe("Floating Factory flight", () => {
  // jsdom has no Web Animations: a no-op animation for the flight hook.
  beforeEach(() => {
    const noop = () => {};
    const fake = () =>
      new Proxy({ finished: Promise.resolve(), playState: "finished" } as Record<string, unknown>, {
        get: (target, key) => (key in target ? target[key as string] : noop),
        set: () => true,
      });
    Object.defineProperty(HTMLElement.prototype, "animate", { value: vi.fn(fake), configurable: true, writable: true });
  });
  afterEach(() => {
    delete (HTMLElement.prototype as Partial<HTMLElement>).animate;
  });

  const flying = (faction: string, owned: string) => {
    const data = board(faction, [owned]);
    const move: MapUnitTransition = { ...added("sd", faction, 0), kind: "moved", toX: 700, toY: 400 };
    return render(
      <Board data={data}>
        <UnitStack stack={stack("sd", faction, 500, 400)} stackKey="m" colorAlias="red" mapTransition={move} />
      </Board>,
    ).container;
  };

  it("lights its thrusters trailing the course, II with more burners and a gravel wake", () => {
    const one = flying("saar", "saar_spacedock");
    const two = flying("saar", "saar_spacedock2");
    const group = one.querySelector('[data-dock="ffac:1"]') as HTMLElement;
    expect(group).not.toBeNull();
    // Flying east: the burners trail west.
    expect(group.style.getPropertyValue("--trail")).toBe("180deg");
    expect(one.querySelectorAll("[data-dock-nozzle]")).toHaveLength(2);
    expect(two.querySelectorAll("[data-dock-nozzle]")).toHaveLength(5);
    expect(one.querySelector("[data-dock-gravel]")).toBeNull();
    expect(two.querySelector("[data-dock-gravel]")).not.toBeNull();
  });

  it("no other dock gets thrusters", () => {
    expect(flying("letnev", "spacedock").querySelector("[data-dock-nozzle]")).toBeNull();
    const tear = render(
      <DockThrusters colorAlias="red" x={0} y={0} zIndex={1} courseDeg={0} factionUnit={resolveFactionUnit("sd", "cabal", { unitsOwned: ["cabal_spacedock2"] })} />,
    ).container;
    expect(tear.querySelector("[data-dock]")).toBeNull();
  });
});

describe("faction dock CSS", () => {
  it("has a forge, a produced-unit pop and a II halo per look, and the thruster look", () => {
    for (const look of ["ffac", "tear", "helios"]) {
      expect(mapCss).toContain(`.mapTransitionAdded[data-dock-forge^="${look}"]`);
      expect(forgeCss).toContain(`[data-dock="${look}:2"]`);
    }
    for (const id of ["saar", "cabal", "bastion"]) {
      expect(mapCss).toContain(`[data-faction-unit="${id}_spacedock:2"]`);
      expect(mapCss).not.toContain(`[data-faction-unit="${id}_spacedock:1"]`);
    }
    expect(flightCss).toContain('.dockEngines[data-dock="ffac:2"] .flame');
  });

  it("lets each part keep its own staggered delay (the shared part rule has no specificity)", () => {
    expect(forgeCss).toContain(":where(.forge > span)");
    expect(forgeCss).not.toMatch(/^\.forge > span/m);
    for (const part of ["weld", "debris", "rail"]) {
      const rule = forgeCss.split(`\n.${part} {`)[1]?.split("}")[0] ?? "";
      expect(rule).toMatch(/animation-delay: calc\(var\(--forge-delay, 0ms\) \+ [^;]*var\(--k\)/);
    }
  });

  it("stops the new motion under reduced motion", () => {
    const forgeBlock = forgeCss.split("@media (prefers-reduced-motion: reduce)")[1];
    expect(forgeBlock).toMatch(/\.forge \{\s*display: none;/);
    // Produced units: the whole replay transition is hidden; thrusters ride the `.engines` group.
    expect(mapCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.mapTransition \{\s*animation: none;\s*display: none;/);
    expect(flightCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.engines,/);
    const thrusters = render(
      <DockThrusters colorAlias="red" x={0} y={0} zIndex={1} courseDeg={0} factionUnit={resolveFactionUnit("sd", "saar", { unitsOwned: ["saar_spacedock"] })} />,
    ).container.querySelector("[data-dock]") as HTMLElement;
    expect(thrusters.className).toMatch(/engines/);
  });
});
