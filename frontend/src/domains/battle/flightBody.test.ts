import { describe, expect, it } from "vitest";
import { courseTo, flameOf, Flight, hullOf, jetsOf, type Jet, type Orders, type State } from "./flightBody";

/** T-0904, `docs/plans/battle-flight.md`, decision 1: a ship is a body with mass, and only thrust moves it. */

const STEP = 25;
const deg = Math.PI / 180;
/** From the lightest hull to the heaviest. */
const HULLS = ["ff", "dd", "ca", "dn", "ws"];
const body = (id: string, orders: Orders, start: Partial<State> = {}) => new Flight(hullOf({ asyncId: id }), 1, orders, 0, start);
const samples = (flight: Flight, from: number, to: number) =>
  Array.from({ length: Math.floor((to - from) / STEP) + 1 }, (_, i) => flight.at(from + i * STEP));
const speed = (s: State) => Math.hypot(s.vf, s.vl);
const lit = (s: State) => (Object.entries(jetsOf(s)) as [Jet, number][]).filter(([, v]) => flameOf(v).opacity > 0).map(([jet]) => jet);

/** A long way straight ahead, and there it stays. */
const AHEAD: Orders = () => ({ f: 400, l: 0 });

describe("mass", () => {
  it("speeds up, turns and brakes only as hard as its thrusters can, in every hull class", () => {
    for (const id of HULLS) {
      const hull = hullOf({ asyncId: id });
      const flight = body(id, (t) => (t < 9000 ? { f: 300, l: -160 } : { f: 0, l: 40 }));
      const way = samples(flight, 0, 30_000);
      way.slice(1).forEach((s, i) => {
        const was = way[i];
        const push = Math.hypot(s.vf - was.vf, s.vl - was.vl) / (STEP / 1000);
        expect(push, `${id} at ${i * STEP}`).toBeLessThanOrEqual(Math.hypot(Math.max(hull.thrust, hull.brake), hull.slide) + 1e-6);
        expect(speed(s), id).toBeLessThanOrEqual(hull.top * 1.1);
        expect(Math.abs(s.w), id).toBeLessThanOrEqual(hull.turn + 1e-6);
        expect(Math.abs(s.w - was.w) / (STEP / 1000), id).toBeLessThanOrEqual(hull.spin + 1e-6);
        // The place follows from the speed: no jump.
        expect(Math.hypot(s.f - was.f, s.l - was.l), id).toBeLessThanOrEqual((Math.max(speed(s), speed(was)) * STEP) / 1000 + 1e-6);
      });
      expect(Math.hypot(way.at(-1)!.f, way.at(-1)!.l - 40), id).toBeLessThan(3);
    }
  });

  it("the heavier the ship, the slower it starts and the longer it takes", () => {
    const half = HULLS.map((id) => samples(body(id, AHEAD), 0, 40_000).findIndex((s) => s.f > 200));
    const early = HULLS.map((id) => body(id, AHEAD).at(500).f);
    for (let i = 1; i < HULLS.length; i += 1) {
      expect(half[i], HULLS[i]).toBeGreaterThan(half[i - 1]);
      expect(early[i], HULLS[i]).toBeLessThan(early[i - 1]);
    }
  });

  it("a new order never jumps: place, speed and angle go on from where they are", () => {
    for (const id of HULLS) {
      const flight = body(id, () => ({ f: 300, l: 120 }));
      for (const t of [700, 1510, 2333, 4000]) {
        const was = flight.at(t);
        flight.command(t, () => ({ f: -50 + t / 40, l: -80 }));
        const now = flight.at(t);
        for (const key of ["f", "l", "vf", "vl", "th", "w"] as const) expect(now[key], `${id} ${key}`).toBeCloseTo(was[key], 6);
      }
    }
  });

  it("a new place in the formation moves the frame, not the ship", () => {
    const flight = body("ca", () => ({ f: 0, l: 0 }), { f: 20, vf: 15 });
    const was = flight.at(300);
    flight.shift(300, 35, -12);
    const now = flight.at(300);
    expect([now.f - was.f, now.l - was.l]).toEqual([35, -12]);
    expect(now.vf).toBeCloseTo(was.vf, 6);
  });

  it("a course is one brake from any speed to a stop, at its time", () => {
    const start = { f: -900, l: 60, vf: 420, vl: 0 };
    const flight = body("dn", courseTo(start, { f: 0, l: 0 }, 0, 4500, 4), start);
    const end = flight.at(4600);
    expect(Math.hypot(end.f, end.l)).toBeLessThan(4);
    expect(speed(end)).toBeLessThan(6);
    expect(Math.max(...samples(flight, 0, 9000).map((s) => s.f))).toBeLessThan(6);
  });
});

describe("the bow", () => {
  it("leans into a sideways move: escorts up to 25-30 degrees, capital ships up to 10, then back to the enemy", () => {
    const most = (id: string) => Math.max(...samples(body(id, () => ({ f: 0, l: 260 })), 0, 40_000).map((s) => Math.abs(s.th)));
    expect(most("dd")).toBeGreaterThan(15 * deg);
    expect(most("dd")).toBeLessThan(32 * deg);
    expect(most("ca")).toBeGreaterThan(12 * deg);
    expect(most("ca")).toBeLessThan(30 * deg);
    for (const id of ["dn", "cv", "fs"]) {
      expect(most(id), id).toBeGreaterThan(3 * deg);
      expect(most(id), id).toBeLessThan(10.5 * deg);
    }
    for (const id of HULLS) expect(Math.abs(body(id, () => ({ f: 0, l: 260 })).at(40_000).th), id).toBeLessThan(0.5 * deg);
  });

  it("a war sun never turns, also not when it is hit or withdraws", () => {
    const flight = body("ws", (t) => (t < 4000 ? { f: 40, l: 90 } : { f: 0, l: 0, burn: Math.PI, power: 3 }));
    flight.push({ t: 1000, vf: -6, vl: 6, w: 0, stun: 800 });
    for (const s of samples(flight, 0, 9000)) expect(s.th).toBe(0);
    expect(flight.at(9000).f).toBeLessThan(-100);
  });
});

describe("the flames follow the thrust, not the speed", () => {
  it("astern to speed up, dark while it coasts, at the bow to brake", () => {
    for (const id of ["ca", "dn"]) {
      const flight = body(id, AHEAD);
      expect(lit(flight.at(300)), id).toEqual(["drive"]);
      const way = samples(flight, 0, 40_000);
      const fast = way.filter((s) => speed(s) > hullOf({ asyncId: id }).top * 0.9);
      const coast = fast.filter((s) => lit(s).length === 0);
      // At its cruising speed it is dark for most of the way, however fast it is.
      expect(coast.length, id).toBeGreaterThan(fast.length * 0.6);
      const brake = way.filter((s) => lit(s).includes("bow"));
      expect(brake.length, id).toBeGreaterThan(10);
      for (const s of brake) expect(lit(s), id).not.toContain("drive");
      expect(lit(way.at(-1)!), id).toEqual([]);
    }
  });

  it("the thrusters on the sides slide and turn it: opposite corners for a turn", () => {
    const slide = jetsOf({ ax: 0, ay: 1, tq: 0 });
    expect([slide.ft, slide.at, slide.fb, slide.ab]).toEqual([1, 1, 0, 0]);
    const turn = jetsOf({ ax: 0, ay: 0, tq: 1 });
    expect(turn.ft).toBeGreaterThan(0);
    expect(turn.ab).toBeGreaterThan(0);
    expect([turn.at, turn.fb]).toEqual([0, 0]);
  });

  it("a stronger thrust is a longer and brighter flame, a damaged engine burns weakly", () => {
    expect(flameOf(0.05).opacity).toBe(0);
    expect(flameOf(1).length).toBeGreaterThan(flameOf(0.2).length);
    expect(flameOf(1).opacity).toBeGreaterThan(flameOf(0.2).opacity);
    expect(flameOf(1, true).opacity).toBeLessThan(flameOf(1).opacity * 0.6);
  });
});

describe("a hit", () => {
  const HOLD: Orders = () => ({ f: 0, l: 0, power: 1 });
  /** The same shot from ahead and above, as `planVolley` gives it to this hull. */
  const struck = (id: string, times = 1) => {
    const { push, twist, stun } = hullOf({ asyncId: id });
    const flight = body(id, HOLD);
    for (let i = 0; i < times; i += 1) flight.push({ t: 200 + i * 120, vf: -0.9 * push, vl: 0.44 * push, w: twist, stun });
    return flight;
  };
  const thrown = (flight: Flight) => Math.max(...samples(flight, 0, 12_000).map((s) => Math.hypot(s.f, s.l)));

  it("throws a fighter, shoves a cruiser and hardly moves a dreadnought", () => {
    const [ff, ca, dn] = ["ff", "ca", "dn"].map((id) => thrown(struck(id)));
    expect(ff).toBeGreaterThan(ca * 2.5);
    expect(ca).toBeGreaterThan(dn * 1.5);
    expect(dn).toBeGreaterThan(3);
  });

  it("moves the hull along the line of the shot; then the thrusters bring it back, nothing snaps", () => {
    for (const id of ["ff", "ca", "dn"]) {
      const flight = struck(id);
      const drift = flight.at(200 + hullOf({ asyncId: id }).stun);
      expect(drift.l / -drift.f, id).toBeCloseTo(0.44 / 0.9, 1);
      expect(lit(flight.at(250)), `${id}: the helm is lost`).toEqual([]);
      const back = samples(flight, 200 + hullOf({ asyncId: id }).stun, 12_000);
      expect(back.some((s) => lit(s).length > 0), id).toBe(true);
      expect(Math.hypot(back.at(-1)!.f, back.at(-1)!.l), id).toBeLessThan(2);
      expect(Math.abs(back.at(-1)!.th), id).toBeLessThan(deg);
    }
  });

  it("several hits add up, but never fire the hull off", () => {
    for (const id of ["ff", "ca", "dn"]) {
      const [one, three, ten] = [1, 3, 10].map((n) => struck(id, n));
      expect(thrown(three), id).toBeGreaterThan(thrown(one) * 1.3);
      const most = Math.max(...samples(ten, 0, 4000).map(speed));
      expect(most, id).toBeLessThanOrEqual(hullOf({ asyncId: id }).push * 2.4 + 1e-6);
    }
  });

  it("a wreck keeps its speed and turns on, with dead engines", () => {
    const flight = body("ca", AHEAD);
    const was = flight.at(1500);
    flight.wreck(1500, { t: 1600, vf: -30, vl: 12, w: 0.5, stun: 0 });
    const way = samples(flight, 1650, 5000);
    for (const s of way) {
      expect(s.vf).toBeCloseTo(was.vf - 30, 4);
      expect(s.w).toBeCloseTo(way[0].w, 6);
      expect(lit(s)).toEqual([]);
    }
    expect(Math.abs(way.at(-1)!.th)).toBeGreaterThan(Math.abs(way[0].th) + 0.5);
  });

  it("in a retreat every ship turns away and burns, the heavy ones last", () => {
    const gone = ["dd", "ca", "dn"].map((id) => {
      const flight = body(id, () => ({ f: 0, l: 0, burn: Math.PI * 0.98, power: hullOf({ asyncId: id }).flee }));
      const i = samples(flight, 0, 20_000).findIndex((s) => s.f < -500);
      expect(lit(flight.at(i * STEP)), id).toContain("drive");
      return i;
    });
    expect(gone[0]).toBeGreaterThan(0);
    expect(gone).toEqual([...gone].sort((a, b) => a - b));
  });
});
