import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import {
  exotriremeLevel,
  protoWarSunLevel,
  resolveFactionUnit,
  superDreadnoughtLevel,
} from "@/shared/ui/Unit/factionUnit";
import { battleScaleOf, engineLengthFactor } from "@/shared/ui/Unit/engines";
import { FlightEngines } from "@/domains/map/components/UnitStack/FlightEngines";
import { setVariantData } from "@/entities/lookup/variantData";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { EXO_RAM, PROMINENCE, VolleyLayer, exoOrigin, protoOrigin, shotKind } from "./BattleVolley";
import styles from "./BattleOverlay.module.css";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

// The mod-copy units (Absol/Miltymod/Twilight's Fall/Ignis Aurora) are not in the
// (official-only) frontend mirrors; in a mod game their entries arrive with
// `/variant-data`, as here (T-0405).
beforeEach(() => {
  setVariantData({
    variants: ["absol", "miltymod", "twilights_fall", "ignis_aurora"],
    badges: {},
    entries: {
      units: {
        absol_sardakk_dreadnought2: {
          id: "absol_sardakk_dreadnought2", baseType: "dreadnought", asyncId: "dn", name: "Exotrireme II",
          source: "absol", faction: "sardakk", upgradesFromUnitId: "sardakk_dreadnought", requiredTechId: "absol_exo2",
        },
        miltymod_sardakk_dreadnought: {
          id: "miltymod_sardakk_dreadnought", baseType: "dreadnought", asyncId: "dn", name: "Exotrireme I",
          source: "miltymod", faction: "sardakk", upgradesToUnitId: "miltymod_sardakk_dreadnought2",
        },
        "tf-pws": {
          id: "tf-pws", baseType: "warsun", asyncId: "ws", name: "Prototype War Sun (TF)",
          source: "twilights_fall", faction: "muaat",
        },
        absol_muaat_warsun2: {
          id: "absol_muaat_warsun2", baseType: "warsun", asyncId: "ws", name: "Prototype War Sun II",
          source: "absol", faction: "muaat", upgradesFromUnitId: "muaat_warsun", requiredTechId: "absol_pws2",
        },
        baldrick_muaat_warsun: {
          id: "baldrick_muaat_warsun", baseType: "warsun", asyncId: "ws", name: "War Sun",
          source: "ignis_aurora", upgradesFromUnitId: "muaat_warsun", requiredTechId: "baldrick_pws2",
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
const gateCss = readFileSync(
  resolve(__dirname, "../map/components/layers/WarSunGates.module.css"),
  "utf8",
);

type CssRule = { selectors: string[]; body: string };

const normalizeSelector = (selector: string) => selector.replace(/\s+/g, " ").trim();

/** Selectors of the battle-window parts these two looks animate (the volley layer is hidden whole). */
const LOOK_SELECTOR = /\.(?:exoFx|pwsFx|pwsContain)\b|\.corona\[data-pws-corona|\.ship\[data-exo\b/;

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

/** True when the rule starts any animation; `animation: none` / `animation-name: none` do not count. */
function animates(body: string): boolean {
  return declarations(body).some(
    ([property, value]) => /^animation(-[\w-]+)?$/.test(property) && value !== "none",
  );
}

function stopsMotion(body: string): boolean {
  return declarations(body).some(
    ([property, value]) => (property === "animation" || property === "animation-name") && value === "none",
  );
}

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

const lastReducedMotionBlock = () => {
  const blocks = mediaBlocks(battleCss, "@media (prefers-reduced-motion: reduce)");
  return blocks[blocks.length - 1] ?? "";
};

const motionStoppers = () =>
  cssRules(lastReducedMotionBlock())
    .filter((rule) => stopsMotion(rule.body))
    .flatMap((rule) => rule.selectors);

/** Every selector of the two heavy-ship looks that sets an animation in the battle window. */
const animatedLookSelectors = () =>
  [
    ...new Set(
      cssRules(battleCss)
        .filter((rule) => animates(rule.body))
        .flatMap((rule) => rule.selectors)
        .filter((selector) => LOOK_SELECTOR.test(selector)),
    ),
  ];

/**
 * T-0145 (rule U1, motion only): Exotrireme I/II (Sardakk N'orr dreadnought) and Prototype War Sun
 * I/II (Embers of Muaat war sun, the existing proto look reworked into the U1 grammar).
 */

describe("resolution of the T-0145 units", () => {
  it("Exotrireme: I without exo2, II with it (also the mod copies); II larger, longer drive", () => {
    const one = resolveFactionUnit("dn", "sardakk", { unitsOwned: ["sardakk_dreadnought"] });
    const two = resolveFactionUnit("dn", "sardakk", { unitsOwned: ["sardakk_dreadnought2"] });
    expect(exotriremeLevel(one)).toBe(1);
    expect(exotriremeLevel(two)).toBe(2);
    expect(exotriremeLevel(resolveFactionUnit("dn", "sardakk", { unitsOwned: ["absol_sardakk_dreadnought2"] }))).toBe(2);
    expect(exotriremeLevel(resolveFactionUnit("dn", "sardakk", { unitsOwned: ["miltymod_sardakk_dreadnought"] }))).toBe(1);
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(one));
    expect(engineLengthFactor(two)).toBeGreaterThan(engineLengthFactor(one));
    // The "blunt instrument" is the largest dreadnought: bigger than the Super Dreadnought.
    const sdn2 = resolveFactionUnit("dn", "l1z1x", { unitsOwned: ["l1z1x_dreadnought2"] });
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(sdn2));
  });

  it("Prototype War Sun: I and II from unitsOwned; without player data version I, not II", () => {
    expect(protoWarSunLevel(resolveFactionUnit("ws", "muaat", { unitsOwned: ["muaat_warsun"] }))).toBe(1);
    expect(protoWarSunLevel(resolveFactionUnit("ws", "muaat", { unitsOwned: ["muaat_warsun2"] }))).toBe(2);
    // The T-0137 note: the old `lookupUnit` path showed II without player data.
    expect(protoWarSunLevel(resolveFactionUnit("ws", "muaat", undefined))).toBe(1);
    expect(protoWarSunLevel(resolveFactionUnit("ws", "muaat", { unitsOwned: ["tf-pws"] }))).toBe(1);
    expect(protoWarSunLevel(resolveFactionUnit("ws", "muaat", { unitsOwned: ["absol_muaat_warsun2"] }))).toBe(2);
    // A war sun without a faction (an Ignis Aurora generic copy) has no look.
    expect(resolveFactionUnit("ws", "muaat", { unitsOwned: ["baldrick_muaat_warsun"] })).toBeNull();
  });

  it("leaves plain units and other faction units without these looks", () => {
    expect(exotriremeLevel(resolveFactionUnit("dn", "letnev", { unitsOwned: ["dreadnought"] }))).toBeNull();
    expect(protoWarSunLevel(resolveFactionUnit("ws", "letnev", { unitsOwned: ["warsun"] }))).toBeNull();
    const sdn = resolveFactionUnit("dn", "l1z1x", { unitsOwned: ["l1z1x_dreadnought"] });
    expect(exotriremeLevel(sdn)).toBeNull();
    expect(superDreadnoughtLevel(resolveFactionUnit("dn", "sardakk", { unitsOwned: ["sardakk_dreadnought"] }))).toBeNull();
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

function drawVolley(attr: { exo?: string; proto?: string }, base: { ship: string; async: string }) {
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
          <div data-ship-side="right" data-ship-base={base.ship} data-base={base.async} data-exo={attr.exo} data-proto={attr.proto}>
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

const DN = { ship: "dreadnought", async: "dn" };
const WS = { ship: "warsun", async: "ws" };

describe("Exotrireme and Prototype War Sun salvo", () => {
  let animate: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    animate = vi.fn(() => ({}) as Animation);
    (Element.prototype as unknown as { animate: unknown }).animate = animate;
  });
  afterEach(() => {
    vi.restoreAllMocks();
    delete (Element.prototype as unknown as { animate?: unknown }).animate;
  });

  it("the Exotrireme fires a slug on every die - never the dreadnought missile; a plain dreadnought keeps it", () => {
    const exo = drawVolley({ exo: "1" }, DN);
    expect(exo.querySelectorAll('[data-kind="plasma"][data-exo="1"]:not([hidden])')).toHaveLength(4);
    expect(exo.querySelectorAll("[hidden]")).toHaveLength(0);
    // 4 beams + 4 muzzles + 4 impacts carry the look (the shooter excluded).
    expect(exo.querySelectorAll('[data-exo="1"]:not([data-ship-side])')).toHaveLength(12);
    const plain = drawVolley({}, DN);
    expect(plain.querySelector("[data-exo]:not([data-ship-side])")).toBeNull();
    // A plain dreadnought fires a missile on every second die.
    expect(plain.querySelectorAll("[hidden]")).toHaveLength(2);
    expect(shotKind({ afb: false, sun: false, exo: "2" }, 0)).toBe("plasma");
  });

  it("Exotrireme II rams on every second shot - the hull lunges at the target; I never", () => {
    const two = drawVolley({ exo: "2" }, DN);
    expect(two.querySelectorAll('[data-relay][data-exo="2"]')).toHaveLength(2);
    // The beam of each ram shot is off-hull and its impact a ram hit (the largest).
    expect(two.querySelectorAll('[data-off-hull][data-exo="2"]')).toHaveLength(2);
    expect(two.querySelectorAll('[data-relay-hit][data-exo="2"]')).toHaveLength(2);
    expect(drawVolley({ exo: "1" }, DN).querySelector("[data-relay-hit]")).toBeNull();
    const lunges = animate.mock.calls.filter(([frames]) =>
      (frames as Keyframe[]).some((f) => typeof f.translate === "string" && f.translate !== "0 0"),
    );
    // Shots 1 and 3 ram, 100 ms apart: one lunge at a time per hull, so the second (which would
    // cut the first off mid-way) is skipped; it peaks as its slug leaves (42 % of the lunge).
    expect(lunges).toHaveLength(1);
    const [frames, timing] = lunges[0] as [Keyframe[], KeyframeAnimationOptions];
    // (jsdom has no layout, so the lunge length itself is not measurable here: see the stills.)
    expect(frames.find((f) => f.offset === 0.42)?.translate).toMatch(/px .*px$/);
    expect((timing.delay as number) + 0.42 * (timing.duration as number)).toBeCloseTo(150, 0);
    animate.mockClear();
    const one = drawVolley({ exo: "1" }, DN);
    expect(one.querySelectorAll("[data-relay]")).toHaveLength(0);
    expect(animate).not.toHaveBeenCalled();
  });

  it("puts the Exotrireme II ram point ahead of the hull, by the lunge length", () => {
    const from = { x: 0, y: 0 };
    const to = { x: 400, y: 0 };
    expect(exoOrigin(from, to, 60, 0, "2").relay).toBe(false);
    expect(exoOrigin(from, to, 60, 1, "1").relay).toBe(false);
    expect(exoOrigin(from, to, 60, 1, "2")).toEqual({ x: 60 * EXO_RAM, y: 0, relay: true });
  });

  it("the Prototype War Sun pours a prominence instead of the war sun ball; II with more blobs", () => {
    const one = drawVolley({ proto: "1" }, WS);
    const streams = one.querySelectorAll('[data-proto="1"] > i');
    expect(one.querySelectorAll('[data-proto="1"][style*="--path"]')).toHaveLength(4);
    expect(streams).toHaveLength(4 * PROMINENCE["1"].blobs);
    const two = drawVolley({ proto: "2" }, WS);
    expect(two.querySelectorAll('[style*="--path"][data-proto="2"] > i')).toHaveLength(4 * PROMINENCE["2"].blobs);
    expect(PROMINENCE["2"].blobs).toBeGreaterThan(PROMINENCE["1"].blobs);
    // A plain war sun keeps its ball and draws no prominence.
    const plain = drawVolley({}, WS);
    expect(plain.querySelector('[style*="--path"]')).toBeNull();
    expect(plain.querySelectorAll('[data-kind="sun"]')).toHaveLength(4);
  });

  it("Prototype War Sun II drops slag from above the target on every second shot; I never", () => {
    const two = drawVolley({ proto: "2" }, WS);
    expect(two.querySelectorAll('[data-relay][data-proto="2"]')).toHaveLength(2);
    expect(two.querySelectorAll('[style*="--path"][data-off-hull]')).toHaveLength(2);
    expect(two.querySelectorAll("[data-relay-hit]")).toHaveLength(2);
    expect(drawVolley({ proto: "1" }, WS).querySelectorAll("[data-relay]")).toHaveLength(0);
    const slag = protoOrigin({ x: 0, y: 300 }, { x: 400, y: 300 }, 60, 1, "2");
    expect(slag.relay).toBe(true);
    expect(slag.y).toBeLessThan(300 - 100);
    expect(Math.abs(slag.x - 400)).toBeLessThan(30);
    expect(protoOrigin({ x: 0, y: 300 }, { x: 400, y: 300 }, 60, 1, "1").relay).toBe(false);
  });
});

const row = (baseType: string, asyncId: string): BattleUnit =>
  ({
    baseType,
    asyncId,
    name: baseType,
    count: 1,
    damaged: 0,
    hitsOn: 5,
    baseHitsOn: 5,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: 1,
    expectedHits: 0.6,
    sustain: true,
    sustainable: 1,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function drawFleet(faction: string, unitsOwned: string[] | null, baseType: string, asyncId: string) {
  const unit = row(baseType, asyncId);
  const data = {
    playerData: unitsOwned ? [{ faction, color: "red", unitsOwned }] : [],
  } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "defender", units: [unit], unitCount: 1, totalDice: 1, expectedHits: 0.6, hp: 2 };
  const view: ShipView = {
    ship: { id: `${baseType}-0`, baseType, asyncId, name: baseType, damaged: false, canSustain: true, unit },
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
        maxHp={2}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0145-${faction}-${unitsOwned?.join() ?? "none"}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("T-0145 units in the battle window and the map flight", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("each Exotrireme carries its level, its fx span and its size step", () => {
    for (const [owned, level, scale] of [["sardakk_dreadnought", "1", "1.08"], ["sardakk_dreadnought2", "2", "1.17"]] as const) {
      const c = drawFleet("sardakk", [owned], "dreadnought", "dn");
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-exo")).toBe(level);
      expect(c.querySelector(`[data-exo-fx="${level}"]`)).not.toBeNull();
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(scale);
    }
  });

  it("each Prototype War Sun carries its level, corona, entrance span and (II) containment ring", () => {
    for (const [owned, level, scale] of [["muaat_warsun", "1", "1.04"], ["muaat_warsun2", "2", "1.12"]] as const) {
      const c = drawFleet("muaat", [owned], "warsun", "ws");
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-proto")).toBe(level);
      expect(c.querySelector(`[data-pws-corona="${level}"]`)).not.toBeNull();
      expect(c.querySelector(`[data-pws-fx="${level}"]`)).not.toBeNull();
      expect(c.querySelector("[data-pws-contain]") !== null).toBe(level === "2");
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(scale);
    }
  });

  it("a Muaat war sun without player data shows version I (T-0137 note)", () => {
    const c = drawFleet("muaat", null, "warsun", "ws");
    expect(c.querySelector("[data-ship-id]")?.getAttribute("data-proto")).toBe("1");
  });

  it("plain dreadnoughts and war suns have none of it", () => {
    const dn = drawFleet("letnev", ["dreadnought"], "dreadnought", "dn");
    expect(dn.querySelector("[data-exo]")).toBeNull();
    expect(dn.querySelector("[data-exo-fx]")).toBeNull();
    const ws = drawFleet("letnev", ["warsun"], "warsun", "ws");
    expect(ws.querySelector("[data-proto]")).toBeNull();
    expect(ws.querySelector("[data-pws-fx]")).toBeNull();
  });

  it("the flight engines carry the Exotrireme level and a launch accent only for it", () => {
    const fly = (f: string, owned: string) =>
      render(
        <FlightEngines unitType="dn" colorAlias="red" x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("dn", f, { unitsOwned: [owned] })} />,
      ).container;
    expect(fly("sardakk", "sardakk_dreadnought2").querySelector('[data-exo="2"] [data-sdn-ignite]')).not.toBeNull();
    expect(fly("sardakk", "sardakk_dreadnought").querySelector('[data-exo="1"]')).not.toBeNull();
    const plain = fly("letnev", "dreadnought");
    expect(plain.querySelector("[data-exo]")).toBeNull();
    expect(plain.querySelector("[data-sdn-ignite]")).toBeNull();
  });
});

describe("T-0145 CSS", () => {
  it("has engines, shots, off-hull muzzles, entrances, auras, flight looks, gates and map halos", () => {
    for (const sel of [
      ".ship[data-exo]:not([data-damaged]) .engine",
      '.ship[data-exo="2"]:not([data-damaged]) .engine',
      ".beam[data-exo] .beamCore",
      ".muzzle[data-exo]",
      '.muzzle[data-relay][data-exo="2"]',
      ".impact[data-exo]",
      '.impact[data-exo="2"]::after',
      '.impact[data-exo="2"][data-relay-hit]',
      '.impact[data-sun][data-proto="2"][data-relay-hit]',
      ".exoFx::before",
      '.exoFx[data-exo-fx="2"]::after',
      '.beam[data-kind="sun"][data-proto] .beamCore',
      ".prominence > i",
      '.prominence[data-proto="2"][data-off-hull] > i',
      ".muzzle[data-sun][data-proto]",
      '.muzzle[data-relay][data-proto="2"]',
      ".impact[data-sun][data-proto]",
      '.pwsFx[data-pws-fx="1"]::before',
      '.pwsFx[data-pws-fx="2"]::before',
      '.pwsFx[data-pws-fx="2"]::after',
      ".pwsContain",
    ]) {
      expect(battleCss).toContain(sel);
    }
    // Exotrireme I has no aura.
    expect(battleCss).not.toContain('.exoFx[data-exo-fx="1"]::after');
    expect(flightCss).toContain(".engines[data-exo] .flame");
    expect(flightCss).toContain('.engines[data-exo="2"] .flame');
    expect(gateCss).toContain('.gate[data-proto="1"]');
    expect(gateCss).toContain('.gate[data-proto="2"]::before');
    for (const id of ["sardakk_dreadnought:2", "muaat_warsun:2"]) {
      expect(mapCss).toContain(`[data-faction-unit="${id}"]`);
    }
    expect(mapCss).not.toContain('[data-faction-unit="sardakk_dreadnought:1"]');
  });

  it("stops every animated look selector under reduced motion (the effective cascade)", () => {
    const stoppers = motionStoppers();
    const animated = animatedLookSelectors();
    // Guards the guard: the scan sees the entrances, the aura, both drives, the corona and the ring.
    expect(animated.length).toBeGreaterThanOrEqual(12);

    for (const look of animated) {
      // A shorthand (`.exoFx::after`, `.ship[data-exo] .engine`) is outranked by the II collision
      // vector and the II engine lock, so the reduced block repeats the look selector itself.
      expect(stoppers, `${look} keeps playing under reduced motion`).toContain(look);
    }

    // The entrances are hidden, not merely stopped.
    const last = lastReducedMotionBlock();
    const hidden = cssRules(last)
      .filter((rule) => /display:\s*none/.test(rule.body))
      .flatMap((rule) => rule.selectors);
    expect(hidden).toEqual(
      expect.arrayContaining([".exoFx::before", ".pwsFx::before", ".pwsFx::after"]),
    );
    // The prominence lives in the volley layer, the gates and flight engines are hidden as a whole.
    expect(battleCss).toMatch(/\.volleyLayer\s*\{\s*display: none;/);
    expect(gateCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.gate\s*\{\s*display: none;/);
    expect(flightCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.engines,/);
  });

  it("repeats the two II look selectors that outrank the shorthand stop (review, medium)", () => {
    const stoppers = motionStoppers();
    for (const [look, shorthand] of [
      // The II collision vector (its old stop was the weaker `.exoFx::after`).
      ['.exoFx[data-exo-fx="2"]::after', ".exoFx::after"],
      // The II engine lock.
      [
        '.formation:not([data-entered]) .ship[data-exo="2"]:not([data-damaged]) .engine',
        ".ship[data-exo]:not([data-damaged]) .engine",
      ],
    ] as const) {
      expect(specificity(look)).not.toEqual(specificity(shorthand));
      expect(atLeast(specificity(look), specificity(shorthand))).toBe(true);
      expect(stoppers).toContain(look);
    }
  });
});
