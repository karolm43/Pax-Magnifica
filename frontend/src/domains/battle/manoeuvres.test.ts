import { describe, expect, it } from "vitest";
import {
  dirOf,
  floorAt,
  freeSpace,
  isCapital,
  toField,
  withRoom,
  withSquads,
  type Craft,
  type Field,
  type Pose,
  type Side,
} from "./flightMath";
import { flameOf, Flight, hullOf, jetsOf, scaleFor, type State } from "./flightBody";
import { entryCourse, flyVictory, lastBlow, outside, planVolley, recall, type Flying } from "./manoeuvres";
import { stationOf } from "./patrols";
import { GROUND_MOVE_MS, groundPatrol, March } from "./groundMoves";
import type { Bolt } from "./useBattleFx";

const FIELD: Field = {
  width: 1880,
  height: 920,
  top: 110,
  bottom: { left: 760, right: 800 },
  plate: { left: 740, right: 1140, top: 250, bottom: 670 },
};
const SIZE: Record<string, number> = { ff: 38, dd: 66, ca: 80, cv: 96, dn: 108, gf: 42, mf: 66 };
const BASE: Record<string, string> = {
  ff: "fighter",
  dd: "destroyer",
  ca: "cruiser",
  cv: "carrier",
  dn: "dreadnought",
  gf: "infantry",
  mf: "mech",
};

function craft(side: Side, asyncId: string, i: number, x: number, y: number): Craft {
  const home = { x: side === "left" ? x : FIELD.width - x, y };
  return {
    key: `${side}:${BASE[asyncId]}-${i}`,
    side,
    asyncId,
    baseType: BASE[asyncId],
    size: SIZE[asyncId],
    home,
    foot: SIZE[asyncId] / 2 + 10,
    room: 0,
  };
}

/** Three wings of four in a V, as `wingRank` lays them out, and the rest of the fleet behind them. */
const V = [[0, 0], [-36, -30], [-36, 30], [-72, -60]];
const fleet = (side: Side) =>
  withSquads(
    [
      ...[240, 430, 620].flatMap((y, w) =>
        V.map(([dx, dy], i) => craft(side, "ff", w * 4 + i, 600 + dx, y + dy)),
      ),
      craft(side, "dd", 0, 440, 250),
      craft(side, "ca", 0, 340, 560),
      craft(side, "cv", 0, 220, 330),
      craft(side, "dn", 0, 110, 520),
    ],
    (_, i) => Math.floor(i / 4),
  );
const army = (side: Side) => [
  craft(side, "gf", 0, 480, 300),
  craft(side, "gf", 1, 480, 420),
  craft(side, "mf", 0, 300, 380),
];
const FLEETS = withRoom([...fleet("left"), ...fleet("right")]);
const TROOPS = withRoom([...army("left"), ...army("right")]);

const STEP = 25;
const START = 20_000;
/** A ship on its station since 0, as the director flies it. */
function onStation(c: Craft, field = FIELD): Flying & { flight: Flight } {
  const k = scaleFor(field.width);
  const flight = new Flight(hullOf(c), k, stationOf(c, field, k), 0);
  flight.inside = freeSpace(c, field);
  return { ...c, flight, at: (t) => flight.at(t) };
}
const onMarch = (c: Craft): Flying & { march: March } => {
  const march = new March(c, FIELD, (t) => t);
  return { ...c, march, at: (t) => march.at(t) };
};
const samples = <T,>(at: (t: number) => T, from: number, to: number) =>
  Array.from({ length: Math.floor((to - from) / STEP) + 1 }, (_, i) => at(from + i * STEP));
const speed = (s: State) => Math.hypot(s.vf, s.vl);
/** The angle of the hull, a full turn is no turn. */
const angle = (s: State) => Math.abs(Math.atan2(Math.sin(s.th), Math.cos(s.th)));

const bolt = (from: Side, asyncId: string, shot: number, hit: boolean, delayMs: number): Bolt => ({
  id: `${from}-${asyncId}-${shot}`,
  from,
  hit,
  baseType: BASE[asyncId],
  shot,
  delayMs,
});
const GUNS = [...Array.from({ length: 12 }, () => "ff"), "dd", "ca", "cv", "dn"];
const BOLTS = (["left", "right"] as const).flatMap((side) =>
  GUNS.map((id, i) =>
    bolt(side, id, id === "ff" ? i : 0, i % 3 === 0, 2600 + (side === "right" ? 1150 : 0) + i * 60),
  ),
);
const TRAVEL = 700;
const LAST_LANDS = Math.max(...BOLTS.map((b) => b.delayMs)) + TRAVEL;
/** Both fleets on station, and a volley at `START`. */
function battle({ seed = 7, bolts = BOLTS, field = FIELD, crafts = FLEETS } = {}) {
  const units = crafts.map((c) => onStation(c, field));
  const before = units.map((u) => u.flight.at(START));
  const plan = planVolley({ units, bolts, start: START, field, seed, travel: () => TRAVEL });
  return { ...plan, units, before, of: (key: string) => units.find((u) => u.key === key)! };
}
const fightersOf = <T extends Craft>(units: T[]) => units.filter((c) => c.asyncId === "ff");

/** Nothing about a flight may be sudden: place, speed and angle, whatever orders come in between. */
function expectSmooth(
  u: Flying & { flight: Flight },
  from: number,
  to: number,
  power: number,
  way = samples((t) => u.flight.at(t), from, to),
) {
  const { hull } = u.flight;
  const k = scaleFor(FIELD.width);
  // A blow is the only thing that changes a speed at once.
  const blow = hull.push * k * 2.4;
  const most = Math.hypot(hull.thrust, hull.slide) * k * power * (STEP / 1000);
  let blows = 0;
  way.slice(1).forEach((s, i) => {
    const was = way[i];
    const [jump, dv] = [Math.hypot(s.f - was.f, s.l - was.l), Math.hypot(s.vf - was.vf, s.vl - was.vl)];
    expect(jump, `${u.key} at ${from + i * STEP}`).toBeLessThanOrEqual((Math.max(speed(s), speed(was)) * STEP) / 1000 + 0.05);
    if (dv > most + 0.01) blows += 1;
    expect(dv, `${u.key} at ${from + i * STEP}`).toBeLessThanOrEqual(most + 2 * blow);
    const turn = Math.abs(Math.atan2(Math.sin(s.th - was.th), Math.cos(s.th - was.th)));
    expect(turn, `${u.key} at ${from + i * STEP}`).toBeLessThanOrEqual((Math.max(hull.turn * power, hull.twist * 2) * STEP) / 1000 + 0.01);
  });
  return blows;
}

describe("the quiet between the volleys", () => {
  it(
    "everybody starts in the formation, moves, and stays in the free part of the own half",
    () => {
      for (const c of FLEETS) {
        const u = onStation(c);
        const way = samples((t) => u.flight.at(t), 0, 60_000);
        expect(Math.hypot(way[0].f, way[0].l), c.key).toBeLessThan(0.01);
        const far = Math.max(...way.map((pose) => Math.hypot(pose.f, pose.l)));
        const [xs, ys] = [way.map((pose) => toField(c, pose).x), way.map((pose) => toField(c, pose).y)];
        const [left, right] = [Math.min(...xs), Math.max(...xs)];
        // A fighter on its curve may slip a few px under the column, nobody else.
        const slip = c.asyncId === "ff" ? 8 : 1;
        if (c.side === "left") expect(right + c.size / 2, c.key).toBeLessThanOrEqual(FIELD.plate!.left + slip);
        else expect(left - c.size / 2, c.key).toBeGreaterThanOrEqual(FIELD.plate!.right - slip);
        expect(left, c.key).toBeGreaterThan(0);
        expect(right, c.key).toBeLessThan(FIELD.width);
        expect(Math.min(...ys), c.key).toBeGreaterThan(FIELD.top);
        expect(Math.max(...ys) + c.foot, c.key).toBeLessThanOrEqual(FIELD.bottom[c.side] + 0.5);
        expect(far, c.key).toBeGreaterThan(2);
      }
    },
    30_000,
  );

  it(
    "nothing is sudden, and no hull leans further than its class allows",
    () => {
      const deg = Math.PI / 180;
      for (const c of FLEETS) {
        const u = onStation(c);
        const way = samples((t) => u.flight.at(t), 0, 60_000);
        expect(expectSmooth(u, 0, 60_000, 1.4, way), c.key).toBe(0);
        if (c.asyncId === "ff") continue;
        const lean = Math.max(...way.map((s) => Math.abs(s.th)));
        expect(lean, c.key).toBeLessThanOrEqual((isCapital(c) ? 10 : 30) * deg);
      }
    },
    30_000,
  );

  it("capital ships hold their station and coast in the dark most of the time", () => {
    for (const c of FLEETS.filter(isCapital)) {
      const way = samples((t) => onStationCache(c).at(t), 0, 60_000);
      for (const s of way) {
        expect(Math.hypot(s.f, s.l), c.key).toBeLessThan(16);
        expect(speed(s), c.key).toBeLessThan(6);
      }
      const dark = way.filter((s) => Object.values(jetsOf(s)).every((v) => flameOf(v).opacity === 0));
      expect(dark.length, c.key).toBeGreaterThan(way.length * 0.6);
    }
  });

  it("the fighters of a wing change place one by one, each on a curve of its own", () => {
    for (const side of ["left", "right"] as const) {
      const wing = fightersOf(FLEETS).filter((c) => c.side === side && c.squad!.no === 0).map((c) => onStation(c));
      const fast = (u: (typeof wing)[number], t: number) => speed(u.flight.at(t)) > 50;
      const leave = wing.map((u) => samples((t) => t, 0, 14_000).find((t) => fast(u, t))!);
      for (const t of leave) expect(t).toBeGreaterThan(0);
      expect(new Set(leave).size, side).toBe(wing.length);
      expect(Math.max(...leave) - Math.min(...leave), side).toBeGreaterThan(1500);
      // Never one body: the distance between any two of them changes all the time.
      wing.forEach((a, i) =>
        wing.slice(i + 1).forEach((b) => {
          const gaps = samples((t) => {
            const [p, q] = [toField(a, a.flight.at(t)), toField(b, b.flight.at(t))];
            return Math.hypot(p.x - q.x, p.y - q.y);
          }, 0, 60_000);
          expect(Math.max(...gaps) - Math.min(...gaps), `${a.key} ${b.key}`).toBeGreaterThan(60);
        }),
      );
    }
  });

  it("a fighter turns by flying: on a turn it moves, and its nose lies on its way", () => {
    for (const c of fightersOf(FLEETS)) {
      const u = onStation(c);
      let turns = 0;
      for (const s of samples((t) => u.flight.at(t), 0, 60_000)) {
        expect(Math.abs(s.w), c.key).toBeLessThanOrEqual(hullOf(c).turn + 1e-6);
        if (Math.abs(s.w) < 1 || angle(s) < 0.6) continue;
        turns += 1;
        expect(speed(s), c.key).toBeGreaterThan(50);
        const off = Math.cos(Math.atan2(s.vl, s.vf) - s.th);
        expect(off, `${c.key}: nose off its way`).toBeGreaterThan(0.85);
      }
      expect(turns, c.key).toBeGreaterThan(20);
    }
  });
});
const stations = new Map<string, Flight>();
function onStationCache(c: Craft) {
  if (!stations.has(c.key)) stations.set(c.key, onStation(c).flight);
  return stations.get(c.key)!;
}

describe("planVolley", () => {
  it("is deterministic, and another volley flies differently", () => {
    const flown = (seed: number) => {
      const b = battle({ seed });
      return { shots: b.shots, busy: b.busy, way: b.units.map((u) => u.flight.at(START + 3000)) };
    };
    expect(flown(7)).toEqual(flown(7));
    expect(flown(8).shots).not.toEqual(flown(7).shots);
  });

  it("every die is one shot of a ship of its type at the other side, within the time of the salvo", () => {
    const { shots, of } = battle();
    expect(shots.map((s) => s.bolt.id).sort()).toEqual(BOLTS.map((b) => b.id).sort());
    for (const s of shots) {
      expect(of(s.shooter).baseType).toBe(s.bolt.baseType);
      expect(of(s.shooter).side).toBe(s.bolt.from);
      expect(of(s.target).side).not.toBe(s.bolt.from);
      const side = BOLTS.filter((b) => b.from === s.bolt.from).map((b) => b.delayMs);
      expect(s.delayMs).toBeGreaterThanOrEqual(Math.min(...side));
      expect(s.delayMs).toBeLessThanOrEqual(Math.max(...side) + 160);
    }
  });

  it("a shot starts at the moving ship; a hit ends on its target at the planned time, a miss passes beside it", () => {
    for (const seed of [7, 8, 9, 10]) {
      const { shots, of } = battle({ seed });
      for (const s of shots) {
        const [shooter, target] = [of(s.shooter), of(s.target)];
        const fired = START + s.delayMs;
        const gun = toField(shooter, shooter.at(fired));
        expect(Math.hypot(s.from.x - gun.x, s.from.y - gun.y), s.bolt.id).toBeLessThan(shooter.size);
        const there = toField(target, target.at(fired + TRAVEL));
        const off = Math.hypot(s.to.x - there.x, s.to.y - there.y);
        if (s.bolt.hit) expect(off, s.bolt.id).toBeLessThan(target.size * 0.6);
        else expect(off, s.bolt.id).toBeGreaterThan(target.size * 0.4);
      }
    }
  });

  it("the flights go on from where the ships are, and nothing but a blow is sudden", () => {
    const { units, before, busy } = battle();
    units.forEach((u, i) => {
      const now = u.flight.at(START);
      for (const key of ["f", "l", "vf", "vl", "th"] as const) expect(now[key], `${u.key} ${key}`).toBeCloseTo(before[i][key], 4);
      expectSmooth(u, START - 1000, (busy.get(u.key) ?? START + 6000) + 2000, 2.4);
    });
    // Without a single hit on it a fighter flies its whole sortie without a sudden change.
    const quiet = battle({ bolts: BOLTS.map((b) => ({ ...b, hit: false })) });
    for (const u of fightersOf(quiet.units)) expect(expectSmooth(u, START, quiet.busy.get(u.key)!, 2.4), u.key).toBe(0);
  });

  it("every fighter fires in the open on the enemy side, nose on its target, each on a line of its own", () => {
    for (const seed of [7, 11, 23]) {
      const { shots, of } = battle({ seed, bolts: BOLTS.map((b) => ({ ...b, hit: false })) });
      const lines: Record<Side, number[]> = { left: [], right: [] };
      for (const s of shots) {
        const u = of(s.shooter);
        if (u.asyncId !== "ff") continue;
        const state = u.flight.at(START + s.delayMs);
        const at = toField(u, state);
        // Out from behind the column: its hull is clear of it.
        const clear = dirOf(u.side) * (at.x - (u.side === "left" ? FIELD.plate!.right : FIELD.plate!.left));
        expect(clear, s.bolt.id).toBeGreaterThan(u.size * 0.4);
        expect(angle(state), s.bolt.id).toBeLessThan(0.75);
        expect(speed(state), s.bolt.id).toBeGreaterThan(150);
        lines[u.side].push(at.y);
      }
      for (const side of ["left", "right"] as const) {
        const sorted = lines[side].sort((a, b) => a - b);
        expect(sorted.length).toBe(12);
        expect(sorted[11] - sorted[0], side).toBeGreaterThan(150);
      }
    }
  });

  it("behind the column nobody stops or fires; only fighters go there, and all of them come home", () => {
    const { units, busy, shots } = battle({ bolts: BOLTS.map((b) => ({ ...b, hit: false })) });
    for (const u of units) {
      let crossed = false;
      samples((t) => u.flight.at(t), START, START + 9000).forEach((s) => {
        const { x, y } = toField(u, s);
        const { left, right, top, bottom } = FIELD.plate!;
        if (x <= left || x >= right) return;
        crossed = true;
        if (y > top && y < bottom) expect(speed(s), u.key).toBeGreaterThan(150);
      });
      expect(crossed, u.key).toBe(u.asyncId === "ff");
      // The rest never left: it goes on holding its station.
      if (u.asyncId !== "ff") continue;
      const end = u.flight.at(busy.get(u.key)! + 900);
      expect(Math.hypot(end.f, end.l), u.key).toBeLessThan(6);
      expect(angle(end), u.key).toBeLessThan(0.06);
    }
    // Who is still on its way when the losses are assigned is called back (`recall`).
    const last = Math.max(...shots.map((s) => START + s.delayMs));
    for (const [key, until] of busy) expect(until, key).toBeLessThan(last + 5500);
  });

  it("no shot lands behind the column: neither a hit nor a miss is shown there", () => {
    const { left, right, top, bottom } = FIELD.plate!;
    for (let seed = 1; seed <= 20; seed += 1) {
      for (const s of battle({ seed }).shots) {
        const over = s.to.x > left && s.to.x < right && s.to.y > top && s.to.y < bottom;
        expect(over, `${seed} ${s.bolt.id} at ${s.target}`).toBe(false);
      }
    }
  });

  it("a fighter turns in curves of its own radius: a turn costs time and place", () => {
    const { units } = battle({ bolts: BOLTS.map((b) => ({ ...b, hit: false })) });
    for (const u of fightersOf(units)) {
      for (const s of samples((t) => u.flight.at(t), START, START + 8000)) {
        expect(Math.abs(s.w), u.key).toBeLessThanOrEqual(3.2 + 1e-6);
        // Radius = speed / turn rate; the body only trims the last few degrees at walking pace.
        if (Math.abs(s.w) > 1.5) expect(speed(s) / Math.abs(s.w), u.key).toBeGreaterThan(22);
      }
    }
  });

  it("the wings leave pair by pair", () => {
    const { shots, of } = battle();
    const fired = shots
      .filter((s) => s.bolt.from === "left" && of(s.shooter).squad)
      .sort((a, b) => of(a.shooter).squad!.no - of(b.shooter).squad!.no || of(a.shooter).squad!.index - of(b.shooter).squad!.index)
      .map((s) => s.delayMs);
    const pairs = [0, 2, 4, 6, 8, 10].map((i) => fired[i]);
    expect(pairs).toEqual([...pairs].sort((a, b) => a - b));
    expect(new Set(fired.map(Math.round)).size).toBe(12);
  });

  it("a capital ship takes the recoil of its guns and stays on its station", () => {
    const { units } = battle({ bolts: [bolt("left", "dn", 0, false, 2600)] });
    const [dn] = units.filter((u) => u.key === "left:dreadnought-0");
    const [was, now] = [dn.flight.at(START + 2575), dn.flight.at(START + 2650)];
    expect(now.vf).toBeLessThan(was.vf - 3);
    for (const s of samples((t) => dn.flight.at(t), START, START + 8000)) expect(Math.hypot(s.f, s.l)).toBeLessThan(25);
  });

  it("a hit pushes away from the shooter, a miss moves no capital ship at all", () => {
    const shoot = (hit: boolean) => {
      const crafts = FLEETS.filter((c) => c.side === "left" || c.asyncId === "dn");
      return battle({ crafts, bolts: [bolt("left", "ca", 0, hit, 2600)] });
    };
    const lands = START + 2600 + TRAVEL;
    const calm = onStation(FLEETS.find((c) => c.key === "right:dreadnought-0")!);
    const [hit, miss] = [shoot(true), shoot(false)].map((b) => b.of("right:dreadnought-0").flight.at(lands + 50));
    expect(hit.vf).toBeLessThan(calm.flight.at(lands + 50).vf - 5);
    expect(miss).toEqual(calm.flight.at(lands + 50));
  });

  it("nobody shoots at a war sun that is still on its way, unless it is the only target", () => {
    const suns = (alone: boolean) => {
      const crafts = FLEETS.filter((c) => c.side === "left" || (alone ? c.asyncId === "dn" : c.asyncId !== "ff"));
      return crafts.map((c): Flying => {
        const u = onStation(c);
        return c.key === "right:dreadnought-0" ? { ...u, asyncId: "ws", baseType: "warsun", due: START + 60_000 } : u;
      });
    };
    const targets = (alone: boolean) =>
      new Set(
        [1, 2, 3, 4].flatMap((seed) =>
          planVolley({
            units: suns(alone), bolts: BOLTS.filter((b) => b.from === "left"), start: START, field: FIELD, seed, travel: () => TRAVEL,
          }).shots.map((s) => s.target),
        ),
      );
    expect(targets(false).size).toBeGreaterThan(1);
    expect(targets(false)).not.toContain("right:dreadnought-0");
    expect([...targets(true)]).toEqual(["right:dreadnought-0"]);
  });

  it("a barrage hits only fighters, and they do not leave for an attack", () => {
    const afb = planVolley({
      units: FLEETS.map((c) => onStation(c)),
      bolts: [bolt("left", "dd", 0, true, 2500)],
      start: START,
      field: FIELD,
      seed: 3,
      afb: true,
      travel: () => 550,
    });
    expect(afb.shots[0].target).toMatch(/^right:fighter/);
    expect([...afb.busy.keys()].filter((key) => key.includes("fighter"))).toEqual([]);
  });
});

/** 1366 x 768 with six unit types on the left and one on the right; the column is tall. */
describe("the unit tables at 1366 x 768", () => {
  const small: Field = {
    width: 1326,
    height: 610,
    top: 115,
    bottom: { left: 545, right: 560 },
    tables: { left: { top: 405, reach: 250 }, right: { top: 520, reach: 250 } },
    plate: { left: 508, right: 818, top: 60, bottom: 520 },
  };
  const crowd = (side: Side) =>
    withSquads(
      ["ff", "ff", "ff", "ff", "dd", "ca", "ca", "cv", "dn"].map((id, i) => {
        const base = craft(side, id, i, 0, 0);
        const size = base.size * 0.6;
        const x = id === "ff" ? 430 - (i % 2) * 40 : 60 + (i % 5) * 70;
        const y = id === "ff" ? 200 + i * 80 : 180 + (i % 3) * 70;
        return { ...base, size, foot: size / 2 + 8, home: { x: side === "left" ? x : small.width - x, y } };
      }),
      () => 0,
    );
  const crafts = withRoom([...crowd("left"), ...crowd("right")]);
  /** The upper edge of a table counts for a hull that is beside the middle of its slope or over the table. */
  const check = (c: Craft, pose: Pose, what: string, sides: Side[] = ["left", "right"]) => {
    const at = toField(c, pose);
    for (const side of sides) {
      const outer = side === "left" ? at.x : small.width - at.x;
      if (outer + c.size / 2 > small.tables![side]!.reach) continue;
      expect(at.y + c.foot, what).toBeLessThanOrEqual(small.tables![side]!.top + 0.5);
    }
  };

  it("nobody flies over a table: not in the quiet, not in a volley, not after a victory", () => {
    for (const seed of [7, 8, 9]) {
      const { units } = battle({ crafts, field: small, seed });
      for (const u of units) {
        samples((t) => u.flight.at(t), 0, START + 9000).forEach((s, i) => check(u, s, `${u.key} at ${i * STEP}`));
      }
    }
    const winners = crafts.filter((c) => c.side === "left").map((c) => onStation(c, small));
    flyVictory(winners, START, small);
    for (const u of winners) samples((t) => u.flight.at(t), START, START + 12_000).forEach((s) => check(u, s, u.key));
  });

  it("a place that lies lower than the tables is allowed only there, not as a height to cross the enemy's table", () => {
    // Its own table reaches as far as its place, which hangs over the edge of it.
    const field: Field = { ...small, tables: { ...small.tables, right: { top: 450, reach: 320 } } };
    const low = { ...craft("right", "ff", 0, 0, 0), size: 24, foot: 12, home: { x: small.width - 300, y: 470 } };
    expect(low.home.y - floorAt(low, field, low.home.x)).toBeGreaterThan(20);
    const free = freeSpace(low, field);
    expect(free({ f: 0, l: 0 })).toEqual({ f: 0, l: 0 });
    let was = 0;
    let crossed = 0;
    for (let f = 0; f < 1000; f += 5) {
      const pose = free({ f, l: 0 });
      check(low, pose, `at ${f}`, ["left"]);
      if (toField(low, pose).x + low.size / 2 < small.tables!.left!.reach) crossed += 1;
      expect(Math.abs(pose.l - was), `no step at ${f}`).toBeLessThan(8);
      was = pose.l;
    }
    expect(crossed).toBeGreaterThan(20);
  });
});

describe("entrance, recall, victory and wrecks", () => {
  it("every ship glides in from beyond the edge and brakes in one movement into its place, at its time", () => {
    for (const c of FLEETS) {
      const [from, land] = isCapital(c) ? [500, 5200] : [200, 3300];
      const { state, orders } = entryCourse(c, FIELD, from, land);
      const flight = new Flight(hullOf(c), scaleFor(FIELD.width), orders, from, state);
      const start = toField(c, flight.at(0));
      expect(dirOf(c.side) * (start.x - (c.side === "left" ? 0 : FIELD.width)), c.key).toBeLessThan(-c.size / 2 - 40);
      const way = samples((t) => flight.at(t), from, land);
      way.slice(1).forEach((s, i) => {
        expect(s.f, `${c.key}: always forward`).toBeGreaterThanOrEqual(way[i].f - 0.5);
        // The speed of the voyage only falls: one brake, no second start.
        expect(s.vf, `${c.key} at ${i * STEP}`).toBeLessThanOrEqual(way[i].vf + 6);
      });
      const end = flight.at(land + 100);
      expect(Math.hypot(end.f, end.l), c.key).toBeLessThan(5);
      expect(speed(end), c.key).toBeLessThan(12);
      expect(Math.abs(end.th), c.key).toBeLessThan(0.12);
      expect(way[0].f).toBeCloseTo(-outside(c, FIELD), 5);
    }
  });

  it("for a choice of the viewer everybody is in its place, nose to the enemy, and stays there", () => {
    for (const after of [2800, 3600, 4600]) {
      const { units } = battle({ seed: 5 });
      const now = START + after;
      for (const u of units) {
        const was = u.flight.at(now);
        const until = recall(u, now, FIELD);
        expect(u.flight.at(now).vf, u.key).toBeCloseTo(was.vf, 6);
        expect(until - now, u.key).toBeLessThan(5500);
        // The last hits of the volley may still land after the call.
        const calm = Math.max(until, START + LAST_LANDS) + 2500;
        for (const s of samples((t) => u.flight.at(t), calm, calm + 5000)) {
          expect(Math.hypot(s.f, s.l), `${u.key} after ${after}`).toBeLessThan(5);
          expect(angle(s), `${u.key} after ${after}`).toBeLessThan(0.04);
        }
      }
    }
  });

  it("the winners advance, stop at the column and fall back into line", () => {
    const winners = withRoom(fleet("left")).map((c) => onStation(c));
    const busy = flyVictory(winners, START, FIELD);
    expect(busy.size).toBeGreaterThanOrEqual(winners.length - 2);
    for (const u of winners) {
      // A fighter far out on its curve just now has no time for a loop: it goes on with its drill.
      if (!busy.has(u.key)) {
        expect(u.asyncId).toBe("ff");
        continue;
      }
      const xs = samples((t) => toField(u, u.flight.at(t)).x, START, START + 14_000);
      expect(Math.max(...xs) + u.size / 2, u.key).toBeLessThanOrEqual(FIELD.plate!.left + 1);
      expect(Math.max(...xs), u.key).toBeGreaterThan(u.home.x + 15);
      const end = u.flight.at(busy.get(u.key)! + 1500);
      expect(Math.hypot(end.f, end.l), u.key).toBeLessThan(8);
    }
  });

  it("a wreck drifts away from the enemy at a steady pace and turns slowly", () => {
    // A fighter flies off so fast that the edge of the field stops it.
    for (const u of FLEETS.filter((c) => c.asyncId !== "ff").map((c) => onStation(c))) {
      const calm = u.flight.at(START);
      u.flight.wreck(START, lastBlow(u, START + 80));
      const [a, b, c] = [100, 1100, 2100].map((ms) => u.flight.at(START + ms));
      expect(b.vf, u.key).toBeLessThan(calm.vf);
      expect(Math.hypot(c.f - b.f, c.l - b.l), u.key).toBeCloseTo(Math.hypot(b.f - a.f, b.l - a.l), 0);
      expect(Math.abs(b.th - a.th), u.key).toBeGreaterThan(0);
    }
  });
});

describe("ground troops walk as before (T-0154)", () => {
  it("they move slowly and calmly; mechs are heavier than infantry", () => {
    const fastest = (c: Craft) => {
      const way = samples(groundPatrol(c, FIELD), 0, 60_000);
      return Math.max(...way.slice(1).map((b, i) => Math.hypot(b.f - way[i].f, b.l - way[i].l))) * (50 / STEP);
    };
    const infantry = Math.max(...TROOPS.filter((c) => c.asyncId === "gf").map(fastest));
    const mechs = Math.max(...TROOPS.filter((c) => c.asyncId === "mf").map(fastest));
    expect(infantry).toBeLessThan(4);
    expect(infantry).toBeGreaterThan(1);
    expect(mechs).toBeLessThan(infantry / 2);
    expect(GROUND_MOVE_MS.mf).toBeGreaterThan(GROUND_MOVE_MS.gf);
    expect(GROUND_MOVE_MS.gf).toBeGreaterThanOrEqual(1000);
  });

  it("they stay in their half, rush forward to fire and fall back; no pose knows an angle", () => {
    const units = TROOPS.map(onMarch);
    for (const u of units) {
      for (const pose of samples((t) => u.at(t), 0, START)) {
        expect(Object.keys(pose).sort()).toEqual(["f", "l"]);
        const x = toField(u, pose).x;
        if (u.side === "left") expect(x).toBeLessThan(FIELD.plate!.left);
        else expect(x).toBeGreaterThan(FIELD.plate!.right);
      }
    }
    const { busy } = planVolley({
      units,
      bolts: [bolt("left", "gf", 0, true, 2500), bolt("left", "mf", 0, false, 2700)],
      start: START,
      field: FIELD,
      seed: 7,
      travel: () => TRAVEL,
    });
    expect(busy.size).toBe(0);
    const runner = units.find((u) => u.key === "left:infantry-0")!;
    const f = samples((t) => runner.at(t).f, START + 1500, START + 3500);
    expect(Math.max(...f)).toBeGreaterThan(30);
    expect(480 + Math.max(...f)).toBeLessThan(FIELD.plate!.left);
  });

  it("a recalled unit is in its place when the viewer can click, and the fallen stay where they are", () => {
    const [a, b] = TROOPS.map(onMarch);
    recall(a, 5000, FIELD);
    expect(a.at(5419.99).f).toBeCloseTo(0, 1);
    b.march.fall(5000);
    expect(b.at(9000)).toEqual(b.at(5000));
  });
});
