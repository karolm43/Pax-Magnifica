import { useEffect, useState } from "react";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import type { Bolt, Volley } from "./useBattleFx";
import {
  aboveTable,
  dirOf,
  driftOf,
  homeTrack,
  patrolOf,
  planVolley,
  sampleDrift,
  samplePulse,
  sampleTrack,
  seeded,
  smooth,
  toField,
  trackEnd,
  trackStart,
  victoryTrack,
  withRoom,
  type Craft,
  type Drift,
  type Field,
  type Flying,
  type Patrol,
  type PlannedShot,
  type Pose,
  type Pulse,
  type Side,
  type Track,
  type Vec,
} from "./manoeuvres";
import styles from "./BattleOverlay.module.css";

/**
 * Plays the manoeuvres of both fleets. A flight is known in advance, so the director samples the
 * next second and a half into keyframes of `translate`, `rotate` and `scale` and the browser's
 * compositor flies them: no script, style or React work per frame, 50 ships cost as much as one.
 * ONE slow timer lays the next piece of path; an event (volley, choice, loss) replaces the rest.
 * All pieces share the document's clock, the one the plans are made in.
 *
 * The three properties belong to the director; the CSS animations of a ship (entry, explosion,
 * retreat) use `transform` and run on top, so a ship explodes where it flies.
 *
 * Without motion (reduced motion, faction animations not "full", fast mode) there is no director:
 * the ships stay in formation and the volley measures them as before.
 */

/** Back in formation before the viewer can click: shorter than a reaction to a new prompt. */
const PICK_HOME_MS = 420;
const GLIDE_MS = 1150;
/** Length of one piece of path, the time between its samples and the timer that lays the next. */
const PIECE_MS = 1500;
const SAMPLE_MS = 50;
const TICK_MS = 80;
/** A hovered side slows down to a stop within this time. */
const RAMP_MS = 160;

type Unit = {
  el: HTMLElement;
  hull: HTMLElement | null;
  wake: HTMLElement | null;
  craft: Craft;
  patrol: Patrol;
  /** Side clock when the patrol started; null = in formation (or on a track). */
  since: number | null;
  /** Planned flight; before its first knot the unit keeps patrolling. */
  track: Track | null;
  /** The track is the short way back for a choice of the viewer. */
  recalled: boolean;
  pulses: Pulse[];
  drift: Drift | null;
  leaving: number | null;
  /** The place in the formation moved: this offset fades out along a curve. */
  glide: { t: number; x: number; y: number; scale: number } | null;
  list: number;
  /** The piece of path in the air: its start and the heading / bank of every sample. */
  piece: { t: number; heads: number[]; banks: number[] };
  /** When the next piece is due. */
  due: number;
  flights: Animation[];
};

type SideState = {
  /** Patrol clock (ms): `clock` at the time `at`, running at `rate` on its way to `wish`. It
   * stands still while a unit of the side is hovered. */
  at: number;
  clock: number;
  rate: number;
  wish: number;
  hold: boolean;
  hover: boolean;
  /** Shots of a volley are planned until then: hovering does not stop the flight. */
  busyUntil: number;
};

const turn = (from: number, to: number) => {
  const d = (to - from) % (Math.PI * 2);
  return d > Math.PI ? d - Math.PI * 2 : d < -Math.PI ? d + Math.PI * 2 : d;
};

/** Centre of a unit in the field WITHOUT transforms (offsets, not `getBoundingClientRect`). */
function layoutCenter(node: HTMLElement, root: HTMLElement): Vec {
  let x = node.offsetWidth / 2;
  // The hull is the first child: name plate and hit points hang below the ship.
  const hull = node.firstElementChild as HTMLElement | null;
  let y = hull?.offsetHeight ? hull.offsetTop + hull.offsetHeight / 2 : node.offsetHeight / 2;
  let el: HTMLElement | null = node;
  while (el && el !== root) {
    x += el.offsetLeft;
    y += el.offsetTop;
    el = el.offsetParent as HTMLElement | null;
  }
  return { x, y };
}

/** Lower end of a unit with its name plate and hit points, without transforms. */
function layoutBottom(node: HTMLElement, root: HTMLElement): number {
  let y = node.offsetHeight;
  let el: HTMLElement | null = node;
  while (el && el !== root) {
    y += el.offsetTop;
    el = el.offsetParent as HTMLElement | null;
  }
  return y;
}

export class FlightDirector {
  private units = new Map<string, Unit>();
  private sides: Record<Side, SideState> = {
    left: { at: 0, clock: 0, rate: 1, wish: 1, hold: false, hover: false, busyUntil: 0 },
    right: { at: 0, clock: 0, rate: 1, wish: 1, hold: false, hover: false, busyUntil: 0 },
  };
  private field: Field = { width: 0, height: 0, top: 0, bottom: { left: 0, right: 0 }, plate: null };
  private root: HTMLElement | null = null;
  private timer = 0;
  private settling = false;
  private plans = new Map<number, PlannedShot[]>();

  attach(root: HTMLElement) {
    this.root = root;
    const now = performance.now();
    for (const s of [this.sides.left, this.sides.right]) s.at = now;
    document.addEventListener("visibilitychange", this.onVisibility);
    this.onVisibility();
  }

  detach() {
    window.clearInterval(this.timer);
    document.removeEventListener("visibilitychange", this.onVisibility);
    for (const u of this.units.values()) this.clear(u);
    this.units.clear();
    this.root = null;
  }

  /** Nothing is laid while the tab is hidden; the fleets are simply further on when it is back. */
  private onVisibility = () => {
    window.clearInterval(this.timer);
    if (document.hidden) return;
    this.timer = window.setInterval(this.tick, TICK_MS);
    this.tick();
  };

  private clear(u: Unit) {
    u.flights.forEach((f) => f.cancel());
    u.flights = [];
    for (const p of ["translate", "scale"]) u.el.style.removeProperty(p);
    for (const p of ["rotate", "scale"]) u.hull?.style.removeProperty(p);
    u.wake?.style.removeProperty("opacity");
  }

  private lay(side?: Side) {
    for (const u of this.units.values()) if (!side || u.craft.side === side) u.due = 0;
    this.tick();
  }
  /** Reads the formation of one side again (composition, size or place changed). */
  sync(side: Side, formation: HTMLElement, flying: boolean) {
    const root = this.root;
    if (!root) return;
    const now = performance.now();
    const top = formation.offsetTop + (formation.offsetParent as HTMLElement | null)!.offsetTop;
    const bottom = Math.max(top + 1, top + formation.offsetHeight);
    const lower = this.field.bottom[side] !== bottom;
    this.field = {
      width: root.clientWidth,
      height: root.clientHeight,
      plate: this.plate(),
      top,
      bottom: { ...this.field.bottom, [side]: bottom },
    };
    const nodes = [...formation.querySelectorAll<HTMLElement>("[data-ship-id]")];
    const bare = nodes.map((el): Craft => {
      const home = layoutCenter(el, root);
      return {
        key: `${side}:${el.dataset.shipId}`,
        side,
        asyncId: el.dataset.base ?? "",
        baseType: el.dataset.shipBase ?? "",
        size: el.offsetWidth,
        home,
        foot: Math.max(el.offsetWidth / 2, layoutBottom(el, root) - home.y),
        room: 0,
      };
    });
    const squads = new Map<string, Craft[]>();
    bare.forEach((c, i) => {
      if (c.asyncId !== "ff") return;
      const key = `${side}/${nodes[i].dataset.squad ?? 0}`;
      squads.set(key, [...(squads.get(key) ?? []), c]);
    });
    for (const [key, list] of squads) {
      const mean = (pick: (c: Craft) => number) => list.reduce((s, c) => s + pick(c), 0) / list.length;
      const home = { x: mean((c) => c.home.x), y: mean((c) => c.home.y) };
      const reach = Math.max(
        ...list.map((c) => Math.hypot(c.home.x - home.x, c.home.y - home.y) + c.size / 2),
      );
      for (const c of list) c.squad = { key, home, reach };
    }
    const seen = new Set<string>();
    withRoom(bare).forEach((craft, i) => {
      const el = nodes[i];
      seen.add(craft.key);
      const old = this.units.get(craft.key);
      const before = old ? toField(old.craft, this.pose(old, now)) : null;
      const unit: Unit = old ?? {
        el,
        hull: null,
        wake: null,
        craft,
        patrol: () => ({ f: 0, l: 0, h: 0 }),
        since: null,
        track: null,
        recalled: false,
        pulses: [],
        drift: null,
        leaving: null,
        glide: null,
        list: 0,
        piece: { t: now, heads: [0], banks: [0] },
        due: 0,
        flights: [],
      };
      unit.el = el;
      unit.hull = el.firstElementChild as HTMLElement | null;
      unit.wake = el.querySelector<HTMLElement>("[data-wake]");
      const moved =
        !old ||
        lower ||
        Math.abs(old.craft.home.x - craft.home.x) + Math.abs(old.craft.home.y - craft.home.y) > 0.5;
      const grown = old ? old.craft.size / Math.max(1, craft.size) : 1;
      const space = craft.asyncId !== "gf" && craft.asyncId !== "mf";
      if (moved || old?.craft.squad?.reach !== craft.squad?.reach) {
        unit.craft = craft;
        unit.patrol = patrolOf(craft, this.field);
      }
      if (before && moved && !unit.drift) {
        // Continue from where the unit is: the old offset fades out on a curve.
        const after = toField(craft, this.pose(unit, now));
        const rest = this.glideAt(unit, now);
        const x = before.x - after.x + rest.x;
        const y = before.y - after.y + rest.y;
        if (Math.abs(x) + Math.abs(y) > 1 || Math.abs(grown - 1) > 0.01) {
          unit.glide = { t: now, x, y, scale: grown };
        }
      }
      // A damaged ship keeps a list until the end of the battle.
      unit.list =
        space && el.hasAttribute("data-damaged")
          ? (seeded(craft.key, 41) < 0.5 ? -1 : 1) * (0.09 + seeded(craft.key, 42) * 0.08)
          : 0;
      if (el.hasAttribute("data-dying") && !unit.drift) {
        // Infantry and mechs fall where they stand.
        unit.drift = space
          ? driftOf(this.flying(unit), now)
          : { t: now, from: this.pose(unit, now), vf: 0, vl: 0, spin: 0 };
      }
      if (el.hasAttribute("data-leaving")) unit.leaving ??= now;
      this.units.set(craft.key, unit);
    });
    for (const [key, u] of this.units) {
      if (u.craft.side === side && !seen.has(key)) this.units.delete(key);
    }
    this.ready[side] = flying;
    this.lay(side);
  }
  private ready: Record<Side, boolean> = { left: false, right: false };

  /** The viewer picks units of this side: everybody back in formation, and there they stay. */
  setHold(side: Side, hold: boolean) {
    if (this.sides[side].hold === hold) return;
    this.sides[side].hold = hold;
    this.lay(side);
  }

  /** A unit of the side is under the pointer: the side stops where it is. */
  setHover(side: Side, hover: boolean) {
    this.sides[side].hover = hover;
  }

  /** The result of the volley is still hidden; units that are home wait there for what follows. */
  setSettling(settling: boolean) {
    if (this.settling === settling) return;
    this.settling = settling;
    this.lay();
  }

  /** The centre column right now: it grows and shrinks with its content. */
  private plate(): Field["plate"] {
    const el = this.root?.querySelector<HTMLElement>(`.${styles.center}`);
    if (!el) return null;
    const { offsetLeft: left, offsetTop: top } = el;
    return { left, right: left + el.offsetWidth, top, bottom: top + el.offsetHeight };
  }

  victory(side: Side) {
    const now = performance.now();
    this.field.plate = this.plate();
    for (const u of this.units.values()) {
      if (u.craft.side !== side || u.drift || u.leaving !== null) continue;
      u.track = victoryTrack(this.flying(u), now, this.field);
      u.recalled = false;
    }
    this.lay(side);
  }

  /** Plans the volley once (effects may run twice) and starts its flights. Null = nobody to fly. */
  launch(
    volley: Volley,
    travel: (shooter: Craft, bolt: Bolt) => number,
  ): PlannedShot[] | null {
    const known = this.plans.get(volley.id);
    if (known) return known;
    const now = performance.now();
    const units = [...this.units.values()].filter((u) => u.leaving === null);
    if (units.length === 0 || volley.phase === "BOMBARDMENT") return null;
    this.field.plate = this.plate();
    const plan = planVolley({
      units: units.map((u) => this.flying(u)),
      bolts: volley.bolts,
      start: now,
      field: this.field,
      seed: volley.id % 1_000_003,
      afb: volley.phase === "AFB",
      settle: this.settling,
      travel,
    });
    let end = now;
    for (const u of units) {
      const track = plan.tracks.get(u.craft.key);
      if (track && !u.drift) {
        u.track = track;
        u.recalled = false;
        end = Math.max(end, trackEnd(track));
      }
      u.pulses = [...u.pulses.filter((p) => p.t + p.ms > now), ...(plan.pulses.get(u.craft.key) ?? [])];
    }
    for (const side of ["left", "right"] as const) {
      this.sides[side].busyUntil = Math.max(this.sides[side].busyUntil, end);
    }
    this.plans.set(volley.id, plan.shots);
    this.lay();
    return plan.shots;
  }

  element(key: string): HTMLElement | null {
    return this.units.get(key)?.el ?? null;
  }

  /** Field position of a unit's element `ms` from now (for effects that are not a volley). */
  locate(el: Element, ms: number): Vec | null {
    const now = performance.now();
    for (const u of this.units.values()) {
      if (u.el !== el) continue;
      const g = this.glideAt(u, now + ms);
      const p = toField(u.craft, this.pose(u, now + ms));
      return { x: p.x + g.x, y: p.y + g.y };
    }
    return null;
  }

  private flying(u: Unit): Flying {
    return { ...u.craft, at: (t) => this.pose(u, t) };
  }

  private clockAt(side: Side, t: number) {
    const s = this.sides[side];
    const d = Math.max(0, t - s.at);
    const ramp = Math.abs(s.wish - s.rate) * RAMP_MS;
    const on = Math.min(d, ramp);
    return s.clock + s.rate * on + (Math.sign(s.wish - s.rate) * on * on) / (2 * RAMP_MS) + s.wish * (d - on);
  }

  private rateAt(s: SideState, t: number) {
    const way = Math.min(Math.abs(s.wish - s.rate), Math.max(0, t - s.at) / RAMP_MS);
    return s.rate + Math.sign(s.wish - s.rate) * way;
  }

  /** The planned pose at any time from now on (a flight in progress is fully predictable). */
  private pose(u: Unit, t: number): Pose {
    return aboveTable(u.craft, this.field, this.planned(u, t));
  }

  private planned(u: Unit, t: number): Pose {
    if (u.drift) return sampleDrift(u.drift, t);
    let base: Pose = { f: 0, l: 0, h: 0 };
    if (u.track && t >= trackStart(u.track)) {
      if (t < trackEnd(u.track)) base = sampleTrack(u.track, t);
    } else if (u.since !== null) {
      base = u.patrol(Math.max(0, this.clockAt(u.craft.side, t) - u.since));
    }
    if (u.leaving !== null) {
      const w = 1 - smooth((t - u.leaving) / 900);
      return { f: base.f * w, l: base.l * w, h: base.h * w };
    }
    let roll = 0;
    for (const p of u.pulses) {
      const add = samplePulse(p, t);
      if (!add) continue;
      base = { f: base.f + add.f, l: base.l + add.l, h: base.h + add.h };
      roll += add.roll ?? 0;
    }
    return { ...base, roll };
  }

  private glideAt(u: Unit, t: number): { x: number; y: number; scale: number } {
    if (!u.glide) return { x: 0, y: 0, scale: 1 };
    const k = (t - u.glide.t) / GLIDE_MS;
    if (k >= 1) return { x: 0, y: 0, scale: 1 };
    const w = 1 - smooth(k);
    const { x, y } = u.glide;
    // Sideways bulge: the gap is closed in a curve, not on a rail.
    const bow = Math.sin(Math.PI * smooth(k)) * 0.22 * (seeded(u.craft.key, 51) < 0.5 ? -1 : 1);
    return { x: x * w - y * bow, y: y * w + x * bow, scale: 1 + (u.glide.scale - 1) * w };
  }

  private tick = () => {
    if (!this.root) return;
    const now = performance.now();
    for (const side of ["left", "right"] as const) {
      const s = this.sides[side];
      const wish = s.hover && now > s.busyUntil ? 0 : 1;
      if (wish === s.wish) continue;
      const [clock, rate] = [this.clockAt(side, now), this.rateAt(s, now)];
      Object.assign(s, { at: now, clock, rate, wish });
      for (const u of this.units.values()) if (u.craft.side === side) u.due = 0;
    }
    for (const u of this.units.values()) if (now >= u.due) this.fly(u, now);
  };

  /** What the unit does next (orders come in between the pieces of its path). */
  private decide(u: Unit, now: number) {
    const { side } = u.craft;
    const state = this.sides[side];
    if (u.track && now >= trackEnd(u.track)) {
      u.track = null;
      u.since = null;
    }
    u.pulses = u.pulses.filter((p) => p.t + p.ms > now);
    if (u.drift || u.leaving !== null) return;
    if (!state.hold) u.recalled = false;
    else if (!u.recalled && (u.track || u.since !== null)) {
      u.track = homeTrack(this.flying(u), now, PICK_HOME_MS);
      u.recalled = true;
    }
    if (!u.track && u.since === null && !state.hold && !this.settling && this.ready[side]) {
      // One after the other, so a fleet never starts like one body.
      u.since = this.clockAt(side, now) + seeded(u.craft.squad?.key ?? u.craft.key, 61) * 900;
    }
  }

  /** Lays the next piece of path: samples the plan and hands it to the compositor. */
  private fly(u: Unit, now: number) {
    this.decide(u, now);
    const { side, asyncId } = u.craft;
    const state = this.sides[side];
    const dir = dirOf(side);
    const until = u.track ? Math.max(now + SAMPLE_MS, Math.min(now + PIECE_MS, trackEnd(u.track))) : now + PIECE_MS;
    const n = Math.ceil((until - now) / SAMPLE_MS);
    const small = asyncId === "ff" || asyncId === "dd" || asyncId === "ca";
    // Heading and bank follow the course with some inertia, also across two pieces.
    const k = Math.min(u.piece.heads.length - 1, Math.max(0, (now - u.piece.t) / SAMPLE_MS));
    const before = (list: number[]) => {
      const i = Math.floor(k);
      return list[i] + ((list[i + 1] ?? list[i]) - list[i]) * (k - i);
    };
    let heading = before(u.piece.heads);
    let bank = before(u.piece.banks);
    const heads: number[] = [];
    const banks: number[] = [];
    const move: Keyframe[] = [];
    const attitude: Keyframe[] = [];
    const dt = SAMPLE_MS / 1000;
    let way = 0;
    let last: Pose | null = null;
    for (let i = 0; i <= n; i += 1) {
      const t = now + i * SAMPLE_MS;
      const pose = this.pose(u, t);
      const glide = this.glideAt(u, t);
      const frozen = !u.track && !u.drift && this.rateAt(state, t) < 0.5;
      const wish = frozen ? heading : asyncId === "ws" ? pose.h * 0.25 : pose.h + u.list;
      const step = i === 0 ? 0 : turn(heading, wish) * (1 - Math.exp(-dt * 9));
      heading += step;
      const lean = small ? Math.min(0.42, Math.abs(step / dt) * 0.16) : 0;
      if (i > 0) bank += (lean - bank) * (1 - Math.exp(-dt * 6));
      heads.push(heading);
      banks.push(bank);
      if (last) way += Math.hypot(pose.f - last.f, pose.l - last.l);
      last = pose;
      move.push({
        translate: `${(dir * pose.f + glide.x).toFixed(1)}px ${(pose.l + glide.y).toFixed(1)}px`,
        scale: glide.scale.toFixed(3),
      });
      attitude.push({
        rotate: `${((dir * heading * 180) / Math.PI).toFixed(1)}deg`,
        scale: `1 ${(Math.cos(pose.roll ?? 0) * (1 - bank)).toFixed(2)}`,
      });
    }
    u.piece = { t: now, heads, banks };
    u.due = now + (u.track && until < now + PIECE_MS ? n * SAMPLE_MS : PIECE_MS - 2 * TICK_MS);

    const old = u.flights;
    u.flights = [];
    this.play(u, u.el, move, now, n * SAMPLE_MS);
    if (u.hull) {
      if (u.leaving === null) this.play(u, u.hull, attitude, now, n * SAMPLE_MS);
      // The turn of a retreat is a CSS animation: it goes on from the heading the ship has now.
      else if (!u.hull.style.rotate) u.hull.style.rotate = String(attitude[0].rotate);
    }
    old.forEach((f) => f.cancel());
    if (u.wake) {
      const speed = way / ((n * SAMPLE_MS) / 1000);
      const glow = u.drift || u.leaving !== null ? 0 : Math.min(1, speed / 300);
      u.wake.style.opacity = glow.toFixed(1);
    }
  }

  private play(u: Unit, el: HTMLElement, frames: Keyframe[], now: number, duration: number) {
    if (typeof el.animate !== "function") {
      Object.assign(el.style, frames[0]); // no Web Animations (jsdom): the pose of this moment
      return;
    }
    const flight = el.animate(frames, { duration, fill: "forwards" });
    flight.startTime = now;
    u.flights.push(flight);
  }
}
/** The director of one open battle window, or null when the motion settings ask for none. */
export function useFlightDirector(
  /** The mounted field (the window is a portal: it is not there in the first effect). */
  field: HTMLElement | null,
): FlightDirector | null {
  const { reduced, fast, factionFx } = useMotionPolicy();
  const active = !reduced && !fast && factionFx === "full";
  const [director, setDirector] = useState<FlightDirector | null>(null);
  useEffect(() => {
    if (!active || !field) return;
    const next = new FlightDirector();
    next.attach(field);
    setDirector(next);
    return () => {
      next.detach();
      setDirector(null);
    };
  }, [active, field]);
  return director;
}
