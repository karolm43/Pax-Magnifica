import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  aboveTable,
  dirOf,
  toField,
  withRoom,
  withSquads,
  type Craft,
  type Field,
  type Pose,
  type Side,
} from "./flightMath";
import {
  DIVE_MS,
  driftOf,
  homeTrack,
  planVolley,
  RUN_BACK_MS,
  sampleDrift,
  samplePulse,
  sampleTrack,
  trackEnd,
  trackStart,
  victoryTrack,
  type Flying,
  type VolleyPlan,
} from "./manoeuvres";
import {
  BLEND_MS,
  FIGHTER_BANK,
  FIGHTER_MIN,
  FIGHTER_TOP,
  GROUND_MOVE_MS,
  ORDER_MS,
  patrolOf,
  wardOf,
  wingOrder,
} from "./patrols";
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
const still = (c: Craft): Flying => ({ ...c, at: () => ({ f: 0, l: 0 }) });
const onPatrol = (c: Craft): Flying => {
  const patrol = patrolOf(c, FIELD);
  return { ...c, at: (t) => patrol(t), guards: (t) => wardOf(c, t) };
};
const FLEETS = withRoom([...fleet("left"), ...fleet("right")]);
const TROOPS = withRoom([...army("left"), ...army("right")]);

const START = 1000;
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
const plan = (units = FLEETS.map(still), bolts = BOLTS, seed = 7): VolleyPlan =>
  planVolley({ units, bolts, start: START, field: FIELD, seed, travel: () => 900 });

/** The planned pose, as the director plays it: track (or place in the formation) plus pulses. */
function poseAt(p: VolleyPlan, c: Craft, t: number): Pose {
  const track = p.tracks.get(c.key);
  const flying = track && t >= trackStart(track) && t < trackEnd(track);
  const base = flying ? sampleTrack(track, t) : { f: 0, l: 0 };
  return (p.pulses.get(c.key) ?? []).reduce((sum, pulse) => {
    const add = samplePulse(pulse, t);
    return add ? { f: sum.f + add.f, l: sum.l + add.l } : sum;
  }, base);
}
const byKey = (key: string) => FLEETS.find((c) => c.key === key)!;
const leaders = (side: Side) => FLEETS.filter((c) => c.side === side && c.squad?.index === 0);
const keysOf = (list: object[]) => [...new Set(list.flatMap((o) => Object.keys(o)))].sort();

describe("no unit turns", () => {
  it("no pose, track, pulse or wreck knows a heading", () => {
    const p = plan(FLEETS.map(onPatrol));
    const poses = [...FLEETS, ...TROOPS].flatMap((c) => {
      const patrol = patrolOf(c, FIELD);
      const drift = driftOf(onPatrol(c), 4000);
      return [patrol(0), patrol(5000), sampleDrift(drift, 6000), sampleTrack(victoryTrack(onPatrol(c), 0, FIELD), 3000)];
    });
    expect(keysOf(poses)).toEqual(["f", "l"]);
    expect(keysOf([...p.tracks.values()])).toEqual(["knots"]);
    expect(keysOf([...p.tracks.values()].flatMap((t) => t.knots))).toEqual(["f", "l", "t", "vf", "vl"]);
    expect(keysOf([...p.pulses.values()].flat())).toEqual(["f", "l", "ms", "shape", "t"]);
  });

  it("no animation of a ship in the stylesheet rotates it", () => {
    const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf-8");
    const names = [
      ...["fleetFly", "shipRetreat", "shipDie", "shipIdle", "shipIdleHeavy", "hitJolt", "emergeLeft", "emergeRight"],
      ...["infantryIdle", "mechIdle", "infantryFall", "mechDie", "groundDrop", "victorAdvance"],
    ];
    for (const name of names) {
      const from = css.indexOf(`@keyframes ${name} {`);
      expect(from, name).toBeGreaterThan(0);
      const body = css.slice(from, css.slice(from).search(/\r?\n}\r?\n/) + from);
      expect(body, name).not.toMatch(/[^-]rotate/);
    }
  });
});

describe("patrols", () => {
  it("start in the formation, move, and stay in the own half in front of the centre column", () => {
    for (const c of [...FLEETS, ...TROOPS]) {
      const patrol = patrolOf(c, FIELD);
      expect(Math.hypot(patrol(0).f, patrol(0).l), c.key).toBeLessThan(0.01);
      let far = 0;
      for (let t = 0; t < 60_000; t += 100) {
        const pose = patrol(t);
        const at = toField(c, pose);
        far = Math.max(far, Math.hypot(pose.f, pose.l));
        if (c.side === "left") expect(at.x, c.key).toBeLessThanOrEqual(FIELD.plate!.left + 1);
        else expect(at.x, c.key).toBeGreaterThanOrEqual(FIELD.plate!.right - 1);
        expect(at.x).toBeGreaterThan(0);
        expect(at.x).toBeLessThan(FIELD.width);
        expect(at.y).toBeGreaterThan(FIELD.top - 10);
        expect(at.y + c.foot, c.key).toBeLessThanOrEqual(FIELD.bottom[c.side] + 0.5);
      }
      expect(far, c.key).toBeGreaterThan(2);
    }
  });

  it("never jump: fighters cruise at a calm top speed, capital ships hardly leave their place", () => {
    for (const c of FLEETS) {
      const patrol = patrolOf(c, FIELD);
      let fastest = 0;
      for (let t = 0; t < 60_000; t += 50) {
        const [a, b] = [patrol(t), patrol(t + 50)];
        fastest = Math.max(fastest, Math.hypot(b.f - a.f, b.l - a.l));
      }
      // The old dash reached 25-70 px per 50 ms; a fighter now cruises at FIGHTER_TOP at most (and a
      // little more while it leaves its place in the formation).
      expect(fastest, c.key).toBeLessThan(c.asyncId === "ff" ? FIGHTER_TOP * 50 * 1.2 : 20);
      if (c.asyncId === "ff") expect(fastest, c.key).toBeGreaterThan(8);
      if (c.asyncId === "dn" || c.asyncId === "cv") {
        for (let t = 0; t < 60_000; t += 500) {
          expect(Math.hypot(patrol(t).f, patrol(t).l)).toBeLessThan(16);
        }
      }
    }
  });

  it("fighters never stop dead and bank in wide arcs: no snap turn, they circle", () => {
    for (const c of FLEETS.filter((x) => x.asyncId === "ff")) {
      const patrol = patrolOf(c, FIELD);
      let course: number | null = null;
      let turned = 0;
      for (let t = 2000; t < 60_000; t += 50) {
        const [a, b] = [patrol(t), patrol(t + 50)];
        const way = Math.hypot(b.f - a.f, b.l - a.l);
        expect(way, `${c.key} at ${t}`).toBeGreaterThan(FIGHTER_MIN * 50 * 0.6);
        const now = Math.atan2(b.l - a.l, b.f - a.f);
        if (course !== null) {
          const bend = Math.abs(((now - course + 3 * Math.PI) % (2 * Math.PI)) - Math.PI);
          // The bank limit is FIGHTER_BANK * 50 ms; an edge of the half may tighten one turn a bit.
          expect(bend, `${c.key} at ${t}`).toBeLessThan(0.35);
          turned += bend;
        }
        course = now;
      }
      // Curves, not rails: at least one full circle per order.
      expect(turned / (2 * Math.PI), c.key).toBeGreaterThan(58_000 / ORDER_MS);
    }
    expect(FIGHTER_BANK * 50).toBeLessThan(0.35);
  });

  it("ground troops move slowly and calmly; mechs are heavier than infantry", () => {
    const fastest = (c: Craft) => {
      const patrol = patrolOf(c, FIELD);
      let top = 0;
      for (let t = 0; t < 60_000; t += 50) {
        const [a, b] = [patrol(t), patrol(t + 50)];
        top = Math.max(top, Math.hypot(b.f - a.f, b.l - a.l));
      }
      return top;
    };
    const infantry = Math.max(...TROOPS.filter((c) => c.asyncId === "gf").map(fastest));
    const mechs = Math.max(...TROOPS.filter((c) => c.asyncId === "mf").map(fastest));
    expect(infantry).toBeLessThan(4);
    expect(infantry).toBeGreaterThan(1);
    expect(mechs).toBeLessThan(infantry / 2);
    expect(GROUND_MOVE_MS.mf).toBeGreaterThan(GROUND_MOVE_MS.gf);
    expect(GROUND_MOVE_MS.gf).toBeGreaterThanOrEqual(1000);
  });

  it("wings of one side always have different orders, and every wing gets all of them", () => {
    for (const side of ["left", "right"] as const) {
      const wings = leaders(side).map((c) => c.squad!);
      expect(wings).toHaveLength(3);
      for (let t = 0; t < 60_000; t += 200) {
        expect(new Set(wings.map((w) => wingOrder(w, t))).size, `${side} at ${t}`).toBe(3);
      }
      for (const wing of wings) {
        const seen = [0, 1, 2, 3].map((n) => wingOrder(wing, n * ORDER_MS));
        expect([...seen].sort()).toEqual(["feint", "form", "screen", "sweep"]);
      }
    }
  });

  it("the post of a screen is a gap between the ranks, not another ship", () => {
    const ships = FLEETS.filter((c) => c.side === "left" && c.asyncId !== "ff");
    for (const { key, post } of leaders("left")[0].squad!.wards) {
      for (const o of ships) {
        if (Math.abs(o.home.y - post.y) > 110) continue;
        expect(Math.abs(o.home.x - post.x), `${key} behind ${o.key}`).toBeGreaterThan(o.size / 2 + 12);
      }
    }
  });

  it("a wing on screen duty stands between the enemy and the ship it covers", () => {
    let checked = 0;
    for (const c of leaders("left")) {
      const patrol = patrolOf(c, FIELD);
      for (let n = 1; n < 12; n += 1) {
        // Once the wing has banked over into its new orbit.
        const t = n * ORDER_MS + BLEND_MS + 1000;
        const ward = wardOf(c, t);
        if (!ward) continue;
        checked += 1;
        const at = toField(c, patrol(t));
        const ship = byKey(ward);
        expect(["cv", "dn"]).toContain(ship.asyncId);
        expect(at.x).toBeGreaterThan(ship.home.x + ship.size / 2);
        expect(at.x).toBeLessThan(ship.home.x + ship.size / 2 + 250);
        expect(Math.abs(at.y - ship.home.y)).toBeLessThan(140);
      }
    }
    expect(checked).toBeGreaterThan(4);
  });
});

describe("planVolley", () => {
  it("is deterministic, and another volley flies differently", () => {
    expect(plan()).toEqual(plan());
    expect(plan(undefined, undefined, 8).shots).not.toEqual(plan().shots);
  });

  it("every die is one shot of a ship of its type at the other side", () => {
    const { shots } = plan();
    expect(shots.map((s) => s.bolt.id).sort()).toEqual(BOLTS.map((b) => b.id).sort());
    for (const s of shots) {
      expect(byKey(s.shooter).baseType).toBe(s.bolt.baseType);
      expect(byKey(s.shooter).side).toBe(s.bolt.from);
      expect(byKey(s.target).side).not.toBe(s.bolt.from);
    }
  });

  it("shots start at the moving ship; a hit ends on its target, a miss passes beside it", () => {
    for (const seed of [7, 8, 9, 10]) {
      const p = plan(undefined, undefined, seed);
      for (const s of p.shots) {
        const [shooter, target] = [byKey(s.shooter), byKey(s.target)];
        const fired = START + s.delayMs;
        const gun = toField(shooter, poseAt(p, shooter, fired));
        expect(Math.hypot(s.from.x - gun.x, s.from.y - gun.y), s.bolt.id).toBeLessThan(shooter.size);
        const there = toField(target, poseAt(p, target, fired + 900));
        const off = Math.hypot(s.to.x - there.x, s.to.y - there.y);
        if (s.bolt.hit) expect(off, s.bolt.id).toBeLessThan(target.size * 0.6);
        else expect(off, s.bolt.id).toBeGreaterThan(target.size * 0.4);
      }
    }
  });

  it("fighter runs are long sweeps, not jumps: no step is faster than a run allows", () => {
    const p = plan(FLEETS.map(onPatrol));
    const peaks = FLEETS.filter((x) => x.asyncId === "ff").map((c) => {
      const track = p.tracks.get(c.key)!;
      let top = 0;
      for (let t = trackStart(track); t < trackEnd(track); t += 50) {
        const [a, b] = [sampleTrack(track, t), sampleTrack(track, t + 50)];
        top = Math.max(top, Math.hypot(b.f - a.f, b.l - a.l));
      }
      return top;
    });
    // Before T-0154 the peaks were 87 px per 50 ms at most and 69 on average.
    expect(Math.max(...peaks)).toBeLessThan(68);
    expect(peaks.reduce((a, b) => a + b, 0) / peaks.length).toBeLessThan(50);
  });

  it("fighters dive around the column and slide back on arcs; the others stay on their side", () => {
    const p = plan();
    for (const c of FLEETS) {
      const track = p.tracks.get(c.key);
      if (!track) continue;
      expect(sampleTrack(track, trackEnd(track))).toMatchObject({ f: 0, l: 0 });
      let crossed = false;
      for (let t = trackStart(track); t <= trackEnd(track); t += 20) {
        const at = toField(c, sampleTrack(track, t));
        crossed ||= dirOf(c.side) * (at.x - FIELD.width / 2) > 0;
        expect(at.x).toBeGreaterThan(-60);
        expect(at.x).toBeLessThan(FIELD.width + 60);
        if (at.x > FIELD.plate!.left && at.x < FIELD.plate!.right) {
          expect(at.y < FIELD.plate!.top || at.y > FIELD.plate!.bottom, `${c.key} at ${t}`).toBe(true);
        }
      }
      expect(crossed, c.key).toBe(c.asyncId === "ff");
      if (c.asyncId !== "ff") continue;
      const fired = START + p.shots.find((s) => s.shooter === c.key)!.delayMs;
      const [dive, back] = [fired - trackStart(track), trackEnd(track) - fired];
      expect(dive).toBeGreaterThanOrEqual(DIVE_MS[0] - 1);
      expect(dive).toBeLessThanOrEqual(DIVE_MS[1] + 1);
      expect(back).toBeGreaterThanOrEqual(RUN_BACK_MS[0] - 1);
      expect(back).toBeLessThanOrEqual(RUN_BACK_MS[1] + 1);
    }
  });

  it("the wings attack in waves, the leader first", () => {
    const p = plan();
    const fired = (no: number) =>
      p.shots
        .filter((s) => s.bolt.from === "left" && byKey(s.shooter).squad?.no === no)
        .sort((a, b) => byKey(a.shooter).squad!.index - byKey(b.shooter).squad!.index)
        .map((s) => s.delayMs);
    const waves = [0, 1, 2].map(fired);
    for (const wave of waves) {
      expect(wave).toHaveLength(4);
      expect(wave).toEqual([...wave].sort((a, b) => a - b));
      expect(wave[3]).toBeGreaterThan(wave[0]);
    }
    expect(waves[1][0] - waves[0][0]).toBeGreaterThan(200);
    expect(waves[1][0]).toBeGreaterThan(waves[0][3]);
    expect(waves[2][0]).toBeGreaterThan(waves[1][3]);
  });

  it("everyone is home when the losses are assigned (3.6 s after the first shot may fly)", () => {
    const p = planVolley({
      units: FLEETS.map(onPatrol),
      bolts: BOLTS,
      start: START,
      field: FIELD,
      seed: 7,
      settle: true,
      travel: () => 900,
    });
    const first = START + Math.min(...BOLTS.map((b) => b.delayMs));
    for (const track of p.tracks.values()) expect(trackEnd(track)).toBeLessThanOrEqual(first + 3600);
  });

  it("flights continue from where the units are", () => {
    const flying = FLEETS.map(onPatrol);
    const p = plan(flying);
    for (const c of flying) {
      const track = p.tracks.get(c.key);
      if (!track) continue;
      const [a, b] = [c.at(trackStart(track)), sampleTrack(track, trackStart(track))];
      expect(Math.hypot(a.f - b.f, a.l - b.l), c.key).toBeLessThan(0.5);
    }
  });

  it("the screen jinks when shots come at the ship it covers", () => {
    const ward = "right:dreadnought-0";
    const units = FLEETS.map((c): Flying => ({
      ...still(c),
      guards: () => (c.side === "right" && c.squad?.no === 1 ? ward : null),
    }));
    // Only the left side fires, so the right wings are on patrol.
    const shots = BOLTS.filter((b) => b.from === "left");
    const p = [1, 2, 3, 4, 5, 6].map((seed) => plan(units, shots, seed)).find((x) => x.shots.some((s) => s.target === ward))!;
    const guards = FLEETS.filter((c) => c.side === "right" && c.squad?.no === 1);
    for (const c of guards) expect(p.pulses.get(c.key)?.some((x) => x.shape === "swing"), c.key).toBe(true);
  });

  it("barrage hits only fighters; ground troops rush forward but stay on their side", () => {
    const afb = planVolley({
      units: FLEETS.map(still),
      bolts: [bolt("left", "dd", 0, true, 2500)],
      start: START,
      field: FIELD,
      seed: 3,
      afb: true,
      travel: () => 550,
    });
    expect(byKey(afb.shots[0].target).asyncId).toBe("ff");

    const p = plan(TROOPS.map(still), [bolt("left", "gf", 0, true, 2500), bolt("left", "mf", 0, false, 2700)]);
    const rush = p.tracks.get("left:infantry-0")!;
    const top = Math.max(
      ...Array.from({ length: 80 }, (_, i) => sampleTrack(rush, trackStart(rush) + i * 50).f),
    );
    expect(top).toBeGreaterThan(30);
    expect(480 + top).toBeLessThan(FIELD.plate!.left);
  });
});

/** 1366 x 768 with six unit types on the left and one on the right; the column is tall. */
describe("the unit tables at 1366 x 768", () => {
  const small: Field = {
    width: 1326,
    height: 610,
    top: 115,
    bottom: { left: 405, right: 545 },
    plate: { left: 508, right: 818, top: 60, bottom: 520 },
  };
  const crowd = (side: Side) =>
    withSquads(
      ["ff", "ff", "ff", "dd", "ca", "ca", "ca", "ca", "cv", "dn"].map((id, i) => {
        const base = craft(side, id, i, 60 + (i % 5) * 85, 0);
        const x = side === "left" ? base.home.x : small.width - (FIELD.width - base.home.x);
        return { ...base, home: { x, y: small.bottom[side] - base.foot - 4 - (i % 3) * 70 } };
      }),
      () => 0,
    );
  const units = withRoom([...crowd("left"), ...crowd("right")]);
  const check = (c: Craft, pose: Pose, what: string) => {
    const at = toField(c, pose);
    const low = at.y + c.foot;
    if (at.x < small.plate!.left) expect(low, what).toBeLessThanOrEqual(small.bottom.left + 0.5);
    if (at.x > small.plate!.right) expect(low, what).toBeLessThanOrEqual(small.bottom.right + 0.5);
  };

  it("patrols keep to the table of their own side", () => {
    for (const c of units) {
      const patrol = patrolOf(c, small);
      for (let t = 0; t < 60_000; t += 100) check(c, patrol(t), `${c.key} at ${t}`);
    }
  });

  it("attack runs and the victory flight do not cross a table either", () => {
    const p = planVolley({
      units: units.map(still),
      bolts: BOLTS,
      start: START,
      field: small,
      seed: 7,
      travel: () => 900,
    });
    for (const c of units) {
      for (const track of [p.tracks.get(c.key), victoryTrack(still(c), START, small)]) {
        if (!track) continue;
        for (let t = trackStart(track); t <= trackEnd(track); t += 20) {
          const pose = aboveTable(c, small, sampleTrack(track, t));
          check(c, pose, `${c.key} at ${t}`);
          // The border only trims a curve, it does not bend a whole flight.
          expect(sampleTrack(track, t).l - pose.l, `${c.key} at ${t}`).toBeLessThan(60);
        }
      }
    }
  });
});

describe("recall, victory and wrecks", () => {
  it("a recalled unit is in its place when the viewer can click", () => {
    const c = { ...FLEETS[0], at: () => ({ f: 300, l: -120 }) };
    expect(sampleTrack(homeTrack(c, 5000, 420), 5420)).toMatchObject({ f: 0, l: 0 });
  });

  it("the winners advance in formation, stop at the column and fall back into line", () => {
    for (const c of withRoom(fleet("left")).map(still)) {
      const track = victoryTrack(c, START, FIELD);
      const xs = Array.from({ length: 400 }, (_, i) => toField(c, sampleTrack(track, START + i * 50)).x);
      expect(Math.max(...xs), c.key).toBeLessThan(FIELD.plate!.left);
      expect(Math.max(...xs), c.key).toBeGreaterThan(c.home.x + 20);
      expect(sampleTrack(track, trackEnd(track))).toMatchObject({ f: 0, l: 0 });
    }
  });

  it("a wreck leaves the line slowly and slows down", () => {
    for (const c of FLEETS.map(onPatrol)) {
      const drift = driftOf(c, 4000);
      const at = (s: number) => sampleDrift(drift, 4000 + s * 1000);
      const way = (a: Pose, b: Pose) => Math.hypot(b.f - a.f, b.l - a.l);
      expect(way(at(0), at(1)), c.key).toBeGreaterThan(5);
      expect(way(at(0), at(4)), c.key).toBeLessThan(300);
      expect(way(at(3), at(4))).toBeLessThan(way(at(0), at(1)));
    }
  });
});
