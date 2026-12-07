import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import type { ShipView } from "../useBattleFx";
import { DYING_MS } from "../useBattleFx";

const played = vi.hoisted(() => [] as Array<{ name: string; at: number; gain?: number }>);
vi.mock("../battleSound", async (orig) => ({
  ...(await orig<typeof import("../battleSound")>()),
  playBattleSound: (name: string, opts?: { gain?: number }) =>
    played.push({ name, at: Date.now(), gain: opts?.gain }),
}));

const { BattleFleet } = await import("../BattleFleet");
const { HEAVY_DEATHS, heavyDeathClassOf, heavyDeathOf, scheduleHeavyDeathSounds } = await import(
  "./index"
);
const { dreadnoughtDeath, DREADNOUGHT_BLASTS } = await import("./DreadnoughtDeath");

/**
 * T-0173: heavy deaths by class. A dreadnought (every look) dies in small hull blasts, the reactor
 * and then nothing, inside `DYING_MS`; small ships keep the shared flash-and-gone; the war sun and the
 * flagship have their own (still empty) slots and fall back to the shared death.
 */

const strip = (css: string) => css.replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
const dnCss = strip(readFileSync(resolve(__dirname, "DreadnoughtDeath.module.css"), "utf8"));
const battleCss = strip(readFileSync(resolve(__dirname, "../BattleOverlay.module.css"), "utf8"));

function block(css: string, head: string): string {
  const from = css.indexOf(head);
  expect(from, head).toBeGreaterThanOrEqual(0);
  let depth = 0;
  for (let j = css.indexOf("{", from); j < css.length; j += 1) {
    if (css[j] === "{") depth += 1;
    else if (css[j] === "}" && --depth === 0) return css.slice(from, j + 1);
  }
  return "";
}

/** Body of the first top-level rule `selector { ... }`. */
function rule(css: string, selector: string): string {
  const at = css.indexOf(`\n${selector} {`);
  expect(at, selector).toBeGreaterThanOrEqual(0);
  const open = css.indexOf("{", at);
  return css.slice(open + 1, css.indexOf("}", open));
}

/** [start, end] in seconds of `animation: name <dur>s ... calc(<delay>s [+ var(--k) * <step>s] + var(--die-delay...))`. */
function span(body: string, k = 0): [number, number] {
  const m = body.match(
    /animation:\s*[\w-]+\s+([\d.]+)s[^;]*calc\(([\d.]+)s(?: \+ var\(--k, 0\) \* ([\d.]+)s)? \+ var\(--die-delay, 0ms\)\)/,
  );
  expect(m, body).not.toBeNull();
  const start = Number(m![2]) + k * Number(m![3] ?? 0);
  return [start, start + Number(m![1])];
}

const LAYERS = [".reactorCharge", ".reactor", ".reactor::before", ".reactor::after"];

describe("heavy-death scaffold (T-0173)", () => {
  it("the class picks the recipe: dreadnought built, war sun and flagship slots fall back", () => {
    expect(heavyDeathClassOf("dn")).toBe("dreadnought");
    expect(heavyDeathClassOf("ws")).toBe("warsun");
    expect(heavyDeathClassOf("fs")).toBe("flagship");
    for (const small of ["ff", "dd", "ca", "cv", "gf", "mf"]) expect(heavyDeathClassOf(small)).toBeNull();
    expect(Object.keys(HEAVY_DEATHS).sort()).toEqual(["dreadnought", "flagship", "tyrant", "warsun"]);
    expect(heavyDeathOf("dn")).toEqual({ kind: "dreadnought", recipe: dreadnoughtDeath });
    // The war sun has its own recipe since T-0174 (`WarSunDeath.test.tsx`).
    expect(heavyDeathOf("ws")?.kind).toBe("warsun");
    // The flagship has its own recipe since T-0175 (`FlagshipDeath.test.tsx`).
    expect(heavyDeathOf("fs")?.kind).toBe("flagship");
    expect(heavyDeathOf("ca")).toBeNull();
  });

  it("each class has its own CSS module file", () => {
    for (const file of ["DreadnoughtDeath", "WarSunDeath", "FlagshipDeath"]) {
      expect(() => readFileSync(resolve(__dirname, `${file}.module.css`), "utf8")).not.toThrow();
    }
  });
});

describe("dreadnought death timing (T-0173)", () => {
  it("hull blasts first (from the hit at 1.1 s), then the reactor charge, then the reactor", () => {
    const blasts = DREADNOUGHT_BLASTS.map((_, k) => span(rule(dnCss, ".hullBlast"), k));
    expect(blasts.length).toBeGreaterThanOrEqual(3);
    expect(blasts.length).toBeLessThanOrEqual(5);
    expect(blasts[0][0]).toBeCloseTo(1.1, 5);
    const hullAt = Number(rule(dnCss, ".dying").match(/--death-hull-at: ([\d.]+)s/)![1]);
    const [chargeStart, chargeEnd] = span(rule(dnCss, ".reactorCharge"));
    const [reactorStart] = span(rule(dnCss, ".reactor"));
    // Every small blast starts before the reactor; the charge leads straight into it.
    for (const [start] of blasts) expect(start).toBeLessThan(reactorStart);
    expect(chargeStart).toBeGreaterThan(blasts[0][0]);
    expect(chargeEnd).toBeGreaterThanOrEqual(reactorStart);
    // The hull stands through the blasts and flares out with the reactor.
    expect(hullAt).toBeCloseTo(reactorStart, 5);
    // The hull strains for exactly the blast phase.
    const [strainStart, strainEnd] = span(rule(dnCss, ".dying :global(.unit-sprite)"));
    expect(strainStart).toBeCloseTo(1.1, 5);
    expect(strainEnd).toBeCloseTo(hullAt, 5);
  });

  it("ends within DYING_MS: the last layer (the shock ring) ends exactly there", () => {
    const ends = [
      ...DREADNOUGHT_BLASTS.map((_, k) => span(rule(dnCss, ".hullBlast"), k)[1]),
      ...DREADNOUGHT_BLASTS.map((_, k) => span(rule(dnCss, ".hullBlast::before"), k)[1]),
      ...LAYERS.map((s) => span(rule(dnCss, s))[1]),
    ];
    const hullAt = Number(rule(dnCss, ".dying").match(/--death-hull-at: ([\d.]+)s/)![1]);
    ends.push(hullAt + 0.2); // the shared unitFlashOut
    expect(Math.round(Math.max(...ends) * 1000)).toBe(DYING_MS);
    expect(Math.round(span(rule(dnCss, ".reactor::after"))[1] * 1000)).toBe(DYING_MS);
    expect(dreadnoughtDeath.endMs).toBe(DYING_MS);
    // The reactor fireball is bigger than the shared heavy death (1.25).
    expect(rule(dnCss, ".reactor")).toMatch(/--fx: calc\(min\(var\(--slot\), 170px\) \* 1\.15 \* 1\.75\)/);
  });

  it("every animated layer respects the stagger (--die-delay)", () => {
    const decls = dnCss.match(/animation: dn\w+[^;]*;/g) ?? [];
    expect(decls.length).toBeGreaterThanOrEqual(7);
    for (const d of decls) expect(d).toContain("+ var(--die-delay, 0ms))");
  });

  it("nothing is left after: every layer fades to 0, no smoke, no debris, no loop", () => {
    for (const name of ["dnBlast", "dnCharge", "dnReactor", "dnCore", "dnRing"]) {
      expect(block(dnCss, `@keyframes ${name} {`), name).toMatch(/100% \{\s*opacity: 0;/);
    }
    expect(dnCss).not.toMatch(/smoke|debris|infinite|hue-rotate/i);
  });

  it("the shared hull flash-out waits for --death-hull-at (default the hit at 1.1 s)", () => {
    expect(battleCss).toMatch(
      /animation: unitFlashOut 0\.2s ease-out calc\(var\(--death-hull-at, 1\.1s\) \+ var\(--die-delay, 0ms\)\) both/,
    );
  });

  it("reduced motion: no blast, no strain - the ship is just gone", () => {
    const reduced = block(dnCss, "@media (prefers-reduced-motion: reduce) {");
    for (const s of [".dying :global(.unit-sprite)", ".hullBlast", ".hullBlast::before", ".reactorCharge", ".reactor", ".reactor::before", ".reactor::after"]) {
      expect(reduced).toContain(s);
    }
    expect(reduced).toMatch(/animation: none;/);
    expect(reduced).toMatch(/\.hullBlast,\s*\.reactorCharge,\s*\.reactor \{\s*display: none;/);
  });
});

describe("dreadnought death sounds (T-0173)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    played.length = 0;
  });
  afterEach(() => vi.useRealTimers());

  it("two small blasts and the reactor, shifted by the stagger, all within DYING_MS", () => {
    const start = Date.now();
    scheduleHeavyDeathSounds(dreadnoughtDeath, 0.5, 280);
    vi.advanceTimersByTime(5000);
    expect(played.map((p) => [p.name, p.at - start])).toEqual([
      ["explosion", 1380],
      ["explosion", 1740],
      ["explosionHeavy", 2140],
    ]);
    for (const cue of dreadnoughtDeath.sounds) expect(cue.at).toBeLessThan(DYING_MS);
  });

  it("cancelling stops the pending sounds", () => {
    const cancel = scheduleHeavyDeathSounds(dreadnoughtDeath, 0, 0);
    vi.advanceTimersByTime(1200);
    cancel();
    vi.advanceTimersByTime(5000);
    expect(played.map((p) => p.name)).toEqual(["explosion"]);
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
    sustain: false,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function drawDying(
  baseType: string,
  asyncId: string,
  align: "left" | "right" = "right",
  faction = "letnev",
  unitsOwned: string[] = [],
) {
  const unit = row(baseType, asyncId);
  const data = { playerData: [{ faction, color: "red", unitsOwned }] } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "defender", units: [unit], unitCount: 1, totalDice: 1, expectedHits: 0.6, hp: 1 };
  const view: ShipView = {
    ship: { id: `${baseType}-0`, baseType, asyncId, name: baseType, damaged: false, canSustain: false, unit },
    dying: true,
    dieDelay: 280,
    leaving: false,
    justSustained: false,
  };
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side}
        views={[view]}
        align={align}
        name={faction}
        colorAlias="red"
        maxHp={1}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0173-${asyncId}-${align}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("dying ships in the battle window (T-0173)", () => {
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

  it("a dreadnought on either side dies with its recipe, not the shared layers", () => {
    for (const align of ["left", "right"] as const) {
      const c = drawDying("dreadnought", "dn", align);
      const ship = c.querySelector<HTMLElement>("[data-ship-id='dreadnought-0']")!;
      expect(ship.dataset.death).toBe("dreadnought");
      expect(ship.getAttribute("style")).toContain("--die-delay: 280ms");
      expect(c.querySelectorAll("[data-dn-blast]")).toHaveLength(DREADNOUGHT_BLASTS.length);
      expect(c.querySelector("[data-dn-charge]")).not.toBeNull();
      expect(c.querySelector("[data-dn-reactor]")).not.toBeNull();
      expect(c.querySelector("[data-heavy-death='dreadnought']")).not.toBeNull();
      // The shared fireball, smoke puff and secondary pop are not drawn for it.
      expect(ship.querySelectorAll("span[aria-hidden='true']").length).toBeGreaterThan(0);
      expect(ship.innerHTML).not.toMatch(/deathSmoke|chain|explosion/);
    }
  });

  it("the Super Dreadnought is a dreadnought too", () => {
    const c = drawDying("dreadnought", "dn", "left", "l1z1x", ["l1z1x_dreadnought2"]);
    const ship = c.querySelector<HTMLElement>("[data-ship-id='dreadnought-0']")!;
    expect(ship.dataset.sdn).toBe("2");
    expect(ship.dataset.death).toBe("dreadnought");
  });

  it("small ships, the war sun and the flagship keep today's flash-and-gone", () => {
    for (const [base, id] of [
      ["fighter", "ff"],
      ["cruiser", "ca"],
    ] as const) {
      const c = drawDying(base, id);
      const ship = c.querySelector<HTMLElement>(`[data-ship-id='${base}-0']`)!;
      expect(ship.dataset.death, base).toBeUndefined();
      expect(c.querySelector("[data-heavy-death]"), base).toBeNull();
      expect(ship.innerHTML, base).toMatch(/explosion/);
      expect(ship.innerHTML, base).toMatch(/deathSmoke/);
    }
  });
});
