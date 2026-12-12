import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { units } from "@/entities/data/units";
import {
  cruiserLookOf,
  destroyerLookOf,
  factionUnitOf,
  resolveFactionUnit,
  titanLookOf,
} from "@/shared/ui/Unit/factionUnit";
import { battleScaleOf, engineLengthFactor } from "@/shared/ui/Unit/engines";
import { FlightEngines } from "@/domains/map/components/UnitStack/FlightEngines";
import { buildCannonVolley, cannonLookOf } from "@/entities/replay/cannonVolley";
import { setVariantData } from "@/entities/lookup/variantData";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { VolleyLayer, cruiserOrigin, shotKind, titanOrigin } from "./BattleVolley";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

// The Absol Saturn Engine II copy is not in the (official-only) frontend mirrors; in a
// mod game its entry arrives with `/variant-data`, as here (T-0405).
beforeEach(() => {
  setVariantData({
    variants: ["absol"],
    badges: {},
    entries: {
      units: {
        absol_titans_cruiser2: {
          id: "absol_titans_cruiser2", baseType: "cruiser", asyncId: "ca", name: "Saturn Engine II",
          source: "absol", faction: "titans", upgradesFromUnitId: "titans_cruiser", requiredTechId: "absol_se2",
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
const replayCss = readFileSync(
  resolve(__dirname, "../map/components/layers/MapUnitTransitionLayer.module.css"),
  "utf8",
);

/**
 * T-0144 (rule U1, motion only): Saturn Engine I/II (Titans cruiser), the Corsair (Mentak, one
 * version, a third cruiser level) and the Hel-Titan I/II (Titans PDS, a ground force too; its Space
 * Cannon look is on the map).
 */

const byId = (id: string) => units.find((u) => u.id === id);

describe("resolution of the T-0144 units", () => {
  it("Saturn Engine: I without the upgrade, II with it (also the Absol variant)", () => {
    const one = resolveFactionUnit("ca", "titans", { unitsOwned: ["titans_cruiser"] });
    const two = resolveFactionUnit("ca", "titans", { unitsOwned: ["titans_cruiser2"] });
    expect(cruiserLookOf(one)).toBe("se:1");
    expect(cruiserLookOf(two)).toBe("se:2");
    expect(cruiserLookOf(resolveFactionUnit("ca", "titans", { unitsOwned: ["absol_titans_cruiser2"] }))).toBe("se:2");
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(one));
    expect(engineLengthFactor(two)).toBeGreaterThan(engineLengthFactor(one));
  });

  it("Corsair: keyed by its own id, one look; stronger than a Cruiser II; never a default", () => {
    // The frontend record has no `upgradesFromUnitId` (unlike `te_units.json`): if it gains one, the
    // key would become the generic `cruiser2` and this test fails.
    expect(factionUnitOf(byId("mentak_cruiser3"))?.unitId).toBe("mentak_cruiser3");
    // Without player data Mentak has plain cruisers: the Corsair needs the flipped breakthrough.
    expect(cruiserLookOf(resolveFactionUnit("ca", "mentak", undefined))).toBeNull();
    const corsair = resolveFactionUnit("ca", "mentak", { unitsOwned: ["mentak_cruiser3"] });
    expect(cruiserLookOf(corsair)).toBe("corsair");
    expect(battleScaleOf(corsair)).toBeGreaterThan(1);
    expect(engineLengthFactor(corsair)).toBeGreaterThan(1);
    // Mentak before the breakthrough flips: plain cruisers.
    expect(cruiserLookOf(resolveFactionUnit("ca", "mentak", { unitsOwned: ["cruiser2"] }))).toBeNull();
  });

  it("Hel-Titan: I and II from the PDS the owner has", () => {
    expect(titanLookOf(resolveFactionUnit("pd", "titans", { unitsOwned: ["titans_pds"] }))).toBe("ht:1");
    expect(titanLookOf(resolveFactionUnit("pd", "titans", { unitsOwned: ["titans_pds2"] }))).toBe("ht:2");
  });

  it("leaves plain units and other faction units without these looks", () => {
    expect(cruiserLookOf(resolveFactionUnit("ca", "letnev", { unitsOwned: ["cruiser"] }))).toBeNull();
    expect(titanLookOf(resolveFactionUnit("pd", "letnev", { unitsOwned: ["pds"] }))).toBeNull();
    expect(cruiserLookOf(resolveFactionUnit("pd", "titans", { unitsOwned: ["titans_pds"] }))).toBeNull();
    expect(titanLookOf(resolveFactionUnit("ca", "titans", { unitsOwned: ["titans_cruiser"] }))).toBeNull();
    expect(destroyerLookOf(resolveFactionUnit("ca", "titans", { unitsOwned: ["titans_cruiser"] }))).toBeNull();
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

function drawVolley(attr: { ca?: string; pd?: string }, ground = false) {
  const base = ground ? { ship: "pds", async: "pd" } : { ship: "cruiser", async: "ca" };
  const enemy = ground ? { ship: "infantry", async: "gf" } : { ship: "cruiser", async: "ca" };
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
          <div data-ship-side="right" data-ship-base={base.ship} data-base={base.async} data-ca={attr.ca} data-pd={attr.pd} />
          <div data-ship-side="left" data-ship-base={enemy.ship} data-base={enemy.async} />
        </div>
        {ready && <VolleyLayer volley={volley} fieldRef={ref} ground={ground} flight={null} />}
      </div>
    );
  }
  return render(<Harness />).container;
}

describe("cruiser and Hel-Titan salvo", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => vi.restoreAllMocks());

  it("Saturn Engine fires a lance, the Corsair a dart - never the cruiser missile; a plain cruiser keeps it", () => {
    const se = drawVolley({ ca: "se:1" });
    expect(se.querySelectorAll('[data-kind="laser"][data-ca="se:1"]:not([hidden])')).toHaveLength(4);
    expect(se.querySelectorAll("[hidden]")).toHaveLength(0);
    const corsair = drawVolley({ ca: "corsair" });
    expect(corsair.querySelectorAll('[data-kind="plasma"][data-ca="corsair"]:not([hidden])')).toHaveLength(4);
    // 4 beams + 4 muzzles + 4 impacts carry the look (the shooter excluded).
    expect(corsair.querySelectorAll('[data-ca="corsair"]:not([data-ship-side])')).toHaveLength(12);
    const plain = drawVolley({});
    expect(plain.querySelector("[data-ca]:not([data-ship-side])")).toBeNull();
    expect(plain.querySelectorAll("[hidden]")).toHaveLength(4);
    expect(shotKind({ afb: false, sun: false, ca: "se:2" }, 0)).toBe("laser");
    expect(shotKind({ afb: false, sun: false, ca: "corsair" }, 0)).toBe("plasma");
  });

  it("Saturn Engine II and the Corsair fire every second shot off the hull; Saturn Engine I never", () => {
    const relays = (ca: string) => drawVolley({ ca }).querySelectorAll("[data-relay]").length;
    expect(relays("se:2")).toBe(2);
    expect(relays("corsair")).toBe(2);
    expect(relays("se:1")).toBe(0);
    expect(drawVolley({ ca: "corsair" }).querySelectorAll("[data-off-hull]")).toHaveLength(2);
  });

  it("puts the Saturn Engine II ahead on the line, the Corsair in the target's blind spot behind it", () => {
    const from = { x: 0, y: 0 };
    const to = { x: 400, y: 0 };
    expect(cruiserOrigin(from, to, 60, 0, "se:2").relay).toBe(false);
    expect(cruiserOrigin(from, to, 60, 1, "se:1").relay).toBe(false);
    const ahead = cruiserOrigin(from, to, 60, 1, "se:2");
    expect(ahead).toEqual({ x: 75, y: 0, relay: true });
    const blind = cruiserOrigin(from, to, 60, 1, "corsair");
    expect(blind.x).toBeGreaterThan(to.x);
    expect(Math.abs(blind.y)).toBeCloseTo(54);
    expect(Math.sign(cruiserOrigin(from, to, 60, 3, "corsair").y)).toBe(-Math.sign(blind.y));
  });

  it("Hel-Titan: its own rail look on the ground, no recoil, II from raised barrels", () => {
    const one = drawVolley({ pd: "ht:1" }, true);
    expect(one.querySelectorAll('[data-kind="shell"][data-pd="ht:1"]')).toHaveLength(4);
    expect(one.querySelectorAll("[data-relay]")).toHaveLength(0);
    expect(drawVolley({ pd: "ht:2" }, true).querySelectorAll("[data-relay]")).toHaveLength(2);
    const raised = titanOrigin({ x: 100, y: 100 }, 60, 1, "ht:2");
    expect(raised.relay).toBe(true);
    expect(raised.y).toBeLessThan(100 - 50);
    expect(titanOrigin({ x: 100, y: 100 }, 60, 1, "ht:1")).toEqual({ x: 100, y: 100, relay: false });
  });
});

const row = (baseType: string, asyncId: string): BattleUnit =>
  ({
    baseType,
    asyncId,
    name: baseType,
    count: 1,
    damaged: 0,
    hitsOn: 7,
    baseHitsOn: 7,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: 1,
    expectedHits: 0.4,
    sustain: false,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function drawFleet(faction: string, unitsOwned: string[], baseType: string, asyncId: string, kind: "space" | "ground") {
  const unit = row(baseType, asyncId);
  const data = { playerData: [{ faction, color: "red", unitsOwned }] } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "defender", units: [unit], unitCount: 1, totalDice: 1, expectedHits: 0.4, hp: 1 };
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
        entryKey={`t-0144-${faction}-${unitsOwned.join()}`}
        kind={kind}
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("T-0144 units in the battle window and the map flight", () => {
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

  it("each cruiser carries its look, its fx span and its size step", () => {
    const cases = [
      ["titans", "titans_cruiser", "se:1", "1.05"],
      ["titans", "titans_cruiser2", "se:2", "1.12"],
      ["mentak", "mentak_cruiser3", "corsair", "1.12"],
    ] as const;
    for (const [faction, owned, look, scale] of cases) {
      const c = drawFleet(faction, [owned], "cruiser", "ca", "space");
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-ca")).toBe(look);
      expect(c.querySelector(`[data-ca-fx="${look}"]`)).not.toBeNull();
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(scale);
    }
  });

  it("the Hel-Titan in a ground battle carries its look, I and II", () => {
    for (const [owned, look] of [["titans_pds", "ht:1"], ["titans_pds2", "ht:2"]] as const) {
      const c = drawFleet("titans", [owned], "pds", "pd", "ground");
      expect(c.querySelector("[data-ship-id]")?.getAttribute("data-pd")).toBe(look);
      expect(c.querySelector(`[data-pd-fx="${look}"]`)).not.toBeNull();
    }
  });

  it("T-0170: the Saturn Engine carries its own blurred ghost hulls - I one, II two, others none", () => {
    for (const [owned, n] of [["titans_cruiser", 1], ["titans_cruiser2", 2]] as const) {
      const c = drawFleet("titans", [owned], "cruiser", "ca", "space");
      const ghosts = c.querySelectorAll("[data-ca-ghost]");
      expect(ghosts).toHaveLength(n);
      // The copy is the ship's own sprite, hidden from assistive tech, after the real one.
      for (const g of ghosts) {
        expect(g.getAttribute("aria-hidden")).toBe("true");
        expect(g.querySelector(".unit-sprite, img")).not.toBeNull();
      }
      expect(c.querySelector("[data-ship-id]")?.querySelector(".unit-sprite, img")?.closest("[data-ca-ghost]")).toBeNull();
    }
    expect(drawFleet("mentak", ["mentak_cruiser3"], "cruiser", "ca", "space").querySelector("[data-ca-ghost]")).toBeNull();
    expect(drawFleet("letnev", ["cruiser"], "cruiser", "ca", "space").querySelector("[data-ca-ghost]")).toBeNull();
  });

  it("plain cruisers have none of it", () => {
    const c = drawFleet("letnev", ["cruiser"], "cruiser", "ca", "space");
    expect(c.querySelector("[data-ca]")).toBeNull();
    expect(c.querySelector("[data-ca-fx]")).toBeNull();
  });

  it("the flight engines carry the cruiser look and a launch accent only for these units", () => {
    const fly = (f: string, owned: string) =>
      render(
        <FlightEngines unitType="ca" colorAlias="red" x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("ca", f, { unitsOwned: [owned] })} />,
      ).container;
    expect(fly("titans", "titans_cruiser2").querySelector('[data-ca="se:2"] [data-sdn-ignite]')).not.toBeNull();
    expect(fly("mentak", "mentak_cruiser3").querySelector('[data-ca="corsair"]')).not.toBeNull();
    const plain = fly("letnev", "cruiser");
    expect(plain.querySelector("[data-ca]")).toBeNull();
    expect(plain.querySelector("[data-sdn-ignite]")).toBeNull();
  });
});

describe("Hel-Titan Space Cannon on the map", () => {
  const board = (faction: string, owned: string[]) =>
    ({
      playerData: [
        { faction, unitsOwned: owned },
        { faction: "sol", unitsOwned: ["cruiser"] },
      ],
      tiles: {
        s: { systemId: "dev", properties: { x: 0, y: 400 }, entityPlacements: [] },
        t: {
          systemId: "dev",
          properties: { x: 0, y: 0 },
          entityPlacements: [{ entityId: "ca", entityType: "unit", count: 1, faction: "sol", x: 100, y: 50 }],
        },
      },
    }) as unknown as GameData;
  const fire = (faction: string, owned: string[], zone = "planet") =>
    buildCannonVolley(board(faction, owned), {
      kind: "cannon",
      faction,
      targetFaction: "sol",
      active: "t",
      shots: [{ position: "s", zone, dice: 2, hits: 1 }],
    });

  it("planet shots of a Hel-Titan owner carry its look; the monolith opens once before the first bolt", () => {
    const plan = fire("titans", ["titans_pds"]);
    expect(plan.lasers.map((l) => l.look)).toEqual(["ht:1", "ht:1"]);
    const open = plan.effects.filter((e) => e.look === "ht:1:open");
    expect(open).toHaveLength(1);
    expect(open[0].delayMs).toBeLessThan(Math.min(...plan.lasers.map((l) => l.delayMs)));
    expect(plan.effects.filter((e) => e.kind === "cannonImpact").every((e) => e.look === "ht:1")).toBe(true);
  });

  it("II fires from two raised barrels, left and right of the planet in turn; I from the planet", () => {
    const [a, b] = fire("titans", ["titans_pds2"]).lasers;
    expect(a.look).toBe("ht:2");
    expect(a.fromX).not.toBe(b.fromX);
    expect((a.fromX + b.fromX) / 2).toBeCloseTo(fire("titans", ["titans_pds"]).lasers[0].fromX);
  });

  it("space shooters and other factions keep the plain slug", () => {
    expect(fire("titans", ["titans_pds"], "space").lasers.every((l) => l.look === undefined)).toBe(true);
    expect(fire("letnev", ["pds"]).lasers.every((l) => l.look === undefined)).toBe(true);
    expect(cannonLookOf(board("letnev", ["pds"]), "letnev", "planet")).toBeUndefined();
  });
});

describe("T-0144 CSS", () => {
  it("has engines, shots, off-hull muzzles, entrances and auras, flight looks, map halos and the cannon look", () => {
    for (const sel of [
      '.ship[data-ca^="se"]:not([data-damaged]) .engine',
      '.ship[data-ca="corsair"]:not([data-damaged]) .engine',
      '.beam[data-ca^="se"] .beamLaser',
      '.beam[data-ca="corsair"] .beamCore',
      '.muzzle[data-relay][data-ca="se:2"]',
      '.muzzle[data-relay][data-ca="corsair"]',
      '.impact[data-ca="corsair"]::after',
      '.beam[data-kind="shell"][data-pd] .beamCore',
      '.muzzle[data-relay][data-pd="ht:2"]',
      '.caFx[data-ca-fx^="se"]::before',
      '.caFx[data-ca-fx="corsair"]::before',
      '.pdFx[data-pd-fx^="ht"]::before',
      '.caFx[data-ca-fx="se:2"]::after',
      '.caFx[data-ca-fx="corsair"]::after',
      '.pdFx[data-pd-fx="ht:2"]::after',
    ]) {
      expect(battleCss).toContain(sel);
    }
    // Saturn Engine I and the Hel-Titan I have no aura.
    expect(battleCss).not.toContain('.caFx[data-ca-fx="se:1"]::after');
    expect(battleCss).not.toContain('.pdFx[data-pd-fx="ht:1"]::after');
    expect(flightCss).toContain('.engines[data-ca^="se"] .flame');
    expect(flightCss).toContain('.engines[data-ca="corsair"] .flame');
    for (const id of ["titans_cruiser:2", "titans_pds:2"]) {
      expect(mapCss).toContain(`[data-faction-unit="${id}"]`);
    }
    expect(mapCss).toContain('[data-faction-unit^="mentak_cruiser3:"]');
    expect(mapCss).not.toContain('[data-faction-unit="titans_cruiser:1"]');
    expect(replayCss).toContain('.laserPath[data-look^="ht"] .cannonBolt');
    expect(replayCss).toContain('.cannonFlash[data-look$=":open"]');
  });

  it("T-0170: the Saturn Engine entrance is a trail and a closing ghost, no striped box", () => {
    const rule = (sel: string) => {
      // A rule of its own: the selector right after a closing brace or a comment (not the tail of a
      // selector list).
      const m = new RegExp(`(?:\\}|\\*/)\\s*${sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")} \\{`).exec(battleCss);
      expect(m, sel).not.toBeNull();
      const at = m!.index + m![0].length - sel.length - 2;
      return battleCss.slice(at, battleCss.indexOf("}", at));
    };
    // The old horizontal bars and their stern-half mask are gone.
    expect(battleCss).not.toContain("caStreak");
    const se = rule('.caFx[data-ca-fx^="se"]::before');
    const se2 = rule('.caFx[data-ca-fx="se:2"]::before');
    for (const r of [se, se2]) {
      expect(r).not.toContain("repeating-linear-gradient");
      expect(r).not.toMatch(/mask/);
    }
    // A soft ellipse centred on the hull (symmetric inset), mirrored by side; only the stern half is
    // painted (the bow half of the gradient is transparent).
    expect(se).toContain("border-radius: 50%");
    expect(se).toContain("blur(");
    expect(se).toMatch(/inset: 39% -110%;/);
    expect(se2).toMatch(/inset: 34% -120%;/);
    expect(se).toContain("scale: calc(var(--dir, -1) * -1) 1");
    for (const r of [se, se2]) expect(r).toMatch(/linear-gradient\(to left, transparent 46%,/);
    // I and II on one clock from `--ca-at` (stronger, not longer); played once.
    const trail = rule('.formation:not([data-entered]) .caFx[data-ca-fx^="se"]::before');
    const ghost = rule(".formation:not([data-entered]) .caGhost");
    expect(trail).toMatch(/animation: caTrail 1\.3s [^;]* calc\(var\(--ca-at\) - 0\.5s\) both;/);
    expect(ghost).toMatch(/animation: caGhost 1\.3s [^;]* calc\(var\(--ca-at\) - 0\.5s\) both;/);
    expect(battleCss).not.toMatch(/\.caFx\[data-ca-fx="se:2"\]::before \{\s*animation/);
    // Ends at `--arrive-at` + 0.1 s (start --ca-at - 0.5 s + 1.3 s, --ca-at = --arrive-at - 0.7 s),
    // inside the T-0160 budget of + 0.4 s.
    // The ghost is a sibling of `.caFx`: without its own `--ca-at` the animation is dropped.
    expect(battleCss).toMatch(/\.caFx,\s*\.caGhost \{[^}]*--ca-at: calc\(var\(--arrive-at\) - 0\.7s\);/);
    // The ghost starts behind the stern on either side (`--dir`) and lands on the hull.
    const kf = battleCss.slice(battleCss.indexOf("@keyframes caGhost"));
    expect(kf).toMatch(/0% \{\s*opacity: 0;\s*translate: calc\(var\(--dir, -1\) \* var\(--gd, 0\.9\) \* var\(--ship-size, 50px\)\) 0;/);
    expect(kf).toMatch(/100% \{\s*opacity: 0;\s*translate: 0 0;/);
    // The ghost is invisible at rest and under the real sprite.
    const base = rule(".caGhost");
    expect(base).toContain("opacity: 0");
    expect(base).toContain("z-index: -1");
  });

  it("stops the new motion under reduced motion", () => {
    const blocks = battleCss.split("@media (prefers-reduced-motion: reduce)").slice(1);
    const last = blocks[blocks.length - 1];
    expect(last).toMatch(
      /\.caFx::before,\s*\.caFx::after,\s*\.pdFx::before,\s*\.pdFx::after,\s*\.ship\[data-ca\]:not\(\[data-damaged\]\) \.engine\s*\{\s*animation: none;/,
    );
    expect(last).toMatch(/\.caFx::before,\s*\.pdFx::before\s*\{\s*display: none;/);
    // T-0170: the Saturn Engine ghost hull is not drawn either - the ship just stands.
    expect(last).toMatch(/\.caGhost\s*\{\s*display: none;\s*animation: none;/);
    // The map cannon bolts and flashes and the flight engines are hidden as a whole.
    expect(replayCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{[^}]*\.laserPath,\s*\.flightEffect\s*\{\s*display: none;/);
    expect(flightCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.engines,/);
  });
});
