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
const { warSunDeath, WAR_SUN_SEAMS } = await import("./WarSunDeath");
const { dreadnoughtDeath } = await import("./DreadnoughtDeath");

/**
 * T-0174: the war sun (plain and Prototype War Sun I/II) dies with its own heavy death - light
 * through the hull seams, the corona falters, an implosion, one shell of light, then nothing -
 * inside `DYING_MS`, unlike the dreadnought's hull blasts and reactor.
 */

const strip = (css: string) => css.replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
const wsCss = strip(readFileSync(resolve(__dirname, "WarSunDeath.module.css"), "utf8"));
const battleCss = strip(readFileSync(resolve(__dirname, "../BattleOverlay.module.css"), "utf8"));

const CORONA = ".dying[data-dying][data-proto][data-side] [data-pws-corona][data-pws-corona]";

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

const hullAt = () => Number(rule(wsCss, ".dying").match(/--death-hull-at: ([\d.]+)s/)![1]);

describe("war sun death timing (T-0174)", () => {
  it("the war sun class picks its own recipe, not the dreadnought's", () => {
    expect(heavyDeathOf("ws")).toEqual({ kind: "warsun", recipe: warSunDeath });
    expect(warSunDeath).not.toBe(dreadnoughtDeath);
    expect(warSunDeath.shipClass).not.toBe(dreadnoughtDeath.shipClass);
  });

  it("seams and the corona from the hit, the core, the implosion, then the burst as the hull goes", () => {
    const seams = WAR_SUN_SEAMS.map((_, k) => span(rule(wsCss, ".seam"), k));
    expect(seams[0][0]).toBeCloseTo(1.1, 5);
    const [coreStart] = span(rule(wsCss, ".core"));
    const [implodeStart, implodeEnd] = span(rule(wsCss, ".implode"));
    const [burstStart] = span(rule(wsCss, ".burst"));
    const [coronaStart, coronaEnd] = span(rule(wsCss, CORONA));
    const [heatStart, heatEnd] = span(rule(wsCss, ".dying :global(.unit-sprite)"));
    // Nothing of the death shows before the bolts land.
    for (const s of [seams[0][0], coreStart, implodeStart, coronaStart, heatStart]) {
      expect(s).toBeGreaterThanOrEqual(1.1 - 1e-9);
    }
    // Before the main explosion: every seam and the core are spent by the implosion's end.
    for (const [, end] of seams) expect(end).toBeLessThanOrEqual(implodeEnd + 1e-9);
    expect(coreStart).toBeLessThan(implodeStart);
    // The implosion leads straight into the burst; the hull and the corona go with it.
    expect(implodeEnd).toBeCloseTo(burstStart, 5);
    expect(hullAt()).toBeCloseTo(burstStart, 5);
    expect(coronaEnd).toBeCloseTo(burstStart, 5);
    expect(heatEnd).toBeCloseTo(burstStart, 5);
  });

  it("ends within DYING_MS: the burst ends exactly there", () => {
    const ends = [
      ...WAR_SUN_SEAMS.map((_, k) => span(rule(wsCss, ".seam"), k)[1]),
      ...[".core", ".implode", ".burst", ".burst::before", CORONA].map((s) => span(rule(wsCss, s))[1]),
      hullAt() + 0.2, // the shared unitFlashOut
    ];
    expect(Math.round(Math.max(...ends) * 1000)).toBe(DYING_MS);
    expect(Math.round(span(rule(wsCss, ".burst"))[1] * 1000)).toBe(DYING_MS);
    expect(warSunDeath.endMs).toBe(DYING_MS);
  });

  it("is unlike the dreadnought: no hull blasts, no shake, an inward ring, a bigger shell", () => {
    expect(wsCss).not.toMatch(/hullBlast|translate:/);
    // The implosion ring contracts (ends small) - the dreadnought's ring grows.
    expect(block(wsCss, "@keyframes wsImplode {")).toMatch(/100% \{\s*opacity: 0;\s*transform: scale\(0\.0\d\);/);
    expect(rule(wsCss, ".burst")).toMatch(/--fx: calc\(min\(var\(--slot\), 170px\) \* 1\.15 \* 2\)/);
  });

  it("every animated layer respects the stagger (--die-delay)", () => {
    const decls = wsCss.match(/animation: ws\w+[^;]*;/g) ?? [];
    expect(decls.length).toBeGreaterThanOrEqual(7);
    for (const d of decls) expect(d).toContain("+ var(--die-delay, 0ms))");
  });

  it("nothing is left after: every layer fades to 0, no smoke, no debris, no loop", () => {
    for (const name of ["wsCoronaFail", "wsSeam", "wsCore", "wsImplode", "wsBurst", "wsFlash"]) {
      expect(block(wsCss, `@keyframes ${name} {`), name).toMatch(/100% \{\s*opacity: 0;/);
    }
    expect(wsCss).not.toMatch(/smoke|debris|infinite|hue-rotate/i);
  });

  it("the corona override outranks the shared collapse it replaces", () => {
    // Shared: `.formation:not([data-emerged]) .ship[data-dying][data-proto] .corona` = (0,5,0).
    expect(battleCss).toContain(".formation:not([data-emerged]) .ship[data-dying][data-proto] .corona");
    const classesAndAttrs = (CORONA.match(/\.[\w-]+|\[[^\]]+\]/g) ?? []).length;
    expect(classesAndAttrs).toBeGreaterThan(5);
  });

  it("reduced motion: nothing drawn, no heat, no corona - the ship is just gone", () => {
    const reduced = block(wsCss, "@media (prefers-reduced-motion: reduce) {");
    for (const s of [".dying :global(.unit-sprite)", CORONA, ".seam", ".core", ".implode", ".burst", ".burst::before"]) {
      expect(reduced).toContain(s);
    }
    expect(reduced).toMatch(/animation: none;/);
    expect(reduced).toMatch(/\.seam,\s*\.core,\s*\.implode,\s*\.burst \{\s*display: none;/);
  });
});

describe("war sun death sounds (T-0174)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    played.length = 0;
  });
  afterEach(() => vi.useRealTimers());

  it("the hit, the implosion and the burst, shifted by the stagger, all within DYING_MS", () => {
    const start = Date.now();
    scheduleHeavyDeathSounds(warSunDeath, -0.5, 280);
    vi.advanceTimersByTime(5000);
    expect(played.map((p) => [p.name, p.at - start])).toEqual([
      ["impact", 1380],
      ["sunfire", 2000],
      ["explosionHeavy", 2260],
    ]);
    for (const cue of warSunDeath.sounds) expect(cue.at).toBeLessThan(DYING_MS);
  });
});

const row = (): BattleUnit =>
  ({
    baseType: "warsun",
    asyncId: "ws",
    name: "warsun",
    count: 1,
    damaged: 0,
    hitsOn: 3,
    baseHitsOn: 3,
    modifier: 0,
    dicePerUnit: 3,
    totalDice: 3,
    expectedHits: 2,
    sustain: true,
    sustainable: 1,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function drawDying(align: "left" | "right", faction: string, unitsOwned: string[]) {
  const unit = row();
  const data = { playerData: [{ faction, color: "red", unitsOwned }] } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "defender", units: [unit], unitCount: 1, totalDice: 3, expectedHits: 2, hp: 2 };
  const view: ShipView = {
    ship: { id: "warsun-0", baseType: "warsun", asyncId: "ws", name: "warsun", damaged: false, canSustain: true, unit },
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
        entryKey={`t-0174-${faction}-${unitsOwned.join("-")}-${align}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("dying war suns in the battle window (T-0174)", () => {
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

  const looks = [
    { label: "plain war sun", faction: "letnev", owned: ["warsun"], proto: undefined },
    { label: "Prototype War Sun I", faction: "muaat", owned: ["muaat_warsun"], proto: "1" },
    { label: "Prototype War Sun II", faction: "muaat", owned: ["muaat_warsun2"], proto: "2" },
  ] as const;

  for (const look of looks) {
    it(`a ${look.label} on either side dies with the war sun recipe, not the shared layers`, () => {
      for (const align of ["left", "right"] as const) {
        const c = drawDying(align, look.faction, [...look.owned]);
        const ship = c.querySelector<HTMLElement>("[data-ship-id='warsun-0']")!;
        expect(ship.dataset.death).toBe("warsun");
        expect(ship.dataset.proto).toBe(look.proto);
        expect(ship.className).toContain(warSunDeath.shipClass);
        expect(ship.getAttribute("style")).toContain("--die-delay: 280ms");
        expect(c.querySelector("[data-heavy-death='warsun']")).not.toBeNull();
        expect(c.querySelectorAll("[data-ws-seam]")).toHaveLength(WAR_SUN_SEAMS.length);
        for (const layer of ["data-ws-core", "data-ws-implode", "data-ws-burst"]) {
          expect(c.querySelector(`[${layer}]`), layer).not.toBeNull();
        }
        // None of the dreadnought's layers, none of the shared fireball / smoke / secondary pop.
        expect(c.querySelector("[data-dn-blast], [data-dn-reactor]")).toBeNull();
        expect(ship.innerHTML).not.toMatch(/deathSmoke|chain|explosion/);
        // The Prototype War Sun keeps its corona to falter and draw it into the core.
        expect(c.querySelector("[data-pws-corona]") !== null).toBe(look.proto !== undefined);
      }
    });
  }
});
