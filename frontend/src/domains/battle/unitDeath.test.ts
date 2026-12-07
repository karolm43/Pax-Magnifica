import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ShipEntity } from "./battleAssign";
import { DIE_STAGGER_MS, DYING_MS, useDyingShips } from "./useBattleFx";

const played = vi.hoisted(() => [] as Array<{ name: string; at: number }>);
vi.mock("./battleSound", () => ({
  playBattleSound: (name: string) => played.push({ name, at: Date.now() }),
}));

const { scheduleGroundDeathSounds } = await import("./GroundDeathFx");

/**
 * T-0165: a destroyed unit goes in one short heavy flash and is gone - in the battle window (ships,
 * fighters, war suns, infantry, mechs) and on the board. No sinking, tumbling or slow fade.
 */

const strip = (css: string) => css.replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
const battleCss = strip(readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8"));
const mapCss = strip(
  readFileSync(resolve(__dirname, "../map/components/UnitStack.module.css"), "utf8"),
);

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

/** Body of the first top-level rule whose selector list is exactly `selector`. */
function rule(css: string, selector: string): string {
  const at = css.indexOf(`\n${selector} {`);
  expect(at, selector).toBeGreaterThanOrEqual(0);
  const open = css.indexOf("{", at);
  return css.slice(open + 1, css.indexOf("}", open));
}

/** End (s) of a `animation: name <dur>s ... calc(<delay>s + var(--die-delay...))` declaration. */
function endOf(body: string): number {
  const m = body.match(/animation:\s*[\w-]+\s+([\d.]+)s[^;]*calc\(([\d.]+)s \+ var\(--die-delay/);
  expect(m, body).not.toBeNull();
  return Number(m![1]) + Number(m![2]);
}

const lastReducedMotion = () => {
  const blocks = battleCss.split("@media (prefers-reduced-motion: reduce)");
  return blocks[blocks.length - 1];
};

const FLASH_OUT = [
  ".overlay[data-kind] .formation .ship[data-dying][data-side][data-base] .hull",
  ".ship[data-dying] .pips",
  ".ship[data-dying] .unitTag",
  ".ship[data-dying] .markBadge",
];

describe("unit death in the battle window (T-0165)", () => {
  it("the sprite flashes out without moving: no translate, rotate or scale in the keyframes", () => {
    const body = keyframes(battleCss, "unitFlashOut");
    expect(body).not.toMatch(/transform|translate|rotate|scale/);
    expect(body).toMatch(/56%,\s*100% \{\s*opacity: 0;/);
  });

  it("the old falling / sinking / debris recipes are gone", () => {
    for (const name of ["shipDie", "infantryFall", "mechDie", "debrisFly", "lightFlash"]) {
      expect(battleCss, name).not.toContain(`@keyframes ${name} `);
    }
    expect(battleCss).not.toMatch(/\.(debris|lightFlash)\b/);
  });

  it("every unit kind flashes out at the hit (1.1 s + stagger) with one selector list", () => {
    const body = rule(battleCss, FLASH_OUT.join(",\n"));
    // T-0173: a heavy-death recipe may move the flash-out (`--death-hull-at`); the default is the hit.
    expect(body).toMatch(
      /animation: unitFlashOut 0\.2s ease-out calc\(var\(--death-hull-at, 1\.1s\) \+ var\(--die-delay, 0ms\)\) both/,
    );
  });

  it("DYING_MS equals the end of the last death layer (the smoke puff)", () => {
    const ends = [
      endOf(rule(battleCss, ".explosion")),
      endOf(rule(battleCss, ".explosion::before")),
      endOf(rule(battleCss, ".explosion::after")),
      endOf(rule(battleCss, ".deathSmoke")),
      endOf(rule(battleCss, ".chain")),
    ];
    // Heavy hulls hold the fireball and the ring a beat longer: 0.7 s / 0.75 s.
    const heavy = rule(battleCss, ".ship[data-heavy] .explosion");
    const heavyRing = rule(battleCss, ".ship[data-heavy] .explosion::after");
    expect(heavy).toMatch(/animation-duration: 0\.7s/);
    expect(heavyRing).toMatch(/animation-duration: 0\.75s/);
    ends.push(1.1 + 0.7, 1.12 + 0.75);
    expect(Math.round(Math.max(...ends) * 1000)).toBe(DYING_MS);
    expect(Math.round(endOf(rule(battleCss, ".deathSmoke")) * 1000)).toBe(DYING_MS);
  });

  it("reduced motion: the last block stops the flash-out with the same selectors and hides the unit", () => {
    const last = lastReducedMotion();
    const at = last.indexOf(FLASH_OUT.join(",\n  "));
    expect(at).toBeGreaterThan(0);
    const body = last.slice(last.indexOf("{", at) + 1, last.indexOf("}", at));
    expect(body).toMatch(/animation: none;/);
    expect(body).toMatch(/visibility: hidden;/);
  });

  it("useDyingShips keeps a destroyed unit for DYING_MS plus its stagger, then drops it", () => {
    vi.useFakeTimers();
    const ship = (id: string) => ({ id, baseType: "cruiser", damaged: false }) as unknown as ShipEntity;
    const { result, rerender } = renderHook(({ ships }) => useDyingShips(ships), {
      initialProps: { ships: [ship("a"), ship("b"), ship("c")] },
    });
    rerender({ ships: [ship("c")] });
    expect(result.current.filter((v) => v.dying).map((v) => v.dieDelay)).toEqual([0, DIE_STAGGER_MS]);
    act(() => void vi.advanceTimersByTime(DYING_MS + DIE_STAGGER_MS - 1));
    expect(result.current.some((v) => v.dying)).toBe(true);
    act(() => void vi.advanceTimersByTime(1));
    expect(result.current.map((v) => v.ship.id)).toEqual(["c"]);
    vi.useRealTimers();
  });
});

describe("ground death sounds at the flash (T-0165)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    played.length = 0;
  });
  afterEach(() => vi.useRealTimers());

  it("infantry: one cry at the hit, no body fall; mech: one ground blast, no collapse", () => {
    const start = Date.now();
    scheduleGroundDeathSounds("infantry", 0, 280);
    scheduleGroundDeathSounds("mech", 0, 0);
    vi.advanceTimersByTime(5000);
    expect(played.map((p) => [p.name, p.at - start])).toEqual([
      ["groundBlast", 1100],
      ["infantryDeath", 1380],
    ]);
  });
});

describe("unit removal on the board (T-0165)", () => {
  it("flashes and is gone: no tumble, no shrink", () => {
    const body = keyframes(mapCss, "mapUnitRemoved");
    expect(body).not.toMatch(/scale|--map-tumble/);
    for (const t of body.match(/transform:[^;]*/g) ?? []) {
      expect(t).toMatch(/^transform: translate\(-50%, -50%\) rotate\(var\(--map-start-rotation, 0deg\)\)$/);
    }
    expect(body).toMatch(/56%,\s*100% \{\s*opacity: 0;/);
    expect(mapCss).toMatch(/mapUnitRemoved 360ms ease-out/);
  });
});
