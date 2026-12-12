import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import {
  advancedCarrierLevel,
  crystalFighterLevel,
  exotriremeLevel,
  infantryLookOf,
  resolveFactionUnit,
} from "@/shared/ui/Unit/factionUnit";
import { battleScaleOf, engineLengthFactor } from "@/shared/ui/Unit/engines";
import { FlightEngines } from "@/domains/map/components/UnitStack/FlightEngines";
import { UnitStack } from "@/domains/map/components/UnitStack";
import type { EntityStack } from "@/entities/positioning";
import type { MapUnitTransition } from "@/entities/replay/types";
import { setVariantData } from "@/entities/lookup/variantData";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { VolleyLayer, carrierOrigin, fighterOrigin, shotKind } from "./BattleVolley";
import styles from "./BattleOverlay.module.css";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

/**
 * T-0146 (rule U1, motion only): Advanced Carrier I/II (Federation of Sol carrier) and Hybrid Crystal
 * Fighter I/II (Naalu Collective fighter).
 */

// The Absol/Miltymod carrier & fighter copies are not in the (official-only) frontend
// mirrors; in a mod game their entries arrive with `/variant-data`, as here (T-0405).
beforeEach(() => {
  setVariantData({
    variants: ["absol", "miltymod"],
    badges: {},
    entries: {
      units: {
        absol_sol_carrier2: {
          id: "absol_sol_carrier2", baseType: "carrier", asyncId: "cv", name: "Advanced Carrier II",
          source: "absol", faction: "sol", upgradesFromUnitId: "sol_carrier", requiredTechId: "absol_ac2",
        },
        miltymod_sol_carrier: {
          id: "miltymod_sol_carrier", baseType: "carrier", asyncId: "cv", name: "Advanced Carrier I",
          source: "miltymod", faction: "sol", upgradesToUnitId: "miltymod_sol_carrier2",
        },
        absol_naalu_fighter2: {
          id: "absol_naalu_fighter2", baseType: "fighter", asyncId: "ff", name: "Hybrid Crystal Fighter II",
          source: "absol", faction: "naalu", upgradesFromUnitId: "naalu_fighter", requiredTechId: "absol_hcf2",
        },
      },
    },
    decks: {},
  });
});
afterEach(() => setVariantData(null));

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const battleCss = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const mapCss = readFileSync(resolve(__dirname, "../map/components/UnitStack.module.css"), "utf8");
const flightCss = readFileSync(
  resolve(__dirname, "../map/components/UnitStack/FlightEngines.module.css"),
  "utf8",
);

type CssRule = { selectors: string[]; body: string };

const normalizeSelector = (selector: string) => selector.replace(/\s+/g, " ").trim();

/** Selectors of the battle-window parts these two looks animate (the volley layer is hidden whole). */
const LOOK_SELECTOR = /\.(?:cvFx|hcfFx)\b|\.ship\[data-(?:cv|hcf)\b/;

/** Every style rule, at-rules flattened (media/supports recursed, keyframes skipped). */
function cssRules(css: string): CssRule[] {
  const rules: CssRule[] = [];
  const source = css.replace(/\/\*[\s\S]*?\*\//g, "");
  let i = 0;
  while (i < source.length) {
    const open = source.indexOf("{", i);
    if (open === -1) break;
    const prelude = source.slice(i, open).trim();
    let depth = 1;
    let j = open + 1;
    while (j < source.length && depth > 0) {
      if (source[j] === "{") depth += 1;
      else if (source[j] === "}") depth -= 1;
      j += 1;
    }
    const body = source.slice(open + 1, j - 1);
    if (prelude.startsWith("@")) {
      if (/^@(media|supports)\b/.test(prelude)) rules.push(...cssRules(body));
    } else if (prelude.length > 0) {
      const selectors = prelude.split(",").map(normalizeSelector).filter(Boolean);
      if (selectors.length > 0) rules.push({ selectors, body });
    }
    i = j;
  }
  return rules;
}

/** The body of every `@media <atRule>` block, in source order. */
function mediaBlocks(css: string, atRule: string): string[] {
  const source = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const blocks: string[] = [];
  let i = 0;
  while ((i = source.indexOf(atRule, i)) !== -1) {
    const open = source.indexOf("{", i);
    let depth = 1;
    let j = open + 1;
    while (j < source.length && depth > 0) {
      if (source[j] === "{") depth += 1;
      else if (source[j] === "}") depth -= 1;
      j += 1;
    }
    blocks.push(source.slice(open + 1, j - 1));
    i = j;
  }
  return blocks;
}

function declarations(body: string): Array<[string, string]> {
  return body
    .split(";")
    .map((decl) => decl.trim())
    .filter(Boolean)
    .map((decl) => {
      const at = decl.indexOf(":");
      return [decl.slice(0, at).trim(), decl.slice(at + 1).trim()] as [string, string];
    });
}

/** True when the rule starts or tunes an animation; `animation: none` does not count. */
const animates = (body: string) =>
  declarations(body).some(([property, value]) => /^animation(-[\w-]+)?$/.test(property) && value !== "none");

const stopsMotion = (body: string) =>
  declarations(body).some(
    ([property, value]) => (property === "animation" || property === "animation-name") && value === "none",
  );

const lastReducedMotionBlock = () => {
  const blocks = mediaBlocks(battleCss, "@media (prefers-reduced-motion: reduce)");
  return blocks[blocks.length - 1] ?? "";
};

/** CSS specificity (a, b, c); `:not()` counts its argument, its own pseudo-class does not. */
function specificity(selector: string): [number, number, number] {
  let ids = 0;
  let classes = 0;
  let elements = 0;
  const expanded = selector.replace(/:not\(([^)]*)\)/g, (_match, inner: string) => {
    const [i, c, e] = specificity(inner);
    ids += i;
    classes += c;
    elements += e;
    return " ";
  });
  ids += (expanded.match(/#[\w-]+/g) ?? []).length;
  elements += (expanded.match(/::[\w-]+/g) ?? []).length;
  const noPseudoElements = expanded.replace(/::[\w-]+/g, "");
  classes += (noPseudoElements.match(/\.[\w-]+/g) ?? []).length;
  classes += (noPseudoElements.match(/\[[^\]]*\]/g) ?? []).length;
  classes += (noPseudoElements.match(/:(?!:)[\w-]+/g) ?? []).length;
  const bare = noPseudoElements
    .replace(/#[\w-]+/g, " ")
    .replace(/\.[\w-]+/g, " ")
    .replace(/\[[^\]]*\]/g, " ")
    .replace(/:(?!:)[\w-]+/g, " ");
  elements += (bare.match(/[a-zA-Z][\w-]*/g) ?? []).length;
  return [ids, classes, elements];
}

function atLeast(a: [number, number, number], b: [number, number, number]): boolean {
  for (let i = 0; i < 3; i += 1) {
    if (a[i] !== b[i]) return a[i] > b[i];
  }
  return true;
}

describe("resolution of the T-0146 units", () => {
  it("Advanced Carrier: I without ac2, II with it (also the mod copies); II larger, longer drive", () => {
    const one = resolveFactionUnit("cv", "sol", { unitsOwned: ["sol_carrier"] });
    const two = resolveFactionUnit("cv", "sol", { unitsOwned: ["sol_carrier2"] });
    expect(advancedCarrierLevel(one)).toBe(1);
    expect(advancedCarrierLevel(two)).toBe(2);
    expect(advancedCarrierLevel(resolveFactionUnit("cv", "sol", { unitsOwned: ["absol_sol_carrier2"] }))).toBe(2);
    expect(advancedCarrierLevel(resolveFactionUnit("cv", "sol", { unitsOwned: ["miltymod_sol_carrier"] }))).toBe(1);
    // Without player data the faction's own carrier, version I.
    expect(advancedCarrierLevel(resolveFactionUnit("cv", "sol", undefined))).toBe(1);
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(one));
    expect(engineLengthFactor(two)).toBeGreaterThan(engineLengthFactor(one));
    expect(engineLengthFactor(one)).toBeGreaterThan(1);
  });

  it("Hybrid Crystal Fighter: I without hcf2, II with it; II a little larger", () => {
    const one = resolveFactionUnit("ff", "naalu", { unitsOwned: ["naalu_fighter"] });
    const two = resolveFactionUnit("ff", "naalu", { unitsOwned: ["naalu_fighter2"] });
    expect(crystalFighterLevel(one)).toBe(1);
    expect(crystalFighterLevel(two)).toBe(2);
    expect(crystalFighterLevel(resolveFactionUnit("ff", "naalu", { unitsOwned: ["absol_naalu_fighter2"] }))).toBe(2);
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(one));
    // Fighters have no engines: the drive factor stays 1.
    expect(engineLengthFactor(two)).toBe(1);
  });

  it("leaves plain units and the other Sol / Naalu units without these looks", () => {
    expect(advancedCarrierLevel(resolveFactionUnit("cv", "letnev", { unitsOwned: ["carrier"] }))).toBeNull();
    expect(crystalFighterLevel(resolveFactionUnit("ff", "letnev", { unitsOwned: ["fighter"] }))).toBeNull();
    expect(crystalFighterLevel(resolveFactionUnit("ff", "sol", { unitsOwned: ["fighter2"] }))).toBeNull();
    // Spec Ops (the other Sol U1 unit) is not the carrier, and the carrier is not Spec Ops.
    const specOps = resolveFactionUnit("gf", "sol", { unitsOwned: ["sol_infantry2"] });
    expect(advancedCarrierLevel(specOps)).toBeNull();
    expect(infantryLookOf(resolveFactionUnit("cv", "sol", { unitsOwned: ["sol_carrier2"] }))).toBeNull();
    expect(exotriremeLevel(resolveFactionUnit("cv", "sol", { unitsOwned: ["sol_carrier2"] }))).toBeNull();
  });
});

const bolt = (n: number, from: "left" | "right", baseType: string): Bolt => ({
  id: `v1-${from}-${n}`,
  from,
  hit: true,
  baseType,
  shot: n,
  delayMs: 100 + n * 50,
});

function drawVolley(attr: { cv?: string; hcf?: string }, base: { ship: string; async: string }) {
  const volley: Volley = {
    id: 1,
    phase: "COMBAT",
    bolts: [0, 1, 2, 3].map((n) => bolt(n, "right", base.ship)),
    rolls: { left: [], right: [] },
    diceMs: 0,
  };
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div data-ship-side="right" data-ship-base={base.ship} data-base={base.async} data-cv={attr.cv} data-hcf={attr.hcf}>
            <span className={styles.hull}>
              <span className={styles.shipSprite} />
            </span>
          </div>
          <div data-ship-side="left" data-ship-base="dreadnought" data-base="dn" />
        </div>
        {ready && <VolleyLayer volley={volley} fieldRef={ref} ground={false} flight={null} />}
      </div>
    );
  }
  return render(<Harness />).container;
}

const CV = { ship: "carrier", async: "cv" };
const FF = { ship: "fighter", async: "ff" };

describe("Advanced Carrier and Hybrid Crystal Fighter salvo", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    (Element.prototype as unknown as { animate: unknown }).animate = vi.fn(() => ({}) as Animation);
  });
  afterEach(() => {
    vi.restoreAllMocks();
    delete (Element.prototype as unknown as { animate?: unknown }).animate;
  });

  it("the Advanced Carrier fires an assault boat on every die - never the carrier missile; a plain carrier keeps it", () => {
    const cv = drawVolley({ cv: "1" }, CV);
    expect(cv.querySelectorAll('[data-kind="plasma"][data-cv="1"]:not([hidden])')).toHaveLength(4);
    expect(cv.querySelectorAll("[hidden]")).toHaveLength(0);
    // 4 beams + 4 muzzles + 4 impacts carry the look (the shooter excluded).
    expect(cv.querySelectorAll('[data-cv="1"]:not([data-ship-side])')).toHaveLength(12);
    const plain = drawVolley({}, CV);
    expect(plain.querySelector("[data-cv]:not([data-ship-side])")).toBeNull();
    // A plain carrier fires a missile on every die (its beam is hidden).
    expect(plain.querySelectorAll("[hidden]")).toHaveLength(4);
    expect(shotKind({ afb: false, sun: false, cv: "2" }, 0)).toBe("plasma");
  });

  it("Advanced Carrier II drops a pod from the bay on every second shot; I never", () => {
    const two = drawVolley({ cv: "2" }, CV);
    expect(two.querySelectorAll('[data-relay][data-cv="2"]')).toHaveLength(2);
    expect(two.querySelectorAll('[data-off-hull][data-cv="2"]')).toHaveLength(2);
    expect(two.querySelectorAll('[data-relay-hit][data-cv="2"]')).toHaveLength(2);
    expect(drawVolley({ cv: "1" }, CV).querySelector("[data-relay]")).toBeNull();
    // The pod leaves from BELOW the hull (screen down), a little ahead of it.
    const pod = carrierOrigin({ x: 0, y: 200 }, { x: 400, y: 200 }, 60, 1, "2");
    expect(pod.relay).toBe(true);
    expect(pod.y).toBeGreaterThan(200 + 40);
    expect(pod.x).toBeGreaterThan(0);
    expect(carrierOrigin({ x: 0, y: 200 }, { x: 400, y: 200 }, 60, 0, "2").relay).toBe(false);
    expect(carrierOrigin({ x: 0, y: 200 }, { x: 400, y: 200 }, 60, 1, "1").relay).toBe(false);
  });

  it("the Hybrid Crystal Fighter fires a crystal sliver; II fires out of a hard turn on every second shot", () => {
    const one = drawVolley({ hcf: "1" }, FF);
    expect(one.querySelectorAll('[data-hcf="1"]:not([data-ship-side])')).toHaveLength(12);
    expect(one.querySelector("[data-relay]")).toBeNull();
    const two = drawVolley({ hcf: "2" }, FF);
    expect(two.querySelectorAll('[data-relay][data-hcf="2"]')).toHaveLength(2);
    expect(two.querySelectorAll('[data-relay-hit][data-hcf="2"]')).toHaveLength(2);
    const plain = drawVolley({}, FF);
    expect(plain.querySelector("[data-hcf]:not([data-ship-side])")).toBeNull();
    // The hard turn: on the fighter's own flank, across the line to the target, on alternating
    // flanks (T-0169: never beside the target any more).
    const from = { x: 0, y: 300 };
    const to = { x: 400, y: 300 };
    const a = fighterOrigin(from, to, 30, 1, "2");
    const b = fighterOrigin(from, to, 30, 3, "2");
    expect(a.relay).toBe(true);
    expect(Math.hypot(a.x - from.x, a.y - from.y)).toBeLessThanOrEqual(15);
    expect(Math.abs(a.y - from.y)).toBeGreaterThan(0);
    expect(Math.sign(a.y - from.y)).toBe(-Math.sign(b.y - from.y));
    expect(fighterOrigin(from, to, 30, 1, "1").relay).toBe(false);
  });

  it("starts the II turn by the SHOOTER's size, however big the target is", () => {
    const from = { x: 0, y: 300 };
    const near = fighterOrigin(from, { x: 400, y: 300 }, 30, 1, "2");
    const far = fighterOrigin(from, { x: 1200, y: 300 }, 30, 1, "2");
    expect(near).toEqual(far);
  });
});

const row = (baseType: string, asyncId: string): BattleUnit =>
  ({
    baseType,
    asyncId,
    name: baseType,
    count: 1,
    damaged: 0,
    hitsOn: 8,
    baseHitsOn: 8,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: 1,
    expectedHits: 0.3,
    sustain: false,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function drawFleet(faction: string, unitsOwned: string[] | null, baseType: string, asyncId: string) {
  const unit = row(baseType, asyncId);
  const data = {
    playerData: unitsOwned ? [{ faction, color: "red", unitsOwned }] : [],
  } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "defender", units: [unit], unitCount: 1, totalDice: 1, expectedHits: 0.3, hp: 1 };
  const view: ShipView = {
    ship: { id: `${baseType}-0`, baseType, asyncId, name: baseType, damaged: false, canSustain: false, unit },
    dying: false,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  };
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side}
        views={[view]}
        align="right"
        name={faction}
        colorAlias="red"
        maxHp={1}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0146-${faction}-${unitsOwned?.join() ?? "none"}-${asyncId}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("T-0146 units in the battle window and on the map", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
    // jsdom has no Web Animations API and `.animate` is missing from the prototype (so `vi.spyOn`
    // cannot reach it): patch it for the block and drop it in `afterEach` - which also runs when an
    // assertion fails mid-test. A no-op animation is enough for the map flight hook.
    const noop = () => {};
    const inert = () =>
      new Proxy({ finished: Promise.resolve(), playState: "finished" } as Record<string, unknown>, {
        get: (target, key) => (key in target ? target[key as string] : noop),
        set: () => true,
      });
    Object.defineProperty(HTMLElement.prototype, "animate", {
      value: vi.fn(inert),
      configurable: true,
      writable: true,
    });
  });
  afterEach(() => {
    delete (HTMLElement.prototype as Partial<HTMLElement>).animate;
    vi.unstubAllGlobals();
  });

  it("each Advanced Carrier carries its level and size step; only II has the bay light", () => {
    for (const [owned, level, scale] of [["sol_carrier", "1", "1.05"], ["sol_carrier2", "2", "1.12"]] as const) {
      const c = drawFleet("sol", [owned], "carrier", "cv");
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-cv")).toBe(level);
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(scale);
      expect(c.querySelector('[data-cv-fx="2"]') !== null).toBe(level === "2");
    }
  });

  it("each Hybrid Crystal Fighter carries its level, its glow span and its size step", () => {
    for (const [owned, level, scale] of [["naalu_fighter", "1", "1.03"], ["naalu_fighter2", "2", "1.08"]] as const) {
      const c = drawFleet("naalu", [owned], "fighter", "ff");
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-hcf")).toBe(level);
      expect(c.querySelector(`[data-hcf-fx="${level}"]`)).not.toBeNull();
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(scale);
    }
  });

  it("plain carriers and fighters, and the Sol fighter, have none of it", () => {
    const cv = drawFleet("letnev", ["carrier"], "carrier", "cv");
    expect(cv.querySelector("[data-cv]")).toBeNull();
    expect(cv.querySelector("[data-cv-fx]")).toBeNull();
    const ff = drawFleet("letnev", ["fighter"], "fighter", "ff");
    expect(ff.querySelector("[data-hcf]")).toBeNull();
    expect(ff.querySelector("[data-hcf-fx]")).toBeNull();
    const solFighter = drawFleet("sol", ["sol_carrier2", "fighter"], "fighter", "ff");
    expect(solFighter.querySelector("[data-hcf]")).toBeNull();
    expect(solFighter.querySelector("[data-cv]")).toBeNull();
  });

  it("the flight engines carry the Advanced Carrier level and a launch accent only for it", () => {
    const fly = (f: string, owned: string) =>
      render(
        <FlightEngines unitType="cv" colorAlias="red" x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("cv", f, { unitsOwned: [owned] })} />,
      ).container;
    expect(fly("sol", "sol_carrier2").querySelector('[data-cv="2"] [data-sdn-ignite]')).not.toBeNull();
    expect(fly("sol", "sol_carrier").querySelector('[data-cv="1"]')).not.toBeNull();
    const plain = fly("letnev", "carrier");
    expect(plain.querySelector("[data-cv]")).toBeNull();
    expect(plain.querySelector("[data-sdn-ignite]")).toBeNull();
  });

  it("a crystal fighter group flying on its own draws its trail; plain fighters and riding cargo do not", () => {
    const fly = (faction: string, owned: string, cargo: boolean) => {
      const stack = { entityId: "ff", entityType: "unit", count: 3, faction, x: 100, y: 100 } as EntityStack;
      const transition: MapUnitTransition = {
        kind: "moved",
        stack,
        toX: 40,
        toY: 100,
        locationKey: "000|space",
        delayMs: 0,
        ...(cargo && {
          cargoRide: { boardX: 100, boardY: 100, landX: 40, landY: 100, packMs: 100, rideMs: 500, unpackMs: 100 },
        }),
      };
      const data = { playerData: [{ faction, color: "green", unitsOwned: [owned] }] } as unknown as GameData;
      // UnitStack reads the game state: a query client with queries off.
      const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
      return render(
        <QueryClientProvider client={client}>
          <GameDataContext.Provider value={data}>
            <UnitStack stack={stack} stackKey="ff" colorAlias="green" mapTransition={transition} />
          </GameDataContext.Provider>
        </QueryClientProvider>,
      ).container;
    };
    const two = fly("naalu", "naalu_fighter2", false);
    const trail = two.querySelector<HTMLElement>('[data-hcf-trail="2"]');
    expect(trail).not.toBeNull();
    // Flying west: the trail points east, behind the group.
    expect(trail?.style.getPropertyValue("--trail")).toBe("360deg");
    expect(two.querySelector('[data-faction-unit="naalu_fighter:2"]')).not.toBeNull();
    // Only the II may fly without a carrier ("may move without being transported"): the I keeps the
    // plain badge, no trail.
    expect(fly("naalu", "naalu_fighter", false).querySelector("[data-hcf-trail]")).toBeNull();
    expect(fly("letnev", "fighter", false).querySelector("[data-hcf-trail]")).toBeNull();
    expect(fly("naalu", "naalu_fighter2", true).querySelector("[data-hcf-trail]")).toBeNull();
  });
});

describe("T-0146 CSS", () => {
  it("has drives, shots, off-hull muzzles, entrances, auras, flight looks and map halos", () => {
    for (const sel of [
      ".ship[data-cv]:not([data-damaged]) .engine",
      ".formation:not([data-entered]) .ship[data-cv]:not([data-damaged]) .engine",
      ".cvFx",
      ".beam[data-cv] .beamCore",
      '.beam[data-cv="2"][data-off-hull]::before',
      ".muzzle[data-cv]",
      '.muzzle[data-relay][data-cv="2"]',
      ".impact[data-cv]",
      '.impact[data-cv="2"][data-relay-hit]',
      ".ship[data-hcf] .wake",
      ".formation:not([data-entered]) .hcfFx::before",
      '.hcfFx[data-hcf-fx="2"]::after',
      ".beam[data-hcf][data-strafe]:not([data-hit]) .beamCore",
      '.muzzle[data-relay][data-hcf="2"]',
      ".impact[data-hcf]",
      '.impact[data-hcf="2"][data-relay-hit]',
    ]) {
      expect(battleCss).toContain(sel);
    }
    expect(flightCss).toContain(".engines[data-cv] .flame");
    expect(flightCss).toContain(".engines[data-cv] .ignite");
    expect(mapCss).toContain('.stackWrapper[data-faction-unit="sol_carrier:2"]');
    expect(mapCss).toContain('.badgeContainer[data-faction-unit="naalu_fighter:2"]');
    expect(mapCss).not.toContain('[data-faction-unit="sol_carrier:1"]');
    expect(mapCss).not.toContain('[data-faction-unit="naalu_fighter:1"]');
    expect(mapCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.crystalTrail\s*\{\s*display: none;/);
  });

  it("keeps the fighter look cheap: no filter on any per-fighter battle rule", () => {
    const fighterRules = cssRules(battleCss).filter((rule) =>
      rule.selectors.some((s) => /\.hcfFx\b|\.ship\[data-hcf\b/.test(s)),
    );
    expect(fighterRules.length).toBeGreaterThanOrEqual(4);
    for (const rule of fighterRules) {
      expect(declarations(rule.body).map(([p]) => p)).not.toContain("filter");
    }
  });

  it("tone rule: idle loops are slow (several seconds per cycle)", () => {
    for (const [selector, min] of [
      [".cvFx", 6],
      ['.hcfFx[data-hcf-fx="2"]::after', 5],
    ] as const) {
      const rule = cssRules(battleCss).find((r) => r.selectors.includes(selector) && animates(r.body));
      const seconds = Number(/(\d+(?:\.\d+)?)s\b/.exec(rule?.body ?? "")?.[1] ?? 0);
      expect(seconds, selector).toBeGreaterThanOrEqual(min);
    }
  });

  it("stops every animated look selector under reduced motion (the effective cascade)", () => {
    const last = lastReducedMotionBlock();
    const stoppers = cssRules(last)
      .filter((rule) => stopsMotion(rule.body))
      .flatMap((rule) => rule.selectors);
    const animated = [
      ...new Set(
        cssRules(battleCss)
          .filter((rule) => animates(rule.body))
          .flatMap((rule) => rule.selectors)
          .filter((selector) => LOOK_SELECTOR.test(selector)),
      ),
    ];
    // Guards the guard: the scan sees the drives, the burn-down, the bay light, the glow and the aura.
    expect(animated.length).toBeGreaterThanOrEqual(6);
    for (const look of animated) {
      expect(stoppers, `${look} keeps playing under reduced motion`).toContain(look);
    }
    const hidden = cssRules(last)
      .filter((rule) => /display:\s*none/.test(rule.body))
      .flatMap((rule) => rule.selectors);
    expect(hidden).toContain(".hcfFx::before");
    // Shots live in the volley layer, which reduced motion hides as a whole.
    expect(battleCss).toMatch(/\.volleyLayer\s*\{\s*display: none;/);
  });

  it("stops the damaged engine sputter with a stop of equal specificity, later in the file", () => {
    const sputter = cssRules(battleCss).find(
      (rule) => rule.selectors.includes(".ship[data-damaged] .engine") && animates(rule.body),
    );
    expect(sputter).toBeDefined();
    const stop = cssRules(lastReducedMotionBlock()).find(
      (rule) => rule.selectors.includes(".ship[data-damaged] .engine") && stopsMotion(rule.body),
    );
    expect(stop, "a damaged ship keeps sputtering under reduced motion").toBeDefined();
    // The unit stops all exclude damaged hulls (`:not([data-damaged])`), so the sputter needs its own
    // stop: an equal-specificity rule that comes later in the file wins the cascade.
    for (const selector of stop!.selectors) {
      expect(
        atLeast(specificity(selector), specificity(".ship[data-damaged] .engine")),
        `${selector} is weaker than the sputter rule`,
      ).toBe(true);
    }
  });
});
