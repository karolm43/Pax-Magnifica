import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { StrictMode, type ComponentProps } from "react";
import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import {
  ARRIVE_LEAD_MS,
  DEFENDER_FX_AT_MS,
  DEFENDER_HOLD_MS,
  DROP_INDEX_MS,
  DROP_MS,
  DROP_RANK_MS,
  DROP_START_MS,
  FLY_MS,
  FX_TAIL_MS,
  GROUND_FX_MS,
  HEAVY_FLY_MS,
  HEAVY_LAND_MS,
  MARGIN_MS,
  TOUCHDOWN_MS,
  arriveSoundMs,
  entryTimes,
  type EntryShip,
} from "./fleetEntry";
import type { Sides } from "./flightMath";
import { sunSeenMs, WAR_SUN } from "./warSunEntry";
import { Flight } from "./flightBody";
import { FlightDirector } from "./flightDirector";
import type { ShipView } from "./useBattleFx";
import { BattleFleet, resetFleetEntries } from "./BattleFleet";

const sounds = vi.hoisted(() => {
  // What the page left in the tab before the reload; `BattleFleet` reads it when it is loaded.
  sessionStorage.setItem("battle:arrived", JSON.stringify(["t-0904-reload"]));
  return { play: vi.fn(), sun: vi.fn(), stopSun: vi.fn(), has: vi.fn(() => Promise.resolve(true)), paint: vi.fn() };
});
vi.mock("./battleSound", async (original) => ({
  ...(await original<typeof import("./battleSound")>()),
  playBattleSound: sounds.play,
  preloadBattleSounds: () => {},
  hasWarSunArrival: sounds.has,
  playWarSunArrival: sounds.sun,
  stopWarSunArrival: sounds.stopSun,
}));
// jsdom has no canvas.
vi.mock("./wormholeArt", async (original) => ({
  ...(await original<typeof import("./wormholeArt")>()),
  paintWell: sounds.paint,
  paintRim: () => {},
  paintStream: () => {},
  paintLens: () => {},
}));

/** T-0160, T-0904: one continuous fly-in, faction entrances on arrival, no dead pause before the fleet moves. */

const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const fleetSource = readFileSync(resolve(__dirname, "BattleFleet.tsx"), "utf8");
const noComments = css.replace(/\/\*[\s\S]*?\*\//g, "");

const ship = (asyncId: string, rank: number, phase = 0.5, index = 0): EntryShip => ({
  id: `${asyncId}-${rank}-${index}`,
  asyncId,
  rank,
  index,
  phase,
});
const many = (asyncId: string, rank: number, n: number) => Array.from({ length: n }, (_, i) => ship(asyncId, rank, (i * 0.37) % 1, i));

describe("entry timeline (fleetEntry.ts)", () => {
  it("fighters and escorts come first, then every capital ship on its own; all in place after about 8 s", () => {
    const fleet = [...many("ff", 0, 12), ...many("dd", 1, 3), ...many("ca", 2, 3), ...many("cv", 3, 2), ...many("dn", 4, 3), ship("fs", 5)];
    const { of, landMs, enterMs, empty } = entryTimes(fleet, "space", true);
    const land = (id: string) => fleet.filter((s) => s.asyncId === id).map((s) => of.get(s.id)!.land);
    const light = [...land("ff"), ...land("dd"), ...land("ca")];
    const heavy = [...land("cv"), ...land("dn"), ...land("fs")];
    expect(Math.max(...light)).toBeLessThan(Math.min(...heavy));
    // One by one: nobody lands together with another capital ship.
    heavy.slice(1).forEach((t, i) => expect(t - heavy[i]).toBeGreaterThan(400));
    expect([heavy[0], heavy.at(-1)]).toEqual([...HEAVY_LAND_MS]);
    expect(landMs).toBe(HEAVY_LAND_MS[1]);
    // The longest faction entrance ends `FX_TAIL_MS` after the landing, then one margin frame.
    expect(enterMs).toBe(landMs! + FX_TAIL_MS + MARGIN_MS);
    expect(empty).toBe(false);
    for (const { from, land } of of.values()) {
      expect(from).toBeGreaterThanOrEqual(0);
      expect(land).toBeGreaterThan(from);
    }
  });

  it("fighters set out pair by pair, never as one block, and a big swarm takes no longer", () => {
    const from = (n: number) => {
      const fleet = many("ff", 0, n);
      const { of } = entryTimes(fleet, "space", true);
      return fleet.map((s) => of.get(s.id)!.from);
    };
    const few = from(8);
    expect(new Set(few).size).toBe(8);
    expect(few[6] - few[0]).toBeGreaterThan(500);
    expect(Math.max(...from(24))).toBeLessThan(1800);
  });

  it("a capital ship brakes longer than an escort", () => {
    const { of } = entryTimes([ship("ca", 0), ship("dn", 1)], "space", true);
    const [ca, dn] = [...of.values()].map(({ from, land }) => land - from);
    expect(ca).toBeLessThanOrEqual(FLY_MS);
    expect(dn).toBe(HEAVY_FLY_MS);
  });

  it("with a war sun the other ships are in place before it leaves its wormhole", () => {
    const fleet = [ship("dd", 0, 0.3), ship("ws", 1), ...many("dn", 1, 5)];
    const times = entryTimes(fleet, "space", true);
    expect(times.of.has("ws-1-0")).toBe(false);
    expect(times.landMs).toBeLessThanOrEqual(WAR_SUN.exitMs - 500);
  });

  it("a war sun alone: nobody else flies in, and it brings its own sound", () => {
    const times = entryTimes([ship("ws", 0)], "space", true);
    expect(times).toEqual({ of: new Map(), landMs: null, enterMs: 0, empty: false });
    expect(arriveSoundMs(times)).toBeNull();
  });

  it("an empty side has nothing to land: no entrance and no heavy settle out of nowhere", () => {
    for (const [kind, attacker] of [
      ["space", true],
      ["space", false],
      ["ground", true],
      ["ground", false],
    ] as const) {
      const times = entryTimes([], kind, attacker);
      expect(times.empty).toBe(true);
      expect(arriveSoundMs(times)).toBeNull();
    }
    // In space nobody flies in at all (ground still reports its nominal drop time).
    const space = entryTimes([], "space", true);
    expect(space.landMs).toBeNull();
    expect(space.enterMs).toBe(0);
  });

  it("ground: the attacker waits for the last drop and its look, the defender only for its looks", () => {
    const drop = entryTimes([ship("gf", 0, 0, 0), ship("gf", 0, 0, 2), ship("mf", 1, 0, 0)], "ground", true);
    // Last drop: rank 0 index 2 (0.5 + 0.14 s) vs rank 1 index 0 (0.5 + 0.35 s); the look ends
    // `TOUCHDOWN_MS` (90 % of the fall) + 1.6 s later.
    expect(drop.enterMs).toBe(
      DROP_START_MS + DROP_RANK_MS + TOUCHDOWN_MS + GROUND_FX_MS + MARGIN_MS,
    );
    // Defender: looks start at 0.5 s and last 1.6 s; `groundHold` (0.9 s) is already over by then.
    expect(entryTimes([ship("gf", 0)], "ground", false).enterMs).toBe(
      DEFENDER_FX_AT_MS + GROUND_FX_MS + MARGIN_MS,
    );
  });

  it("the settle sound follows the computed landing", () => {
    const times = entryTimes([ship("ff", 0, 0), ship("dn", 3, 1)], "space", true);
    expect(arriveSoundMs(times)).toBe(times.landMs! - ARRIVE_LEAD_MS);
    expect(fleetSource).not.toMatch(/at\(4500/);
    expect(fleetSource).not.toMatch(/ENTRY_MS|ENTRY_WS_MS/);
  });
});

/** Keyframe stops of one `@keyframes` block: `[selector, body]`. */
function keyframes(name: string): Array<[string, string]> {
  const start = noComments.indexOf(`@keyframes ${name} {`);
  expect(start).toBeGreaterThan(-1);
  let depth = 0;
  let end = start;
  for (let i = noComments.indexOf("{", start); i < noComments.length; i += 1) {
    if (noComments[i] === "{") depth += 1;
    else if (noComments[i] === "}" && (depth -= 1) === 0) {
      end = i;
      break;
    }
  }
  const body = noComments.slice(noComments.indexOf("{", start) + 1, end);
  return [...body.matchAll(/([\d%,\s]+)\{([^}]*)\}/g)].map((m) => [m[1].trim(), m[2]]);
}

describe("fleetEntry constants against the CSS", () => {
  // A retime in `BattleOverlay.module.css` must fail here: the timeline in `fleetEntry.ts` is a
  // copy of these numbers and the two must never drift apart.
  const seconds = (re: RegExp, what: string): number => {
    const m = noComments.match(re);
    expect(m, `CSS rule not found: ${what}`).not.toBeNull();
    return Number(m![1]) * 1000;
  };

  it("ground drop: fall, start, rank/index stagger and the touchdown stop", () => {
    const rule = noComments.match(
      /animation: groundDrop ([\d.]+)s[^;]*calc\(([\d.]+)s \+ var\(--rank, 0\) \* ([\d.]+)s \+ var\(--i, 0\) \* ([\d.]+)s\)/,
    );
    expect(rule, "groundDrop animation").not.toBeNull();
    expect(Number(rule![1]) * 1000).toBe(DROP_MS);
    expect(Number(rule![2]) * 1000).toBe(DROP_START_MS);
    expect(Number(rule![3]) * 1000).toBe(DROP_RANK_MS);
    expect(Number(rule![4]) * 1000).toBe(DROP_INDEX_MS);
    // The hull meets the ground on the 90 % stop (`translateY(0)`), not on the last frame.
    const touchdown = keyframes("groundDrop").find(
      ([at, body]) => at === "90%" && /translateY\(0\)/.test(body),
    );
    expect(touchdown).toBeDefined();
    expect(TOUCHDOWN_MS).toBe((DROP_MS * 9) / 10);
    // The entrance looks start a hair earlier (`--inf-at` = drop start + 1 s).
    expect(seconds(/\.formation\[data-formation="left"\] \.infFx \{\s*--inf-at: calc\(([\d.]+)s/, "attacker --inf-at"))
      .toBe(DROP_START_MS + 1000);
  });

  it("ground hold and looks: 0.9 s hold, defender looks at 0.5 s, the 1.6 s peel", () => {
    expect(seconds(/animation: groundHold ([\d.]+)s/, "groundHold")).toBe(DEFENDER_HOLD_MS);
    expect(seconds(/\.infFx \{\s*--inf-at: ([\d.]+)s;/, "defender --inf-at")).toBe(DEFENDER_FX_AT_MS);
    expect(seconds(/\.pdFx \{\s*--pd-at: ([\d.]+)s;/, "defender --pd-at")).toBe(DEFENDER_FX_AT_MS);
    expect(seconds(/animation: pdPeel ([\d.]+)s/, "pdPeel")).toBe(GROUND_FX_MS);
  });

});

describe("fleetFly CSS (one continuous move)", () => {
  it("has no intermediate positional keyframe and no close-order offset", () => {
    const stops = keyframes("fleetFly");
    const positional = stops.filter(([, body]) => /transform|translate/.test(body)).map(([at]) => at);
    expect(positional).toEqual(["0%", "100%"]);
    expect(css).not.toContain("--gather");
    expect(fleetSource).not.toContain("--gather");
  });

  it("brakes on one curve without overshoot, timed from the shared wave anchor", () => {
    const rule = noComments.match(
      /\.formation:not\(\[data-entered\]\) \.ship:not\(\[data-base="ws"\]\) \{\s*animation: fleetFly ([\d.]+)s cubic-bezier\(([^)]*)\) var\(--fly-at\) both;/,
    );
    expect(rule).not.toBeNull();
    expect(Number(rule![1]) * 1000).toBe(FLY_MS);
    const [x1, y1, x2, y2] = rule![2].split(",").map(Number);
    for (const v of [x1, y1, x2, y2]) {
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
    }
    // The CSS anchor carries the same number as `fleetEntry.ts`; the landing itself is set per ship.
    expect(noComments).toContain(`--fly-at: calc(var(--arrive-at) - ${FLY_MS / 1000}s);`);
    expect(noComments).toContain(`--arrive-at: ${FLY_MS / 1000}s;`);
    expect(fleetSource).toMatch(/"--arrive-at": `\$\{Math\.round\(landMs\)\}ms`/);
  });

  it("times every faction entrance from the arrival anchor, never from the wave start", () => {
    const anchors = [...noComments.matchAll(/--(sdn|dd|ca|exo|hcf)-at:\s*([^;]+);/g)];
    expect(anchors.map((m) => m[1]).sort()).toEqual(["ca", "dd", "exo", "hcf", "sdn", "sdn"]);
    for (const [, , value] of anchors) expect(value).toMatch(/var\(--arrive-at\)/);
    // The engine entrances (ignite, array wake, II lock, burn-down) use the anchor directly.
    for (const name of ["sdnIgnite", "sdnArrayWake", "exoLock", "cvBurnDown"]) {
      expect(noComments).toMatch(new RegExp(`animation: ${name} [^;]*var\\(--arrive-at\\)`));
    }
  });

  it("gives the war sun its own emergence gate", () => {
    for (const sel of [
      '.formation:not([data-emerged]) .ship[data-base="ws"] .emerge',
      ".formation:not([data-emerged]) .ship[data-proto] .corona",
      '.formation:not([data-emerged]) .pwsFx[data-pws-fx="1"]::before',
    ]) {
      expect(noComments).toContain(sel);
    }
    expect(noComments).not.toMatch(/:not\(\[data-entered\]\)[^{,]*(\.emerge|\.pwsFx|data-proto\] \.corona)/);
  });

  it("nobody is seen, and no entrance runs, before the window is built", () => {
    expect(noComments).toMatch(/\.formation:not\(\[data-started\]\) \.ship \{\s*visibility: hidden;/);
    expect(noComments).toMatch(/\.formation:not\(\[data-started\]\) \*,[^{]*\{\s*animation-play-state: paused !important;/);
  });

  it("stops the fly-in and the emergence in the last reduced-motion block (same selector, later)", () => {
    const blocks = noComments.split("@media (prefers-reduced-motion: reduce)");
    const last = blocks[blocks.length - 1];
    const stop = last.match(/([^{}]+)\{\s*animation: none;\s*\}\s*\}\s*$/);
    expect(stop).not.toBeNull();
    const selectors = stop![1].split(",").map((s) => s.replace(/\s+/g, " ").trim());
    expect(selectors).toEqual([
      '.formation:not([data-entered]) .ship:not([data-base="ws"])',
      ".formation:not([data-emerged]) .ship[data-proto] .corona",
    ]);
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

const view = (baseType: string, asyncId: string, n: number): ShipView => {
  const unit = row(baseType, asyncId);
  return {
    ship: { id: `${baseType}-${n}`, baseType, asyncId, name: baseType, damaged: false, canSustain: false, unit },
    dying: false,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  };
};

type More = Partial<ComponentProps<typeof BattleFleet>>;
function drawFleet(views: ShipView[], key: string, skipEntry = false, strict = false, more: More = {}) {
  const draw = (sunsRush: boolean) => (
    <GameDataContext.Provider value={NO_PLAYERS}>
      <BattleFleet {...propsOf(views, key, skipEntry)} {...more} sunsRush={sunsRush} />
    </GameDataContext.Provider>
  );
  const wrapper = strict ? StrictMode : undefined;
  const { rerender, ...rest } = render(draw(more.sunsRush ?? false), { wrapper });
  return { ...rest, rush: () => rerender(draw(true)) };
}
const NO_PLAYERS = { playerData: [] } as unknown as GameData;
function propsOf(views: ShipView[], entryKey: string, skipEntry: boolean): ComponentProps<typeof BattleFleet> {
  const side: BattleSide = {
    faction: "letnev",
    playerId: "p1",
    role: "attacker",
    units: views.map((v) => v.ship.unit),
    unitCount: views.length,
    totalDice: views.length,
    expectedHits: 1,
    hp: views.length,
  };
  return {
    side,
    views,
    align: "left",
    name: "Letnev",
    colorAlias: "purple",
    maxHp: views.length,
    isWinner: false,
    skipEntry,
    retreat: null,
    assigning: false,
    marks: {},
    onToggle: () => {},
    entryKey,
    kind: "space",
    flight: null,
    hold: false,
  };
}

const formation = () =>
  screen.getByRole("region", { name: /Attacker/ }).querySelector<HTMLElement>("[data-formation]")!;

describe("a reload in the middle of the entrance", () => {
  it("finds the fleet in formation: no flight, no wormhole, no sound", () => {
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
    drawFleet([view("destroyer", "dd", 0), view("warsun", "ws", 0)], "t-0904-reload");
    for (const gate of ["data-started", "data-entered", "data-emerged"]) expect(formation()).toHaveAttribute(gate);
    expect(document.querySelectorAll("[data-gate]")).toHaveLength(0);
    expect(sounds.sun).not.toHaveBeenCalled();
    expect(sounds.play).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe("BattleFleet entrance gates", () => {
  beforeEach(() => {
    // `performance` too: the gates compare the moment of the arrival with `performance.now()`.
    vi.useFakeTimers({
      toFake: ["setTimeout", "clearTimeout", "performance", "requestAnimationFrame", "cancelAnimationFrame"],
    });
    for (const f of Object.values(sounds)) f.mockClear();
    resetFleetEntries();
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
    vi.stubGlobal("CSS", { escape: (text: string) => text });
    Object.defineProperty(HTMLElement.prototype, "offsetWidth", { configurable: true, get: () => 100 });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    Reflect.deleteProperty(HTMLElement.prototype, "offsetWidth");
    Reflect.deleteProperty(Element.prototype, "animate");
  });
  const recordAnimations = () => {
    const played: Animation[] = [];
    const value = () => {
      const a = { startTime: 0, playbackRate: 1, cancel: () => {} } as unknown as Animation;
      played.push(a);
      return a;
    };
    Object.defineProperty(Element.prototype, "animate", { configurable: true, value });
    return played;
  };
  /** Short steps, as frames come: effects run in between. The promise of the sound list resolves too. */
  const pass = async (ms: number) => {
    for (let t = 0; t < ms; t += 50) {
      await act(() => {
        vi.advanceTimersByTime(50);
        return Promise.resolve();
      });
    }
  };
  const played = (name: string) => sounds.play.mock.calls.filter(([n]) => n === name);
  /** The window counts as built after a few short frames; then the fleet sets out. */
  const BUILT_MS = 350;

  it("the fleet waits unseen until the window is built, then it sets out", async () => {
    drawFleet([view("destroyer", "dd", 0)], "t-0904-start");
    expect(formation()).not.toHaveAttribute("data-started");
    await pass(BUILT_MS);
    expect(formation()).toHaveAttribute("data-started");
    expect(formation()).not.toHaveAttribute("data-entered");
    expect(played("fleetEnter")).toHaveLength(1);
  });

  it("with a war sun: ordinary ships come alive at their landing, the war sun after its wormhole", async () => {
    drawFleet([view("destroyer", "dd", 0), view("warsun", "ws", 0)], "t-0160-ws");
    const f = formation();
    await pass(BUILT_MS + 3400);
    expect(f).not.toHaveAttribute("data-entered");
    await pass(1200);
    expect(f).toHaveAttribute("data-entered");
    expect(f).not.toHaveAttribute("data-emerged");
    await pass(WAR_SUN.shutMs + WAR_SUN.shutForMs - 5100);
    expect(f).not.toHaveAttribute("data-emerged");
    await pass(1400);
    expect(f).toHaveAttribute("data-emerged");
    expect(sounds.sun).toHaveBeenCalledTimes(1);
  });

  it("the roll that counts moves scene and sound to the opening at once; the sun is there 6 s later", async () => {
    const { rush } = drawFleet([view("warsun", "ws", 0)], "t-0904-rush");
    await pass(BUILT_MS + 1000);
    rush();
    await pass(50);
    expect(sounds.sun).toHaveBeenCalledTimes(2);
    // The clock of the sound: its zero lies `rushMs` in the past now.
    expect(performance.now() - sounds.sun.mock.calls[1][0]).toBeCloseTo(WAR_SUN.rushMs + 50, -2);
    await pass(WAR_SUN.shutMs + WAR_SUN.shutForMs - WAR_SUN.rushMs + 300);
    expect(formation()).toHaveAttribute("data-emerged");
  });

  it("scene and sound stay on one clock after a rush: the exit meets the loudest moment", async () => {
    const played = recordAnimations();
    const sunsAt: Sides<number> = { left: 0, right: 0 };
    const { rush } = drawFleet([view("warsun", "ws", 0)], "t-0904-clock", false, false, { sunsAt });
    await pass(BUILT_MS + 1000);
    played.length = 0;
    rush();
    const zero = sounds.sun.mock.lastCall![0] as number;
    expect(performance.now() - zero).toBeCloseTo(WAR_SUN.rushMs, 0);
    expect(sunsAt.left).toBeCloseTo(zero + WAR_SUN.gunsMs, 0);
    // The way of the hull is laid first: from its first glimpse on, at the speed of the sound.
    expect(played[0].startTime).toBeCloseTo(zero + sunSeenMs, 0);
    expect(played.every((a) => a.playbackRate === 1)).toBe(true);
  });

  /** Hide and Return within 300 ms, `ms` after the window was built; `sunsRush` = the dice are thrown then. */
  const hideAndReturn = async (fleet: ShipView[], key: string, ms: number, sunsRush = false) => {
    const played = recordAnimations();
    const sunsAt: Sides<number> = { left: 0, right: 0 };
    const first = drawFleet(fleet, key, false, false, { sunsAt });
    await pass(BUILT_MS + ms);
    if (sunsRush) first.rush();
    const before = {
      zero: sounds.sun.mock.lastCall?.[0] as number | undefined,
      due: sunsAt.left,
      entered: formation().hasAttribute("data-entered"),
      emerged: formation().hasAttribute("data-emerged"),
    };
    first.unmount();
    expect(sunsAt.left).toBe(0);
    vi.advanceTimersByTime(250);
    played.length = 0;
    for (const f of [sounds.sun, sounds.stopSun, sounds.play, sounds.paint]) f.mockClear();
    const { unmount } = drawFleet(fleet, key, false, false, { sunsAt, sunsRush });
    return { played, sunsAt, before, unmount };
  };
  const withSun = [view("destroyer", "dd", 0), view("warsun", "ws", 0)];

  it.each([
    ["in the first second", 300, false, false],
    ["with the wormhole open and the other ships in place", WAR_SUN.openMs + 600, true, false],
    ["during a rush", 1000, false, true],
  ])("hidden and opened again %s: the scene goes on with its old clock", async (_, ms, entered, sunsRush) => {
    const { played, sunsAt, before, unmount } = await hideAndReturn(withSun, `t-0904-return-${ms}`, ms, sunsRush);
    expect(before).toMatchObject({ entered, emerged: false });
    await pass(50);
    expect(formation()).not.toHaveAttribute("data-emerged");
    expect(document.querySelectorAll("[data-gate]")).toHaveLength(2);
    // Sound, picture and shots count from the same moment as before.
    expect(sounds.sun.mock.calls).toEqual([[before.zero]]);
    expect(played[0].startTime).toBe(before.zero! + sunSeenMs);
    expect(sunsAt.left).toBe(before.due);
    expect(sounds.stopSun).not.toHaveBeenCalled();
    await pass(before.zero! + WAR_SUN.shutMs + WAR_SUN.shutForMs + 2500 - performance.now());
    expect(sounds.paint).toHaveBeenCalledTimes(1);
    expect(sounds.sun).toHaveBeenCalledTimes(1);
    expect(formation()).toHaveAttribute("data-emerged");
    unmount();
    expect(sounds.stopSun).toHaveBeenCalledTimes(1);
  });

  it("hidden and opened again right after its normal end: the sun is simply there", async () => {
    const { played, sunsAt, before, unmount } = await hideAndReturn(withSun, "t-0904-return-end", 14_000);
    expect(before).toMatchObject({ entered: true, emerged: true });
    // From the first picture on.
    for (const gate of ["data-started", "data-entered", "data-emerged"]) expect(formation()).toHaveAttribute(gate);
    await pass(3000);
    expect(document.querySelectorAll("[data-gate]")).toHaveLength(0);
    expect(played).toEqual([]);
    expect(sunsAt.left).toBe(0);
    unmount();
    for (const f of [sounds.sun, sounds.stopSun, sounds.play, sounds.paint]) expect(f).not.toHaveBeenCalled();
  });

  it("without a war sun, too: the fleet stands in formation", async () => {
    const { before } = await hideAndReturn([view("dreadnought", "dn", 0)], "t-0904-return-plain", 10_000);
    expect(before.entered).toBe(true);
    expect(formation()).toHaveAttribute("data-entered");
    await pass(1000);
    expect(sounds.play).not.toHaveBeenCalled();
  });

  it("without a flight director the shots learn when the sun is there, too", async () => {
    const sunsAt: Sides<number> = { left: 0, right: 0 };
    const { unmount } = drawFleet([view("warsun", "ws", 0)], "t-0904-due", false, false, { sunsAt, flight: null });
    await pass(BUILT_MS);
    expect(sunsAt.left - performance.now()).toBeGreaterThan(WAR_SUN.gunsMs - BUILT_MS);
    expect(sunsAt.right).toBe(0);
    unmount();
    expect(sunsAt.left).toBe(0);
  });

  it("the director knows the ships when the sun stages: they make room and it knows the ride, on the first mount", async () => {
    // The list of sounds never comes: it would stage a second time.
    sounds.has.mockReturnValueOnce(new Promise(() => {}));
    const at: Record<string, number> = { warsun: 100, dreadnought: 260 };
    const layout = [
      vi.spyOn(HTMLElement.prototype, "offsetParent", "get").mockImplementation(function (this: HTMLElement) {
        return this.parentElement;
      }),
      vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockImplementation(function (this: HTMLElement) {
        return this.dataset.shipId ? at[this.dataset.shipBase!] : 0;
      }),
    ];
    const dodge = vi.spyOn(Flight.prototype, "dodge");
    const field = document.createElement("div");
    document.body.append(field);
    const director = new FlightDirector();
    director.attach(field);
    const { container } = drawFleet([view("dreadnought", "dn", 0), view("warsun", "ws", 0)], "t-0904-first", false, false, { flight: director });
    await pass(BUILT_MS);
    expect(dodge).toHaveBeenCalled();
    // At the first glimpse the sun is still far behind its place.
    const sun = container.querySelector("[data-base=ws]")!;
    const [before, after] = [WAR_SUN.openMs, WAR_SUN.shutMs + 4000].map((ms) => director.locate(sun, ms)!.x);
    expect(after - before).toBeGreaterThan(30);
    director.detach();
    field.remove();
    dodge.mockRestore();
    layout.forEach((spy) => spy.mockRestore());
  });

  it("the CSS entrances, the flight and the settle sound run on one clock, also after a quick second mount", async () => {
    const heard: number[] = [];
    sounds.play.mockImplementation((name: string) => name === "arriveHeavy" && heard.push(performance.now()));
    const fleet = [view("fighter", "ff", 0), view("dreadnought", "dn", 0)];
    const landing = () =>
      performance.now() + parseFloat(document.querySelector<HTMLElement>("[data-base=dn]")!.style.getPropertyValue("--arrive-at"));
    const first = drawFleet(fleet, "t-0904-lead");
    while (!formation().hasAttribute("data-started")) await pass(50);
    // The CSS clock runs from here on.
    const lands = landing();
    await pass(1000);
    first.unmount();
    vi.advanceTimersByTime(100);
    drawFleet(fleet, "t-0904-lead");
    expect(Math.abs(landing() - lands)).toBeLessThan(60);
    await pass(HEAVY_LAND_MS[0] + 500);
    expect(heard).toHaveLength(1);
    expect(Math.abs(lands - ARRIVE_LEAD_MS - heard[0])).toBeLessThan(60);
    sounds.play.mockReset();
  });

  it("a roll in the middle of the opening changes nothing: no second opening, no second sound", async () => {
    const { rush } = drawFleet([view("warsun", "ws", 0)], "t-0904-mid");
    await pass(BUILT_MS + WAR_SUN.openMs + 600);
    const gates = document.querySelectorAll("[data-gate]");
    rush();
    await pass(50);
    expect(sounds.sun).toHaveBeenCalledTimes(1);
    expect([...document.querySelectorAll("[data-gate]")]).toEqual([...gates]);
    await pass(WAR_SUN.shutMs - WAR_SUN.openMs);
    expect(formation()).not.toHaveAttribute("data-emerged");
    await pass(1500);
    expect(formation()).toHaveAttribute("data-emerged");
  });

  it("StrictMode: no ship, wormhole or sound twice, and nothing is left running", async () => {
    const { unmount, container } = drawFleet([view("destroyer", "dd", 0), view("warsun", "ws", 0)], "t-0904-strict", false, true);
    await pass(BUILT_MS + 6000);
    expect(container.querySelectorAll("[data-ship-id]")).toHaveLength(2);
    // The two halves of one wormhole.
    expect(container.querySelectorAll("[data-gate]")).toHaveLength(2);
    expect(played("fleetEnter")).toHaveLength(1);
    expect(played("arrive").length + played("arriveHeavy").length).toBe(1);
    expect(sounds.sun).toHaveBeenCalledTimes(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("without a war sun the settle sound follows the landing", async () => {
    drawFleet([view("fighter", "ff", 0), view("dreadnought", "dn", 0)], "t-0160-plain");
    const f = formation();
    expect(f).toHaveAttribute("data-emerged");
    await pass(BUILT_MS + HEAVY_LAND_MS[0] - 600);
    expect(played("arriveHeavy")).toHaveLength(0);
    await pass(1300);
    expect(f).toHaveAttribute("data-entered");
    expect(played("arriveHeavy")).toHaveLength(1);
  });

  it("reduced motion: the fleet and the war sun stand in their places at once, without a wormhole", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: () => {}, removeEventListener: () => {} }));
    const { container } = drawFleet([view("destroyer", "dd", 0), view("warsun", "ws", 0)], "t-0904-reduced");
    expect(formation()).toHaveAttribute("data-started");
    expect(formation()).toHaveAttribute("data-emerged");
    await pass(3000);
    expect(container.querySelectorAll("[data-gate]")).toHaveLength(0);
    expect(sounds.sun).not.toHaveBeenCalled();
  });

  it("the rank sway starts from rest and every rank has its own phase", () => {
    drawFleet(
      [
        view("fighter", "ff", 0),
        view("destroyer", "dd", 0),
        view("cruiser", "ca", 0),
        view("carrier", "cv", 0),
        view("dreadnought", "dn", 0),
        view("flagship", "fs", 0),
      ],
      "t-0160-sway",
    );
    // One rank = `RANK` 0..5: 0.65 s apart, six distinct phases up to 3.25 s (`rankCruise` 16 s).
    const delays = [...formation().children].map((r) =>
      (r as HTMLElement).style.getPropertyValue("--cruise-delay"),
    );
    expect(delays).toEqual(["0s", "0.65s", "1.3s", "1.95s", "2.6s", "3.25s"]);
    for (const d of delays) expect(d).not.toMatch(/^-/);
  });

  it("skipEntry: a battle already under way opens with both gates down at once", () => {
    drawFleet([view("fighter", "ff", 0), view("warsun", "ws", 0)], "t-0160-skip", true);
    const f = formation();
    // Late open (the first volley already happened): no wave and no emergence is played.
    expect(f).toHaveAttribute("data-entered");
    expect(f).toHaveAttribute("data-emerged");
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(f).toHaveAttribute("data-entered");
  });

  it("a remount after the window was hidden (> 300 ms) does not fly the fleet in again", async () => {
    const fleet = [view("fighter", "ff", 0), view("warsun", "ws", 0)];
    const first = drawFleet(fleet, "t-0160-remount");
    expect(formation()).not.toHaveAttribute("data-entered");
    await pass(BUILT_MS + 400);
    first.unmount();
    vi.advanceTimersByTime(400);
    // The arrival is remembered (SEEN_KEY + ENTRY_START): reopening the window finds it over.
    expect(JSON.parse(sessionStorage.getItem("battle:arrived") ?? "[]")).toContain("t-0160-remount");
    drawFleet(fleet, "t-0160-remount");
    const again = formation();
    expect(again).toHaveAttribute("data-entered");
    expect(again).toHaveAttribute("data-emerged");
    // No second fly-in, whatever the timers do afterwards.
    act(() => {
      vi.advanceTimersByTime(12_000);
    });
    expect(again).toHaveAttribute("data-entered");
    expect(again).toHaveAttribute("data-emerged");
  });

  it("an empty side sounds nothing off: no engines and no heavy settle out of nowhere", async () => {
    drawFleet([], "t-0160-empty");
    await pass(9000);
    expect(formation()).toHaveAttribute("data-entered");
    expect(sounds.play).not.toHaveBeenCalled();
  });
});
