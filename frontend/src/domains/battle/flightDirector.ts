import { useEffect, useState } from "react";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import type { Bolt, Volley } from "./useBattleFx";
import {
  aboveTable,
  clamp,
  dirOf,
  HOME,
  isFighter,
  isGround,
  seeded,
  smooth,
  toField,
  withRoom,
  withSquads,
  type Craft,
  type Field,
  type Pose,
  type Side,
  type Vec,
} from "./flightMath";
import {
  driftOf,
  homeTrack,
  planVolley,
  sampleDrift,
  samplePulse,
  sampleTrack,
  trackEnd,
  trackStart,
  victoryTrack,
  type Drift,
  type Flying,
  type PlannedShot,
  type Pulse,
  type Track,
} from "./manoeuvres";
import { patrolOf, wardOf, type Patrol } from "./patrols";
import styles from "./BattleOverlay.module.css";

/**
 * Plays the manoeuvres of both fleets. A flight is known in advance, so the director samples the
 * next second and a half into keyframes of `translate` and `scale` and the browser's compositor
 * flies them: no script, style or React work per frame, 50 ships cost as much as one. The sprites
 * never turn: thrust is told by the drive plume (`burnOf`) and a few percent of depth (`depthOf`).
 * ONE slow timer lays the next piece of path; an event (volley, choice, loss) replaces the rest.
 * All pieces share the document's clock, the one the plans are made in.
 *
 * Both properties belong to the director; the CSS animations of a ship (entry, explosion,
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
  /** Damaged engines burn weakly. */
  weak: boolean;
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

/** A dash forward comes a little closer to the viewer, a fall-back sinks away (`vf` in px/s). */
export const depthOf = (vf: number) => 1 + clamp(vf / 12_000, -0.05, 0.07);

/** Drive plume: long and bright in a dash, short and dim in a fall-back, a glow in between. */
export function burnOf(vf: number, vl: number, weak: boolean): { opacity: number; length: number } {
  const push = clamp(vf / 480, 0, 1);
  const side = clamp(Math.abs(vl) / 700, 0, 0.3);
  const back = clamp(-vf / 260, 0, 1);
  const glow = clamp(0.24 + 0.76 * push + side, 0, 1) * (1 - 0.7 * back);
  return { opacity: weak ? glow * 0.4 : glow, length: (0.45 + 2.1 * push + side) * (1 - 0.4 * back) };
}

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

/**
 * A war sun still sliding out of its wormhole (T-0160): the rest of its fleet is already
 * manoeuvring, it starts once its formation carries `data-emerged`.
 */
function emerging(u: { el: HTMLElement; craft: { asyncId: string } }): boolean {
  if (u.craft.asyncId !== "ws") return false;
  const formation = u.el.closest("[data-formation]");
  return formation !== null && !formation.hasAttribute("data-emerged");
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

/** The unit table under a formation: its upper edge and width, in the coordinates of the fleet. */
export function tableUnder(formation: HTMLElement) {
  const el = formation.parentElement?.querySelector<HTMLElement>("[data-roster]");
  return el?.offsetWidth ? { el, top: el.offsetTop, left: el.offsetLeft, width: el.offsetWidth } : null;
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
    for (const p of ["opacity", "scale"]) u.wake?.style.removeProperty(p);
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
    const fleet = formation.offsetParent as HTMLElement;
    const top = formation.offsetTop + fleet.offsetTop;
    const foot = parseFloat(getComputedStyle(formation).paddingBottom) || 0;
    const bottom = Math.max(top + 1, top + formation.offsetHeight - foot);
    const under = tableUnder(formation);
    const inner = under && fleet.offsetLeft + under.left + (side === "left" ? under.width : 0);
    const table = under && inner !== null
      ? { top: fleet.offsetTop + under.top, reach: side === "left" ? inner : root.clientWidth - inner }
      : undefined;
    const was = this.field.tables?.[side];
    const lower =
      this.field.bottom[side] !== bottom || was?.top !== table?.top || was?.reach !== table?.reach;
    this.field = {
      width: root.clientWidth,
      height: root.clientHeight,
      plate: this.plate(),
      top,
      bottom: { ...this.field.bottom, [side]: bottom },
      tables: { ...this.field.tables, [side]: table },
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
    const squads = withSquads(bare, (_, i) => Number(nodes[i].dataset.squad ?? 0));
    const seen = new Set<string>();
    withRoom(squads).forEach((craft, i) => {
      const el = nodes[i];
      seen.add(craft.key);
      const old = this.units.get(craft.key);
      const before = old ? toField(old.craft, this.pose(old, now)) : null;
      const unit: Unit = old ?? {
        el,
        wake: null,
        craft,
        patrol: () => HOME,
        since: null,
        track: null,
        recalled: false,
        pulses: [],
        drift: null,
        leaving: null,
        glide: null,
        weak: false,
        due: 0,
        flights: [],
      };
      unit.el = el;
      unit.wake = el.querySelector<HTMLElement>("[data-wake]");
      const moved =
        !old ||
        lower ||
        Math.abs(old.craft.home.x - craft.home.x) + Math.abs(old.craft.home.y - craft.home.y) > 0.5 ||
        // The wing or a ship it covers changed: it gets other orders from here on.
        JSON.stringify(old.craft.squad) !== JSON.stringify(craft.squad);
      const grown = old ? old.craft.size / Math.max(1, craft.size) : 1;
      if (moved) {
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
      unit.weak = el.hasAttribute("data-damaged");
      if (el.hasAttribute("data-dying") && !unit.drift) {
        // Infantry and mechs fall where they stand.
        unit.drift = isGround(craft)
          ? { t: now, from: this.pose(unit, now), vf: 0, vl: 0 }
          : driftOf(this.flying(unit), now);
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
    let [left, top] = [0, 0];
    for (let at: HTMLElement | null = el; at && at !== this.root; at = at.offsetParent as HTMLElement | null) {
      left += at.offsetLeft;
      top += at.offsetTop;
    }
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
    return {
      ...u.craft,
      at: (t) => this.pose(u, t),
      guards: (t) =>
        u.since === null || u.drift ? null : wardOf(u.craft, this.clockAt(u.craft.side, t)),
    };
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
    let base = HOME;
    if (u.track && t >= trackStart(u.track)) {
      if (t < trackEnd(u.track)) base = sampleTrack(u.track, t);
    } else if (u.since !== null) {
      const clock = this.clockAt(u.craft.side, t);
      base = u.patrol(Math.max(0, clock - u.since), clock);
    }
    if (u.leaving !== null) {
      const w = 1 - smooth((t - u.leaving) / 900);
      return { f: base.f * w, l: base.l * w };
    }
    for (const p of u.pulses) {
      const add = samplePulse(p, t);
      if (add) base = { f: base.f + add.f, l: base.l + add.l };
    }
    return base;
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
    if (!u.track && u.since === null && !state.hold && !this.settling && this.ready[side] && !emerging(u)) {
      // One after the other, so a fleet never starts like one body.
      const wait = isFighter(u.craft) ? 250 : 900;
      u.since = this.clockAt(side, now) + seeded(u.craft.squad?.key ?? u.craft.key, 61) * wait;
    }
  }

  /** Lays the next piece of path: samples the plan and hands it to the compositor. */
  private fly(u: Unit, now: number) {
    this.decide(u, now);
    const dir = dirOf(u.craft.side);
    const until = u.track ? Math.max(now + SAMPLE_MS, Math.min(now + PIECE_MS, trackEnd(u.track))) : now + PIECE_MS;
    const n = Math.ceil((until - now) / SAMPLE_MS);
    const flat = isGround(u.craft);
    const dead = u.drift !== null || u.leaving !== null;
    const move: Keyframe[] = [];
    const burn: Keyframe[] = [];
    let pose = this.pose(u, now);
    for (let i = 0; i <= n; i += 1) {
      const t = now + i * SAMPLE_MS;
      const next = this.pose(u, t + SAMPLE_MS);
      const glide = this.glideAt(u, t);
      const vf = ((next.f - pose.f) / SAMPLE_MS) * 1000;
      const vl = ((next.l - pose.l) / SAMPLE_MS) * 1000;
      move.push({
        translate: `${(dir * pose.f + glide.x).toFixed(1)}px ${(pose.l + glide.y).toFixed(1)}px`,
        scale: (glide.scale * (flat ? 1 : depthOf(vf))).toFixed(3),
      });
      if (u.wake) {
        const { opacity, length } = burnOf(vf, vl, u.weak);
        burn.push({ opacity: dead ? "0" : opacity.toFixed(2), scale: `${length.toFixed(2)} 1` });
      }
      pose = next;
    }
    u.due = now + (u.track && until < now + PIECE_MS ? n * SAMPLE_MS : PIECE_MS - 2 * TICK_MS);

    const old = u.flights;
    u.flights = [];
    this.play(u, u.el, move, now, n * SAMPLE_MS);
    if (u.wake) this.play(u, u.wake, burn, now, n * SAMPLE_MS);
    old.forEach((f) => f.cancel());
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
