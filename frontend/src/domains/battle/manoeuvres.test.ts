import { describe, expect, it } from "vitest";
import {
  aboveTable,
  dirOf,
  homeTrack,
  patrolOf,
  planVolley,
  RUN_BACK_MS,
  samplePulse,
  sampleTrack,
  toField,
  trackEnd,
  trackStart,
  victoryTrack,
  withRoom,
  type Craft,
  type Field,
  type Flying,
  type Side,
  type VolleyPlan,
} from "./manoeuvres";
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
    ...(asyncId === "ff" ? { squad: { key: `${side}/0`, home, reach: 40 } } : {}),
  };
}

const fleet = (side: Side) => [
  craft(side, "ff", 0, 560, 400),
  craft(side, "ff", 1, 530, 440),
  craft(side, "dd", 0, 440, 250),
  craft(side, "ca", 0, 340, 560),
  craft(side, "cv", 0, 220, 330),
  craft(side, "dn", 0, 110, 520),
];
const army = (side: Side) => [
  craft(side, "gf", 0, 480, 300),
  craft(side, "gf", 1, 480, 420),
  craft(side, "mf", 0, 300, 380),
];
const still = (c: Craft): Flying => ({ ...c, at: () => ({ f: 0, l: 0, h: 0 }) });
const FLEETS = withRoom([...fleet("left"), ...fleet("right")]);

const START = 1000;
const bolt = (from: Side, asyncId: string, shot: number, hit: boolean, delayMs: number): Bolt => ({
  id: `${from}-${asyncId}-${shot}`,
  from,
  hit,
  baseType: BASE[asyncId],
  shot,
  delayMs,
});
const BOLTS = (["left", "right"] as const).flatMap((side) =>
  ["ff", "ff", "dd", "ca", "cv", "dn"].map((id, i) =>
    bolt(side, id, i % 2, i % 3 === 0, 2600 + (side === "right" ? 1150 : 0) + i * 150),
  ),
);
const plan = (units = FLEETS.map(still), bolts = BOLTS, seed = 7): VolleyPlan =>
  planVolley({ units, bolts, start: START, field: FIELD, seed, travel: () => 900 });

/** The planned pose, as the director plays it: track (or place in the formation) plus pulses. */
function poseAt(p: VolleyPlan, c: Craft, t: number) {
  const track = p.tracks.get(c.key);
  const flying = track && t >= trackStart(track) && t < trackEnd(track);
  const base = flying ? sampleTrack(track, t) : { f: 0, l: 0, h: 0 };
  return (p.pulses.get(c.key) ?? []).reduce((sum, pulse) => {
    const add = samplePulse(pulse, t);
    return add ? { f: sum.f + add.f, l: sum.l + add.l, h: sum.h + add.h } : sum;
  }, base);
}
const byKey = (key: string) => FLEETS.find((c) => c.key === key)!;

describe("patrols", () => {
  it("start in the formation, move, and stay in the own half in front of the centre column", () => {
    for (const c of [...FLEETS, ...withRoom([...army("left"), ...army("right")])]) {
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

  it("never jump: fighters fly fast, capital ships hardly leave their place", () => {
    for (const c of FLEETS) {
      const patrol = patrolOf(c, FIELD);
      for (let t = 0; t < 60_000; t += 50) {
        const [a, b] = [patrol(t), patrol(t + 50)];
        expect(Math.hypot(b.f - a.f, b.l - a.l), `${c.key} at ${t}`).toBeLessThan(20);
      }
      if (c.asyncId === "dn" || c.asyncId === "cv") {
        for (let t = 0; t < 60_000; t += 500) {
          expect(Math.hypot(patrol(t).f, patrol(t).l)).toBeLessThan(16);
        }
      }
    }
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
    const p = plan();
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
  });

  it("fighters cross the middle around the column and are back in time, the others stay", () => {
    const p = plan();
    for (const c of FLEETS) {
      const track = p.tracks.get(c.key);
      if (!track) continue;
      expect(sampleTrack(track, trackEnd(track))).toMatchObject({ f: 0, l: 0 });
      let crossed = false;
      for (let t = trackStart(track); t <= trackEnd(track); t += 20) {
        const at = toField(c, sampleTrack(track, t));
        const past = dirOf(c.side) * (at.x - FIELD.width / 2) > 0;
        crossed ||= past;
        expect(at.x).toBeGreaterThan(-60);
        expect(at.x).toBeLessThan(FIELD.width + 60);
        if (Math.abs(at.x - FIELD.width / 2) < 20) {
          expect(at.y < FIELD.plate!.top || at.y > FIELD.plate!.bottom, c.key).toBe(true);
        }
      }
      expect(crossed, c.key).toBe(c.asyncId === "ff");
      if (c.asyncId === "ff") {
        const fired = Math.max(
          ...p.shots.filter((s) => s.shooter === c.key).map((s) => START + s.delayMs),
        );
        expect(trackEnd(track)).toBeLessThanOrEqual(fired + RUN_BACK_MS + 1);
      }
    }
  });

  it("flights continue from where the units are", () => {
    const flying = FLEETS.map((c) => ({ ...c, at: (t: number) => patrolOf(c, FIELD)(t) }));
    const p = plan(flying);
    for (const c of flying) {
      const track = p.tracks.get(c.key);
      if (!track) continue;
      const [a, b] = [c.at(trackStart(track)), sampleTrack(track, trackStart(track))];
      expect(Math.hypot(a.f - b.f, a.l - b.l), c.key).toBeLessThan(0.5);
    }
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

    const troops = withRoom([...army("left"), ...army("right")]).map(still);
    const p = plan(troops, [bolt("left", "gf", 0, true, 2500), bolt("left", "mf", 0, false, 2700)]);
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
    ["ff", "ff", "ff", "dd", "ca", "ca", "ca", "ca", "cv", "dn"].map((id, i) => {
      const base = craft(side, id, i, 60 + (i % 5) * 85, 0);
      const x = side === "left" ? base.home.x : small.width - (FIELD.width - base.home.x);
      const y = small.bottom[side] - base.foot - 4 - (i % 3) * 70;
      const home = { x, y };
      return { ...base, home, ...(base.squad ? { squad: { ...base.squad, home } } : {}) };
    });
  const units = withRoom([...crowd("left"), ...crowd("right")]);
  const check = (c: Craft, pose: { f: number; l: number }, what: string) => {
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

describe("recall and victory", () => {
  it("a recalled unit is in its place when the viewer can click", () => {
    const c = { ...FLEETS[0], at: () => ({ f: 300, l: -120, h: 1 }) };
    expect(sampleTrack(homeTrack(c, 5000, 420), 5420)).toMatchObject({ f: 0, l: 0 });
  });

  it("escorts fly on into the empty half and return, capital ships stop at the column", () => {
    for (const c of fleet("left").map(still)) {
      const track = victoryTrack(c, START, FIELD);
      const far = Math.max(
        ...Array.from({ length: 400 }, (_, i) => toField(c, sampleTrack(track, START + i * 50)).x),
      );
      const light = ["ff", "dd", "ca"].includes(c.asyncId);
      if (light) expect(far, c.key).toBeGreaterThan(FIELD.plate!.right);
      else expect(far, c.key).toBeLessThan(FIELD.plate!.left);
      expect(sampleTrack(track, trackEnd(track))).toMatchObject({ f: 0, l: 0 });
    }
  });
});
