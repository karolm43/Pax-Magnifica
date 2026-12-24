import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import styles from "./BattleOverlay.module.css";
import { gateDistance, sunAt, sunRestMs, sunSeenMs, sunsHurry, WAR_SUN } from "./warSunEntry";
import { awaitSuns, type Bolt } from "./useBattleFx";
import type { ShipView } from "./useBattleFx";

// T-0168, T-0904: the war sun comes through its wormhole on the clock of its sound, and every Prototype War Sun
// part stays on the sprite.
const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

/** Every rule body for an exact selector (comma lists split), outside keyframes. */
function bodiesOf(selector: string): string[] {
  const out: string[] = [];
  for (const [, prelude, body] of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (prelude.split(",").map((s) => s.replace(/\s+/g, " ").trim()).includes(selector)) out.push(body);
  }
  return out;
}

describe("T-0904 the scene of the war sun (warSunEntry.ts)", () => {
  const SLOT = 180;
  const gap = gateDistance(SLOT, 600);
  const scene = (from: number, to: number) =>
    Array.from({ length: Math.floor((to - from) / 20) + 1 }, (_, i) => sunAt(from + i * 20, SLOT, gap));

  it("space bends, the wormhole opens, the sun comes out, fires, and the wormhole collapses behind it", () => {
    const { swellMs, openMs, exitMs, gunsMs, shutMs, rushMs, shortMs } = WAR_SUN;
    const order = [swellMs, openMs, sunSeenMs, exitMs, gunsMs, shutMs];
    expect(order).toEqual([...order].sort((a, b) => a - b));
    // The warning ends at 3.3 s: the opening 1.5 s after the last word, the exit 3.7 s after it.
    expect(openMs - 3300).toBe(1500);
    expect(exitMs - 3300).toBe(3700);
    // A hurried scene still shows the whole opening.
    expect(rushMs).toBeLessThanOrEqual(swellMs);
    expect(shortMs).toBeLessThan(swellMs);
  });

  it("grows towards us, passes the opening steadily, and brakes once into its place", () => {
    const rest = sunRestMs(SLOT, gap);
    const way = scene(sunSeenMs, rest + 400);
    way.slice(1).forEach((s, i) => {
      expect(s.x, `${i}`).toBeGreaterThanOrEqual(way[i].x - 1e-6);
      expect(s.scale, `${i}`).toBeGreaterThanOrEqual(way[i].scale - 1e-6);
      // No step at the opening either, where the two halves of its way meet.
      expect(s.x - way[i].x, `${i}`).toBeLessThan(SLOT * 0.012);
      expect(s.scale - way[i].scale, `${i}`).toBeLessThan(0.02);
    });
    const out = scene(WAR_SUN.exitMs, rest);
    out.slice(2).forEach((s, i) => expect(s.x - out[i + 1].x).toBeLessThanOrEqual(out[i + 1].x - out[i].x + 1e-6));
    expect(rest - WAR_SUN.exitMs).toBeGreaterThan(2000);
    expect(way.at(-1)).toMatchObject({ scale: 1, brake: 0 });
    expect(way.at(-1)!.x).toBeCloseTo(0, 6);
  });

  it("the wormhole keeps its distance and stays on the field", () => {
    for (const room of [100, 200, 400, 900]) {
      const d = gateDistance(SLOT, room);
      expect(d).toBeGreaterThanOrEqual(0.3 * SLOT);
      expect(d).toBeLessThanOrEqual(0.85 * SLOT);
      if (room >= SLOT) expect(room - d).toBeGreaterThanOrEqual(0.69 * SLOT);
    }
  });

  it("hides the sun in its slot until it is through; at rest and under reduced motion it is simply there", () => {
    expect(bodiesOf('.formation:not([data-emerged]) .ship[data-base="ws"] .emerge').join(";")).toMatch(/opacity: 0/);
    expect(bodiesOf('.formation:not([data-emerged]) .ship[data-base="ws"] .emerge')).toHaveLength(1);
  });

  it("corona (and its II ring), II gantry/slag and I glare start as its middle is out and end soon after", () => {
    const tracks: Array<[string, string, number]> = [
      [".formation:not([data-emerged]) .ship[data-proto] .corona", "coronaIn", 0],
      ['.formation:not([data-emerged]) .pwsFx[data-pws-fx="2"]::before', "pwsGantry", 0],
      ['.formation:not([data-emerged]) .pwsFx[data-pws-fx="2"]::after', "pwsSlagFall", 200],
      ['.formation:not([data-emerged]) .pwsFx[data-pws-fx="1"]::before', "pwsGlare", 200],
    ];
    for (const [selector, name, after] of tracks) {
      const body = bodiesOf(selector).join(";");
      const m = new RegExp(`${name} ([\\d.]+)s [\\w-]+ (var\\(--emerge-clear\\)|calc\\(var\\(--emerge-clear\\) \\+ ([\\d.]+)s\\))`).exec(body);
      expect(m, name).not.toBeNull();
      expect(Number(m![3] ?? 0) * 1000, name).toBe(after);
      // Before the gate falls (`shutMs` + `shutForMs`), so no entrance is cut.
      expect(WAR_SUN.exitMs + after + Number(m![1]) * 1000, name).toBeLessThanOrEqual(WAR_SUN.shutMs + WAR_SUN.shutForMs);
    }
    expect(bodiesOf(".formation:not([data-emerged]) .ship[data-dying][data-proto] .corona").join(";")).toMatch(/coronaCollapse/);
  });
});

/** User decision 2026-12-24, `docs/plans/battle-flight.md`, point 8. */
describe("T-0904 who may hurry the war sun", () => {
  type Player = Parameters<typeof sunsHurry>[0][number];
  const side = (hasSun: boolean, human: boolean) => (rolled: boolean): Player => ({ hasSun, human, rolled });

  it("only its owner: the opponent rolls first and changes nothing, then the owner's roll counts", () => {
    const [owner, other] = [side(true, true), side(false, true)];
    expect(sunsHurry([owner(false), other(false)])).toBe(false);
    expect(sunsHurry([owner(false), other(true)])).toBe(false);
    expect(sunsHurry([owner(true), other(true)])).toBe(true);
    expect(sunsHurry([owner(true), other(false)])).toBe(true);
    // The place of the sides does not matter.
    expect(sunsHurry([other(true), owner(false)])).toBe(false);
  });

  it("a bot owner rolls at once, so there the human opponent's roll counts; two bots: both", () => {
    const [bot, human] = [side(true, false), side(false, true)];
    expect(sunsHurry([bot(true), human(false)])).toBe(false);
    expect(sunsHurry([bot(false), human(true)])).toBe(true);
    const second = side(false, false);
    expect(sunsHurry([bot(true), second(false)])).toBe(false);
    expect(sunsHurry([bot(true), second(true)])).toBe(true);
  });

  it("suns on both sides wait for every human owner", () => {
    const [a, b, bot] = [side(true, true), side(true, true), side(true, false)];
    expect(sunsHurry([a(true), b(false)])).toBe(false);
    expect(sunsHurry([a(false), b(true)])).toBe(false);
    expect(sunsHurry([a(true), b(true)])).toBe(true);
    expect(sunsHurry([a(true), bot(false)])).toBe(true);
    expect(sunsHurry([a(false), bot(true)])).toBe(false);
  });
});

describe("T-0904 shots and a war sun on its way (awaitSuns)", () => {
  const shot = (from: "left" | "right", baseType: string, delayMs: number): Bolt => ({
    id: `${from}-${baseType}-${delayMs}`, from, baseType, delayMs, hit: true, shot: 0,
  });
  const NONE = { left: false, right: false };

  it("everybody fires on time once the suns are there", () => {
    const bolts = [shot("left", "warsun", 2000), shot("right", "cruiser", 2100)];
    expect(awaitSuns(bolts, { left: 0, right: 0 }, NONE)).toEqual({ bolts, held: [] });
  });

  it("the sun's own shots wait for it, its fleet fires", () => {
    const bolts = [shot("left", "warsun", 2000), shot("left", "warsun", 2150), shot("left", "cruiser", 2060)];
    const { bolts: ready, held } = awaitSuns(bolts, { left: 9000, right: 0 }, NONE);
    expect(ready).toEqual([bolts[2]]);
    expect(held).toEqual([{ until: ["left"], bolts: [{ ...bolts[0], delayMs: 0 }, { ...bolts[1], delayMs: 150 }] }]);
  });

  it("a lone war sun is the only target: the shots at it wait, whoever fires them", () => {
    const bolts = [shot("right", "cruiser", 2000), shot("right", "fighter", 2300)];
    const { bolts: ready, held } = awaitSuns(bolts, { left: 9000, right: 0 }, { left: true, right: false });
    expect(ready).toEqual([]);
    expect(held).toEqual([{ until: ["left"], bolts: [{ ...bolts[0], delayMs: 0 }, { ...bolts[1], delayMs: 300 }] }]);
    // With one more ship beside it they fire at that ship, on time.
    expect(awaitSuns(bolts, { left: 9000, right: 0 }, NONE).bolts).toEqual(bolts);
  });

  it("suns on both sides and nothing else: every shot waits for both", () => {
    const { bolts, held } = awaitSuns(
      [shot("left", "warsun", 2000), shot("right", "warsun", 2000)],
      { left: 9000, right: 9000 },
      { left: true, right: true },
    );
    expect(bolts).toEqual([]);
    expect(held.map((h) => h.until)).toEqual([["left", "right"], ["left", "right"]]);
  });

  it("a sun that is nearly there only delays the shots a little", () => {
    const { bolts, held } = awaitSuns([shot("left", "warsun", 2000)], { left: 2700, right: 0 }, NONE);
    expect(held).toEqual([]);
    expect(bolts[0].delayMs).toBe(2700);
  });
});

const unit = {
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
} as BattleUnit;

/** Box of a 100 px slot at x 0; the emergence layer and everything in it sits `shift` px off it. */
function stubBoxes(shift: number) {
  const emergeClass = styles.emerge;
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    const inEmerge = this.classList.contains(emergeClass) || this.closest(`.${emergeClass}`) !== null;
    const x = inEmerge ? shift : 0;
    return { left: x, top: 0, width: 100, height: 100, right: x + 100, bottom: 100, x, y: 0, toJSON: () => ({}) } as DOMRect;
  });
}

describe("T-0168 --ex: measured on the sprite, not the emergence offset", () => {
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
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it.each(["left", "right"] as const)("a war sun mounted mid-emergence (%s side) puts its parts on the sprite", (align) => {
    stubBoxes(align === "left" ? -93 : 93);
    const side: BattleSide = { faction: "muaat", playerId: "muaat", role: "defender", units: [unit], unitCount: 1, totalDice: 3, expectedHits: 2, hp: 2 };
    const view: ShipView = {
      ship: { id: "warsun-0", baseType: "warsun", asyncId: "ws", name: "warsun", damaged: false, canSustain: true, unit },
      dying: false,
      dieDelay: 0,
      leaving: false,
      justSustained: false,
    };
    const data = { playerData: [{ faction: "muaat", color: "red", unitsOwned: ["muaat_warsun2"] }] } as unknown as GameData;
    const { container } = render(
      <GameDataContext.Provider value={data}>
        <BattleFleet
          side={side}
          views={[view]}
          align={align}
          name="muaat"
          colorAlias="red"
          maxHp={2}
          isWinner={false}
          skipEntry={false}
          retreat={null}
          assigning={false}
          marks={{}}
          onToggle={() => {}}
          entryKey={`t-0168-${align}`}
          kind="space"
          flight={null}
          hold={false}
        />
      </GameDataContext.Provider>,
    );
    const hull = container.querySelector(`.${styles.hull}`) as HTMLElement;
    expect(hull.querySelector("[data-pws-fx]")).not.toBeNull();
    // The 93 px emergence offset cancels out: `.pwsFx` (and the engines) sit on the sprite, not 93 px off it.
    expect(hull.style.getPropertyValue("--ex")).toBe("0.0px");
    expect(hull.style.getPropertyValue("--ey")).toBe("0.0px");
  });
});
