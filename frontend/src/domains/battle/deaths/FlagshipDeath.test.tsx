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
const { heavyDeathOf, scheduleHeavyDeathSounds } = await import("./index");
const { flagshipDeath, FLAGSHIP_VENTS } = await import("./FlagshipDeath");
const { dreadnoughtDeath } = await import("./DreadnoughtDeath");

/**
 * T-0175: every flagship dies with one shared command-ship death - bulkheads vent stern to bow, the
 * bridge goes last, one blast along the keel, then nothing - inside `DYING_MS`.
 */

const strip = (css: string) => css.replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
const fsCss = strip(readFileSync(resolve(__dirname, "FlagshipDeath.module.css"), "utf8"));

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

const hullAt = () => Number(rule(fsCss, ".dying").match(/--death-hull-at: ([\d.]+)s/)![1]);
const SINGLE = [".seam", ".bridge", ".mainBlast", ".mainBlast::before", ".mainBlast::after"];

describe("flagship death recipe (T-0175)", () => {
  it("every flagship picks the flagship recipe, not the dreadnought's", () => {
    expect(heavyDeathOf("fs")).toEqual({ kind: "flagship", recipe: flagshipDeath });
    expect(flagshipDeath).not.toBe(dreadnoughtDeath);
    expect(flagshipDeath.shipClass).not.toBe(dreadnoughtDeath.shipClass);
  });

  it("bulkheads vent in one line from the stern to the bow, the bridge last, then the main blast", () => {
    const vents = FLAGSHIP_VENTS.map((_, k) => span(rule(fsCss, ".vent"), k));
    expect(vents.length).toBeGreaterThanOrEqual(3);
    expect(vents[0][0]).toBeCloseTo(1.1, 5);
    // Stern -> bow: each vent further forward and later than the one before.
    for (let k = 1; k < FLAGSHIP_VENTS.length; k += 1) {
      expect(FLAGSHIP_VENTS[k].along).toBeGreaterThan(FLAGSHIP_VENTS[k - 1].along);
      expect(vents[k][0]).toBeGreaterThan(vents[k - 1][0]);
    }
    const [bridgeStart] = span(rule(fsCss, ".bridge"));
    const [blastStart] = span(rule(fsCss, ".mainBlast"));
    for (const [start] of vents) expect(start).toBeLessThan(bridgeStart);
    expect(bridgeStart).toBeLessThan(blastStart);
    // The bridge is at the bow, ahead of every vent.
    expect(rule(fsCss, ".bridge")).toMatch(/var\(--dir, -1\) \* 0\.86 \*/);
    for (const v of FLAGSHIP_VENTS) expect(v.along).toBeLessThan(0.86);
    // The seam runs from the hit into the main blast; the hull stands until the blast.
    const [seamStart, seamEnd] = span(rule(fsCss, ".seam"));
    expect(seamStart).toBeCloseTo(1.1, 5);
    expect(seamEnd).toBeCloseTo(blastStart, 5);
    expect(hullAt()).toBeCloseTo(blastStart, 5);
    const [strainStart, strainEnd] = span(rule(fsCss, ".dying :global(.unit-sprite)"));
    expect(strainStart).toBeCloseTo(1.1, 5);
    expect(strainEnd).toBeCloseTo(hullAt(), 5);
  });

  it("nothing starts before the hit and everything ends within DYING_MS", () => {
    const spans = [
      ...FLAGSHIP_VENTS.map((_, k) => span(rule(fsCss, ".vent"), k)),
      ...SINGLE.map((s) => span(rule(fsCss, s))),
      span(rule(fsCss, ".dying :global(.unit-sprite)")),
    ];
    for (const [start] of spans) expect(start).toBeGreaterThanOrEqual(1.1);
    const ends = [...spans.map(([, end]) => end), hullAt() + 0.2]; // + the shared unitFlashOut
    expect(Math.round(Math.max(...ends) * 1000)).toBe(DYING_MS);
    expect(Math.round(span(rule(fsCss, ".mainBlast::after"))[1] * 1000)).toBe(DYING_MS);
    expect(flagshipDeath.endMs).toBe(DYING_MS);
    for (const cue of flagshipDeath.sounds) {
      expect(cue.at).toBeGreaterThanOrEqual(1100);
      expect(cue.at).toBeLessThan(DYING_MS);
    }
  });

  it("every animated layer respects the stagger (--die-delay)", () => {
    const decls = fsCss.match(/animation: fs\w+[^;]*;/g) ?? [];
    expect(decls.length).toBe(7);
    for (const d of decls) expect(d).toContain("+ var(--die-delay, 0ms))");
  });

  it("nothing is left after: every layer fades to 0, no smoke, no debris, no loop", () => {
    for (const name of ["fsVent", "fsSeam", "fsBridge", "fsBlast", "fsCore", "fsRing"]) {
      expect(block(fsCss, `@keyframes ${name} {`), name).toMatch(/100% \{\s*opacity: 0;/);
    }
    expect(fsCss).not.toMatch(/smoke|debris|infinite|hue-rotate/i);
  });

  it("reduced motion: nothing drawn, no strain - the flagship is just gone", () => {
    const reduced = block(fsCss, "@media (prefers-reduced-motion: reduce) {");
    for (const s of [".dying :global(.unit-sprite)", ...[".vent"], ...SINGLE]) expect(reduced).toContain(s);
    expect(reduced).toMatch(/animation: none;/);
    expect(reduced).toMatch(/\.vent,\s*\.seam,\s*\.bridge,\s*\.mainBlast \{\s*display: none;/);
  });
});

describe("flagship death sounds (T-0175)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    played.length = 0;
  });
  afterEach(() => vi.useRealTimers());

  it("three vents and the main blast, shifted by the stagger", () => {
    const start = Date.now();
    scheduleHeavyDeathSounds(flagshipDeath, -0.5, 280);
    vi.advanceTimersByTime(5000);
    expect(played.map((p) => [p.name, p.at - start])).toEqual([
      ["explosion", 1380],
      ["explosion", 1640],
      ["explosion", 2000],
      ["explosionHeavy", 2230],
    ]);
  });
});

const row = (): BattleUnit =>
  ({
    baseType: "flagship",
    asyncId: "fs",
    name: "flagship",
    count: 1,
    damaged: 0,
    hitsOn: 5,
    baseHitsOn: 5,
    modifier: 0,
    dicePerUnit: 2,
    totalDice: 2,
    expectedHits: 1.2,
    sustain: true,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function drawDyingFlagship(align: "left" | "right", faction: string) {
  const unit = row();
  const data = { playerData: [{ faction, color: "red", unitsOwned: [] }] } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "defender", units: [unit], unitCount: 1, totalDice: 2, expectedHits: 1.2, hp: 2 };
  const view: ShipView = {
    ship: { id: "flagship-0", baseType: "flagship", asyncId: "fs", name: "flagship", damaged: true, canSustain: false, unit },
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
        maxHp={2}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0175-${faction}-${align}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("a dying flagship in the battle window (T-0175)", () => {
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

  it("any faction, either side: its own layers, not the shared fireball or smoke", () => {
    for (const [align, faction] of [["left", "letnev"], ["right", "l1z1x"], ["left", "sol"]] as const) {
      const c = drawDyingFlagship(align, faction);
      const ship = c.querySelector<HTMLElement>("[data-ship-id='flagship-0']")!;
      expect(ship.dataset.death).toBe("flagship");
      expect(ship.className).toContain(flagshipDeath.shipClass);
      expect(ship.getAttribute("style")).toContain("--die-delay: 280ms");
      expect(c.querySelector("[data-heavy-death='flagship']")).not.toBeNull();
      expect(c.querySelectorAll("[data-fs-vent]")).toHaveLength(FLAGSHIP_VENTS.length);
      expect(c.querySelector("[data-fs-seam]")).not.toBeNull();
      expect(c.querySelector("[data-fs-bridge]")).not.toBeNull();
      expect(c.querySelector("[data-fs-blast]")).not.toBeNull();
      expect(c.querySelector("[data-dn-reactor]")).toBeNull();
      expect(ship.innerHTML).not.toMatch(/deathSmoke|chain|explosion/);
    }
  });
});
