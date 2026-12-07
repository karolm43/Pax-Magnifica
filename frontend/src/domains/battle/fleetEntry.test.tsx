import { readFileSync } from "node:fs";
import { resolve } from "node:path";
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
  EMERGE_LAND_MS,
  EMERGE_MS,
  FLY_MS,
  FX_TAIL_MS,
  GROUND_FX_MS,
  MARGIN_MS,
  TOUCHDOWN_MS,
  WAVE_PHASE_MS,
  WAVE_RANK_MS,
  arriveSoundMs,
  entryTimes,
  landingMs,
  type EntryShip,
} from "./fleetEntry";
import type { ShipView } from "./useBattleFx";
import { BattleFleet, resetFleetEntries } from "./BattleFleet";

const sounds = vi.hoisted(() => ({ play: vi.fn() }));
vi.mock("./battleSound", async (original) => ({
  ...(await original<typeof import("./battleSound")>()),
  playBattleSound: sounds.play,
  preloadBattleSounds: () => {},
}));

/** T-0160: one continuous fly-in, faction entrances on arrival, no dead pause before the fleet moves. */

const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const fleetSource = readFileSync(resolve(__dirname, "BattleFleet.tsx"), "utf8");
const noComments = css.replace(/\/\*[\s\S]*?\*\//g, "");

const ship = (asyncId: string, rank: number, phase = 0.5, index = 0): EntryShip => ({
  asyncId,
  rank,
  index,
  phase,
});

describe("entry timeline (fleetEntry.ts)", () => {
  it("a plain fleet comes alive 0.6 s after its last wave lands, well before the old fixed 5.4 s", () => {
    const fleet = [ship("ff", 0, 0.9), ship("ca", 1, 0.2), ship("dn", 2, 1)];
    const times = entryTimes(fleet, "space", true);
    const last = 2 * WAVE_RANK_MS + 1 * WAVE_PHASE_MS + FLY_MS;
    expect(times.landMs).toBe(last);
    // The longest faction entrance ends `FX_TAIL_MS` after the landing, then one margin frame.
    expect(times.enterMs).toBe(last + FX_TAIL_MS + MARGIN_MS);
    expect(times.emergeMs).toBe(times.enterMs);
    expect(times.empty).toBe(false);
    expect(times.enterMs).toBeLessThan(5400);
    // The front wave alone is in even sooner.
    expect(entryTimes([ship("ff", 0, 0)], "space", false).enterMs).toBe(
      FLY_MS + FX_TAIL_MS + MARGIN_MS,
    );
  });

  it("a war sun keeps its 10 s emergence without holding the ordinary ships still", () => {
    const fleet = [ship("dd", 0, 0.3), ship("ws", 1), ship("dn", 1, 0.6)];
    const times = entryTimes(fleet, "space", true);
    expect(times.enterMs).toBe(landingMs({ rank: 1, phase: 0.6 }) + FX_TAIL_MS + MARGIN_MS);
    expect(times.emergeMs).toBe(EMERGE_MS);
    expect(times.emergeMs - times.enterMs).toBeGreaterThan(5000);
  });

  it("a war sun alone enters with its emergence", () => {
    const times = entryTimes([ship("ws", 0)], "space", true);
    expect(times).toEqual({
      landMs: null,
      enterMs: EMERGE_MS,
      emergeMs: EMERGE_MS,
      empty: false,
    });
    expect(arriveSoundMs(times)).toBeLessThan(EMERGE_MS);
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
    // The war sun alone is not empty: it still sounds its emergence landing.
    expect(arriveSoundMs(entryTimes([ship("ws", 0)], "space", true))).toBe(EMERGE_LAND_MS);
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

  it("war sun emergence: the same 10 s everywhere, landing on the 82 % stop", () => {
    const emerge = seconds(/animation: emergeLeft ([\d.]+)s/, "emergeLeft");
    // `coronaIn` is no longer a 10 s track: it starts at `--emerge-clear` (T-0168, warSunEmergence.test.tsx).
    for (const name of ["emergeRight", "portalOpen", "emergeSlide"]) {
      expect(seconds(new RegExp(`animation: ${name} (\\d+(?:\\.\\d+)?)s`), name)).toBe(emerge);
    }
    expect(emerge).toBe(10_000);
    // `EMERGE_MS` waits out the emergence plus the margin before the gate releases the rules.
    expect(EMERGE_MS).toBe(emerge + 400);
    const stop = keyframes("emergeLeft").find(([at, body]) => at === "82%" && /translate: 0 0/.test(body));
    expect(stop).toBeDefined();
    expect(EMERGE_LAND_MS).toBe(emerge * 0.82);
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
    // The CSS anchors carry the same numbers as `fleetEntry.ts`.
    expect(noComments).toContain(
      `--fly-at: calc(var(--rank, 0) * ${WAVE_RANK_MS / 1000}s + var(--ph, 0) * ${WAVE_PHASE_MS / 1000}s);`,
    );
    expect(noComments).toContain(`--arrive-at: calc(var(--fly-at) + ${FLY_MS / 1000}s);`);
  });

  it("times every faction entrance from the arrival anchor, never from the wave start", () => {
    const anchors = [...noComments.matchAll(/--(sdn|dd|ca|exo|hcf)-at:\s*([^;]+);/g)];
    expect(anchors.map((m) => m[1]).sort()).toEqual(["ca", "dd", "exo", "hcf", "sdn", "sdn"]);
    for (const [, , value] of anchors) expect(value).toMatch(/var\(--(wave-)?arrive-at\)/);
    // The engine entrances (ignite, array wake, II lock, burn-down) use the anchor directly.
    for (const name of ["sdnIgnite", "sdnArrayWake", "exoLock", "cvBurnDown"]) {
      expect(noComments).toMatch(new RegExp(`animation: ${name} [^;]*var\\(--arrive-at\\)`));
    }
    // The wave numbers appear in the anchor definitions only.
    expect(noComments.match(/var\(--rank, 0\) \* 0\.32s/g)).toHaveLength(2);
  });

  it("gives the war sun its own emergence gate", () => {
    for (const sel of [
      '.formation:not([data-emerged]) .ship[data-side="left"][data-base="ws"] .emerge',
      '.formation:not([data-emerged]) .ship[data-side="right"][data-base="ws"] .emerge',
      ".formation:not([data-emerged]) .ship[data-proto] .corona",
      '.formation:not([data-emerged]) .pwsFx[data-pws-fx="1"]::before',
      ".formation[data-emerged] .portal",
    ]) {
      expect(noComments).toContain(sel);
    }
    expect(noComments).not.toMatch(/:not\(\[data-entered\]\)[^{,]*(\.emerge|\.pwsFx|data-proto\] \.corona)/);
  });

  it("stops the fly-in and the emergence in the last reduced-motion block (same selector, later)", () => {
    const blocks = noComments.split("@media (prefers-reduced-motion: reduce)");
    const last = blocks[blocks.length - 1];
    const stop = last.match(/([^{}]+)\{\s*animation: none;\s*\}\s*\}\s*$/);
    expect(stop).not.toBeNull();
    const selectors = stop![1].split(",").map((s) => s.replace(/\s+/g, " ").trim());
    expect(selectors).toEqual([
      '.formation:not([data-entered]) .ship:not([data-base="ws"])',
      '.formation:not([data-emerged]) .ship[data-side="left"][data-base="ws"] .emerge',
      '.formation:not([data-emerged]) .ship[data-side="right"][data-base="ws"] .emerge',
      ".formation:not([data-emerged]) .ship[data-proto] .corona",
      // T-0168: the Prototype War Sun entrance host rides the emergence (`emergeSlide`).
      '.formation:not([data-emerged]) .ship[data-base="ws"] .pwsFx',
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

function drawFleet(views: ShipView[], key: string, skipEntry = false) {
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
  return render(
    <GameDataContext.Provider value={{ playerData: [] } as unknown as GameData}>
      <BattleFleet
        side={side}
        views={views}
        align="left"
        name="Letnev"
        colorAlias="purple"
        maxHp={views.length}
        isWinner={false}
        skipEntry={skipEntry}
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={key}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  );
}

const formation = () =>
  screen.getByRole("region", { name: /Attacker/ }).querySelector<HTMLElement>("[data-formation]")!;

describe("BattleFleet entrance gates", () => {
  beforeEach(() => {
    // `performance` too: the gates compare the moment of the arrival with `performance.now()`.
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
    sounds.play.mockClear();
    resetFleetEntries();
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
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("with a war sun: ordinary ships come alive at their landing, the war sun after its emergence", () => {
    drawFleet([view("destroyer", "dd", 0), view("warsun", "ws", 0)], "t-0160-ws");
    const f = formation();
    expect(f).not.toHaveAttribute("data-entered");
    act(() => {
      vi.advanceTimersByTime(FLY_MS);
    });
    // Still flying: nobody lands before the 3.4 s flight plus the 0.4 s tail.
    expect(f).not.toHaveAttribute("data-entered");
    act(() => {
      // Destroyer rank <= 1, phase <= 1 -> landing <= 3.4 + 0.32 + 0.16 s; +0.4 s tail = 4.28 s.
      vi.advanceTimersByTime(4400 - FLY_MS);
    });
    expect(f).toHaveAttribute("data-entered");
    expect(f).not.toHaveAttribute("data-emerged");
    act(() => {
      vi.advanceTimersByTime(EMERGE_MS - 4400);
    });
    expect(f).toHaveAttribute("data-emerged");
  });

  it("without a war sun both gates fall together and the settle sound follows the landing", () => {
    drawFleet([view("fighter", "ff", 0), view("dreadnought", "dn", 0)], "t-0160-plain");
    const f = formation();
    act(() => {
      vi.advanceTimersByTime(4700);
    });
    expect(f).toHaveAttribute("data-entered");
    expect(f).toHaveAttribute("data-emerged");
    const arrive = sounds.play.mock.calls.filter(([name]) => name === "arriveHeavy");
    expect(arrive).toHaveLength(1);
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

  it("a remount after the window was hidden (> 300 ms) does not fly the fleet in again", () => {
    const fleet = [view("fighter", "ff", 0), view("warsun", "ws", 0)];
    const first = drawFleet(fleet, "t-0160-remount");
    expect(formation()).not.toHaveAttribute("data-entered");
    act(() => {
      vi.advanceTimersByTime(400);
    });
    first.unmount();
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

  it("an empty side sounds nothing off: no heavy settle out of nowhere", () => {
    drawFleet([], "t-0160-empty");
    act(() => {
      vi.advanceTimersByTime(9000);
    });
    const settle = sounds.play.mock.calls.filter(
      ([name]) => name === "arrive" || name === "arriveHeavy",
    );
    expect(settle).toHaveLength(0);
  });
});
