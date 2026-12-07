/**
 * Tyrant's Lament in battle (T-0179): it drops out of warp in its slot instead of flying in, and every
 * die it rolls - combat and Anti-Fighter Barrage - is its own round: a dark slug without the side's
 * colour, fired in rippled broadsides of three from gun points on its own hull. Also the T-0180
 * follow-up: its hit points go dark at the hit, not with the shared warm flare.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import {
  TYRANT_RIPPLE_MS,
  TYRANT_SLIT_LEAD_MS,
  VolleyLayer,
  tyrantBroadside,
  unitShotSound,
} from "./BattleVolley";
import { hullRatio, ranks, shipSize } from "./formationLayout";
import styles from "./BattleOverlay.module.css";
import tyrantFx from "./TyrantLament.module.css";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

const strip = (css: string) => css.replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
const tyCss = strip(readFileSync(resolve(__dirname, "TyrantLament.module.css"), "utf8"));
const overlayCss = strip(readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8"));

/** Body of the first rule whose selector list ends with `selector {`. */
function rule(css: string, selector: string): string {
  const at = css.indexOf(`${selector} {`);
  expect(at, selector).toBeGreaterThanOrEqual(0);
  const open = css.indexOf("{", at);
  return css.slice(open + 1, css.indexOf("}", open));
}

/** Keyframes body by name. */
function keyframes(css: string, name: string): string {
  const from = css.indexOf(`@keyframes ${name} {`);
  expect(from, name).toBeGreaterThanOrEqual(0);
  let depth = 0;
  for (let j = css.indexOf("{", from); j < css.length; j += 1) {
    if (css[j] === "{") depth += 1;
    else if (css[j] === "}" && --depth === 0) return css.slice(from, j + 1);
  }
  return "";
}

const GATE = "[data-formation]:not([data-entered]) .tyrant:not([data-dying])";

// ---------------------------------------------------------------- the ship in the fleet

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
    dicePerUnit: 3,
    totalDice: 3,
    expectedHits: 1.8,
    sustain: true,
    sustainable: 1,
    afbHitsOn: 5,
    afbDice: 3,
  }) as BattleUnit;

function viewOf(unit: BattleUnit, id: string): ShipView {
  return {
    ship: { id, baseType: unit.baseType, asyncId: unit.asyncId, name: unit.name, damaged: false, canSustain: true, unit },
    dying: false,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  };
}

function fleet(align: "left" | "right") {
  const units = [row("tyrantslament", "tyrantslament"), row("dreadnought", "dn")];
  const side: BattleSide = {
    faction: "letnev",
    playerId: "letnev",
    role: align === "left" ? "attacker" : "defender",
    units,
    unitCount: units.length,
    totalDice: 6,
    expectedHits: 3,
    hp: 4,
  };
  const data = { playerData: [{ faction: "letnev", color: "black", unitsOwned: ["tyrantslament"] }] } as unknown as GameData;
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side}
        views={units.map((u) => viewOf(u, `${u.baseType}-0`))}
        align={align}
        name="letnev"
        colorAlias="blk"
        maxHp={4}
        isWinner={false}
        skipEntry={false}
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0179-${align}-${Math.random()}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("Tyrant's Lament entrance (T-0179)", () => {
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

  for (const align of ["left", "right"] as const) {
    it(`${align} fleet: only the Tyrant gets the warp entrance (class, hull layer, slit and course)`, () => {
      const c = fleet(align);
      const tyrant = c.querySelector<HTMLElement>("[data-ship-id='tyrantslament-0']")!;
      const dn = c.querySelector<HTMLElement>("[data-ship-id='dreadnought-0']")!;
      expect(tyrant.classList.contains(tyrantFx.tyrant)).toBe(true);
      expect(dn.classList.contains(tyrantFx.tyrant)).toBe(false);
      // The hull layer that unfolds is the unrotated `.emerge` (keeps `--ex/--ey` true).
      const hull = tyrant.querySelector<HTMLElement>("[data-ty-hull]")!;
      expect(hull.classList.contains(styles.emerge)).toBe(true);
      expect(hull.querySelector("[data-relic='tyrantslament']")).not.toBeNull();
      expect(tyrant.querySelector(`[data-ty-arrive='slit'].${tyrantFx.slit}`)).not.toBeNull();
      expect(tyrant.querySelector(`[data-ty-arrive='course'].${tyrantFx.course}`)).not.toBeNull();
      // The hull is still the first child (the name-plate fade skips it).
      expect(tyrant.firstElementChild?.classList.contains(styles.hull)).toBe(true);
      expect(dn.querySelector("[data-ty-hull], [data-ty-arrive]")).toBeNull();
    });
  }

  it("does not fly in: its gate outranks the shared fleetFly rule", () => {
    expect(overlayCss).toContain('.formation:not([data-entered]) .ship:not([data-base="ws"]) {');
    // shared 0,4,0; the Tyrant 0,5,0 ([data-formation] :not([data-entered]) .tyrant :not([data-dying]) [data-relic])
    expect(rule(tyCss, `${GATE}[data-relic="tyrantslament"]`)).toMatch(/animation:\s*none/);
  });

  it("every entrance layer is anchored to --arrive-at and ends within FX_TAIL (A + 0.4 s)", () => {
    const layers = [
      `${GATE} [data-ty-hull]`,
      `${GATE} > :not(:first-child):not([aria-hidden])`,
      `${GATE} [data-relic] [data-relic-aura]`,
      `${GATE} [data-relic] [data-relic-ring]`,
      `${GATE} .slit`,
      `${GATE} .course`,
    ];
    const ends: number[] = [];
    for (const sel of layers) {
      const body = rule(tyCss, sel);
      const m = body.match(/animation:\s*[\w-]+\s+([\d.]+)s[^;]*calc\(var\(--arrive-at\) ([-+]) ([\d.]+)s\)/);
      expect(m, sel).not.toBeNull();
      const start = (m![2] === "-" ? -1 : 1) * Number(m![3]);
      ends.push(start + Number(m![1]));
    }
    for (const end of ends) expect(end).toBeLessThanOrEqual(0.4 + 1e-9);
    // The hull is out of the slit and settles before A, the slit opens first.
    const slitStart = -Number(rule(tyCss, `${GATE} .slit`).match(/--arrive-at\) - ([\d.]+)s/)![1]);
    const hullStart = -Number(rule(tyCss, `${GATE} [data-ty-hull]`).match(/--arrive-at\) - ([\d.]+)s/)![1]);
    expect(slitStart).toBeLessThan(hullStart);
  });

  it("weight over speed: decelerating curves inside 0..1, no overshoot past the slot", () => {
    const arrive = keyframes(tyCss, "tyArrive");
    for (const m of arrive.matchAll(/cubic-bezier\(([^)]+)\)/g)) {
      for (const v of m[1].split(",").map(Number)) {
        expect(v).toBeGreaterThanOrEqual(0);
        expect(v).toBeLessThanOrEqual(1);
      }
    }
    // It ends exactly in its slot, at full size: the last frame is the identity.
    expect(arrive).toMatch(/100% \{\s*transform: translateX\(0px\) scale\(1, 1\);/);
    // The aura hands over to its own breath at the breath's low end (0.62, RelicLook.module.css).
    expect(keyframes(tyCss, "tyAuraIn")).toMatch(/100% \{\s*opacity: 0\.62;/);
  });

  it("reduced motion: nothing of the entrance is drawn or moves", () => {
    const at = tyCss.indexOf("@media (prefers-reduced-motion: reduce)");
    expect(at).toBeGreaterThan(0);
    const reduced = tyCss.slice(at);
    for (const sel of [`${GATE} [data-ty-hull]`, `${GATE} .slit`, `${GATE} .course`, `${GATE} [data-relic] [data-relic-aura]`]) {
      expect(reduced).toContain(sel);
    }
    expect(reduced).toMatch(/\.slit,\s*\.course \{\s*display: none;/);
  });
});

describe("Tyrant's Lament size in the formation (T-0179, user: 'a bit bigger')", () => {
  it("the biggest hull after the war sun, in the back line", () => {
    expect(shipSize("tyrantslament")).toBeGreaterThan(shipSize("fs"));
    expect(shipSize("tyrantslament")).toBeGreaterThan(shipSize("dn"));
    expect(shipSize("tyrantslament")).toBeLessThan(shipSize("ws"));
    expect(hullRatio("tyrantslament")).toBeGreaterThan(0.5);
    const [back] = ranks([{ ship: { id: "t", asyncId: "tyrantslament" } }, { ship: { id: "d", asyncId: "dn" } }]).slice(-1);
    expect(back.list.map((p) => p.ship.asyncId)).toEqual(["tyrantslament"]);
  });
});

// ---------------------------------------------------------------- the shot

type Box = { x: number; y: number; w: number; h: number };
const inside = (p: { x: number; y: number }, b: Box) =>
  Math.abs(p.x - b.x) <= b.w / 2 + 0.5 && Math.abs(p.y - b.y) <= b.h / 2 + 0.5;

describe("Tyrant's Lament round (T-0179)", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    (Element.prototype as unknown as { animate: unknown }).animate = vi.fn(() => ({}) as Animation);
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
      const raw = this.getAttribute("data-rect");
      const [x, y, w, h] = raw ? raw.split(",").map(Number) : [0, 0, 0, 0];
      return { x, y, left: x, top: y, width: w, height: h, right: x + w, bottom: y + h, toJSON: () => ({}) } as DOMRect;
    });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    delete (Element.prototype as unknown as { animate?: unknown }).animate;
  });

  /** One Tyrant fires its three dice (100, 400, 700 ms - spread like a real volley) at one target. */
  function draw(from: "left" | "right", phase: "COMBAT" | "AFB") {
    const shooter: Box = from === "left" ? { x: 300, y: 300, w: 118, h: 112 } : { x: 1250, y: 300, w: 118, h: 112 };
    const target: Box = from === "left" ? { x: 1250, y: 200, w: 40, h: 40 } : { x: 300, y: 200, w: 40, h: 40 };
    const rect = (b: Box) => `${b.x - b.w / 2},${b.y - b.h / 2},${b.w},${b.h}`;
    const bolts: Bolt[] = [0, 1, 2].map((shot) => ({
      id: `v-${from}-${shot}`,
      from,
      hit: shot !== 1,
      baseType: "tyrantslament",
      shot,
      delayMs: 100 + shot * 300,
    }));
    const volley: Volley = { id: 1, phase, bolts, rolls: { left: [], right: [] }, diceMs: 0 };
    const enemy = from === "left" ? "right" : "left";
    function Harness() {
      const ref = useRef<HTMLDivElement>(null);
      const [ready, setReady] = useState(false);
      useEffect(() => setReady(true), []);
      return (
        <div>
          <div ref={ref} data-field data-rect="0,0,1600,900">
            <div data-formation="left" />
            <div data-formation="right" />
            <div data-ship-side={from} data-ship-base="tyrantslament" data-base="tyrantslament" data-relic="tyrantslament" data-rect={rect(shooter)} />
            <div data-ship-side={enemy} data-ship-base="fighter" data-base="ff" data-rect={rect(target)} />
          </div>
          {ready && <VolleyLayer volley={volley} fieldRef={ref} ground={false} flight={null} />}
        </div>
      );
    }
    return { container: render(<Harness />).container, shooter };
  }

  for (const phase of ["COMBAT", "AFB"] as const) {
    for (const side of ["left", "right"] as const) {
      it(`${phase} ${side}: its own round, muzzle slit and impact, no side colour, all from its hull`, () => {
        const { container, shooter } = draw(side, phase);
        const beams = [...container.querySelectorAll<HTMLElement>("[data-kind='tyrant']")];
        expect(beams).toHaveLength(3);
        for (const b of beams) {
          expect(b.classList.contains(tyrantFx.shot)).toBe(true);
          expect(b.querySelector(`.${tyrantFx.needle}`)).not.toBeNull();
          expect(b.querySelector(`.${styles.beamCore}, .${styles.beamLaser}`)).toBeNull();
          // Fights under no banner: never the side colour.
          expect(b.style.getPropertyValue("--rgb")).toBe("");
          expect(b.dataset.afb).toBe(phase === "AFB" ? "true" : undefined);
        }
        const muzzles = [...container.querySelectorAll<HTMLElement>("[data-ty-muzzle]")];
        expect(muzzles).toHaveLength(3);
        expect(container.querySelector(`.${styles.muzzle}`)).toBeNull();
        // Two of the three dice hit: two cold impacts, none of the shared fire.
        expect(container.querySelectorAll("[data-ty-impact]")).toHaveLength(2);
        expect(container.querySelector(`.${styles.impact}`)).toBeNull();
        // ...and no fireball in the middle of the hit side either (the still-ships `.blast`).
        expect(container.querySelector(`.${styles.blast}`)).toBeNull();
        for (const el of [...beams, ...muzzles]) {
          const p = { x: Number.parseFloat(el.style.left), y: Number.parseFloat(el.style.top) };
          expect(inside(p, shooter), `${el.className} at ${p.x},${p.y}`).toBe(true);
        }
      });
    }
  }

  it("the three dice leave as one rippled broadside from three gun points", () => {
    const { container } = draw("left", "COMBAT");
    const beams = [...container.querySelectorAll<HTMLElement>("[data-kind='tyrant']")];
    const delays = beams.map((b) => Number.parseFloat(b.style.getPropertyValue("--delay"))).sort((a, b) => a - b);
    expect(delays).toEqual([100, 100 + TYRANT_RIPPLE_MS, 100 + 2 * TYRANT_RIPPLE_MS]);
    const ys = new Set(beams.map((b) => b.style.top));
    expect(ys.size).toBe(3);
    // The slit opens just before its round.
    const slits = [...container.querySelectorAll<HTMLElement>("[data-ty-muzzle]")]
      .map((m) => Number.parseFloat(m.style.getPropertyValue("--delay")))
      .sort((a, b) => a - b);
    expect(slits[0]).toBe(100 - TYRANT_SLIT_LEAD_MS);
  });
});

describe("tyrantBroadside (T-0179)", () => {
  const shot = (delayMs: number, relic?: string, target: "left" | "right" = "right") => ({
    relic,
    target,
    delayMs,
    x1: 100,
    y1: 100,
    tx: 900,
    ty: 100,
    len: 800,
    angle: 0,
    gun: { x: 80, y: 100, w: 100, h: 100 },
  });

  it("groups its rounds in threes per firing side and leaves every other shot alone", () => {
    const other = shot(50);
    const list = [other, shot(300, "tyrantslament"), shot(100, "tyrantslament"), shot(700, "tyrantslament"), shot(900, "tyrantslament")];
    const out = tyrantBroadside(list);
    expect(out[0]).toBe(other);
    expect(out.slice(1).map((s) => s.delayMs)).toEqual([100 + TYRANT_RIPPLE_MS, 100, 100 + 2 * TYRANT_RIPPLE_MS, 900]);
    // The middle gun of a full broadside stays on the line, the outer two spread across it.
    expect(out[1].y1).toBe(100);
    expect(out[2].y1).not.toBe(100);
    expect(out[3].y1).not.toBe(100);
    expect(Math.sign(out[2].y1 - 100)).toBe(-Math.sign(out[3].y1 - 100));
  });

  it("a list without the Tyrant is returned as it is", () => {
    const list = [shot(1), shot(2)];
    expect(tyrantBroadside(list)).toBe(list);
  });
});

describe("Tyrant's Lament sound and death pips (T-0179)", () => {
  it("fires a slowed, deep plasma report of its own", () => {
    expect(unitShotSound({ relic: "tyrantslament" })).toEqual({ name: "plasma", gain: 0.85, rate: 0.7 });
    expect(unitShotSound({ relic: "plenaryorbital" })).toBeNull();
  });

  it("its hit points go dark at the hit (1.1 s), not with the shared warm flare at 2.2 s", () => {
    const body = rule(overlayCss, '.ship[data-dying][data-relic="tyrantslament"] .pips');
    expect(body).toMatch(/animation:\s*tyrantPipsOut [\d.]+s ease-in calc\(1\.1s \+ var\(--die-delay, 0ms\)\)/);
    expect(keyframes(overlayCss, "tyrantPipsOut")).not.toMatch(/filter|brightness/);
  });
});
