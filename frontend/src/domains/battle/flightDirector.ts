import { useEffect, useState } from "react";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import type { Bolt, Volley } from "./useBattleFx";
import { courseTo, flameOf, Flight, hullOf, jetsOf, scaleFor, type Jet, type Orders } from "./flightBody";
import {
  clamp,
  dirOf,
  freeSpace,
  isCapital,
  isFighter,
  isGround,
  seeded,
  sign,
  smooth,
  toField,
  withRoom,
  withSquads,
  type Craft,
  type Field,
  type Pose,
  type Side,
  type Sides,
  type Vec,
} from "./flightMath";
import { March, trackEnd } from "./groundMoves";
import { entryCourse, flyVictory, lastBlow, planVolley, recall, type Busy, type Flying, type PlannedShot } from "./manoeuvres";
import { stationOf, type Station } from "./patrols";
import styles from "./BattleOverlay.module.css";

/**
 * Flies both fleets. Every ship is a body with mass (`flightBody.ts`) that carries out orders; the
 * director gives the orders - come in, hold the station, attack, stand in formation for the viewer,
 * leave - and draws the next two seconds of every flight as keyframes: `translate` of the ship,
 * `rotate` of its hull (hit points and name plate stay level), and the flames of its thrusters by
 * their thrust (dark while it coasts). The browser's compositor flies them: no script, style or React
 * work per frame. ONE slow timer lays the next piece; an event replaces the rest from the place, the
 * speed and the angle the ship has at that moment, so no change of plan is ever a jump.
 *
 * Without motion (reduced motion, faction animations not "full", fast mode) there is no director:
 * the ships stay in formation and the volley measures them.
 */

/** Length of one piece of path and the time between its samples. The next piece is laid at least `SPARE_MS` before
 * the end: a page that is busy for a moment must not leave a ship standing at the end of its piece. */
const PIECE_MS = 2200;
const SPARE_MS = 800;
/** An event starts all pieces together; the next ones are laid up to this much earlier, not all in one tick. */
const SPREAD_MS = 400;
const SAMPLE_MS = 50;
/** A ship that moves less than this within a piece (px), a hull that turns less (degrees): set once, not animated.
 *  A running animation costs style in every frame of the page, also when it holds its ship still. */
const STILL_PX = 0.2;
const STILL_DEG = 0.2;
const span = (v: number[]) => Math.max(...v) - Math.min(...v);
/** How often the director looks who is due: a piece is laid up to this much late. */
const TICK_MS = 80;
/** A hovered side slows down to a stop within this time. */
const RAMP_MS = 160;
/** The formation has new sizes after a loss: ships grow within this time. */
const GROW_MS = 1150;
/** An early roll or a choice of the viewer: whoever is still on the way in burns for its place. */
const HURRY_MS = { light: 1500, heavy: 2300 } as const;

/** When the ships of a side come in (ms on the clock of the document). */
export type Entry = { at: number; of: Map<string, { from: number; land: number }> };

type Unit = {
  el: HTMLElement;
  hull: HTMLElement | null;
  jets: [Jet, HTMLElement][];
  craft: Craft;
  /** A ship is a body with mass; infantry and mechs walk. */
  flight: Flight | null;
  march: March | null;
  station: Station;
  task: "own" | "home" | "station" | "held";
  /** Until then it flies orders of its own (entrance, volley, victory). */
  busy: number;
  entering: boolean;
  /** Ground: clock of the side when it left its place. */
  since: number | null;
  /** The emergence of a war sun moves its hull, not the ship: the planner has to know. */
  ride: ((t: number) => Pose) | null;
  gone: "wreck" | "leaving" | null;
  grow: { t: number; from: number } | null;
  /** Damaged engines burn weakly. */
  weak: boolean;
  /** When the next piece is due. */
  due: number;
  anims: Animation[];
};

type SideState = {
  /** Clock of the quiet (ms): `clock` at the time `at`, running at `rate` on its way to `wish`. It
   * stands still while a unit of the side is hovered. */
  at: number;
  clock: number;
  rate: number;
  wish: number;
  hold: boolean;
  hover: boolean;
  /** Somebody flies orders of its own until then: hovering does not stop the clock. */
  busyUntil: number;
  /** The fleet has arrived. */
  ready: boolean;
  /** Clock when the present quiet began; everybody counts the drill from there. */
  quiet: number | null;
};
const newSide = (): SideState => ({
  at: 0, clock: 0, rate: 1, wish: 1, hold: false, hover: false, busyUntil: 0, ready: false, quiet: null,
});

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

/** The unit table under a formation: its upper edge and width, in the coordinates of the fleet. */
export function tableUnder(formation: HTMLElement) {
  const el = formation.parentElement?.querySelector<HTMLElement>("[data-roster]");
  return el?.offsetWidth ? { el, top: el.offsetTop, left: el.offsetLeft, width: el.offsetWidth } : null;
}

export class FlightDirector {
  private units = new Map<string, Unit>();
  private sides: Record<Side, SideState> = { left: newSide(), right: newSide() };
  private field: Field = { width: 0, height: 0, top: 0, bottom: { left: 0, right: 0 }, plate: null };
  private root: HTMLElement | null = null;
  private timer = 0;
  private settling = false;
  private plans = new Map<number, PlannedShot[]>();
  /** The field each side was read in last: another one gives its ships other places and stations. */
  private read: Partial<Record<Side, string>> = {};

  constructor(private readonly sunsAt: Sides<number> = { left: 0, right: 0 }) {}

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
    u.anims.forEach((f) => f.cancel());
    u.anims = [];
    for (const p of ["translate", "scale"]) u.el.style.removeProperty(p);
    u.hull?.style.removeProperty("rotate");
    for (const [, jet] of u.jets) for (const p of ["opacity", "scale"]) jet.style.removeProperty(p);
  }

  private lay(side?: Side) {
    for (const u of this.units.values()) if (!side || u.craft.side === side) u.due = 0;
    this.tick();
  }

  /** Reads the formation of one side again (composition, size or place changed). */
  sync(side: Side, formation: HTMLElement, ready: boolean, entry: Entry | null = null) {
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
    const read = [root.clientWidth, bottom, table?.top, table?.reach].join();
    const changed = this.read[side] !== read;
    this.read[side] = read;
    this.field = {
      width: root.clientWidth,
      height: root.clientHeight,
      plate: this.plate(),
      top,
      bottom: { ...this.field.bottom, [side]: bottom },
      tables: { ...this.field.tables, [side]: table },
    };
    // Also those under way: a course begun in the larger window goes on with the thrust of this one.
    for (const u of this.units.values()) if (u.flight) u.flight.k = scaleFor(this.field.width);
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
      seen.add(craft.key);
      const old = this.units.get(craft.key);
      const unit = old ?? this.enlist(craft, now, entry);
      this.wire(unit, nodes[i]);
      if (old && (changed || differs(old.craft, craft))) this.regroup(old, craft, now);
      this.fate(unit, now);
      this.units.set(craft.key, unit);
    });
    for (const [key, u] of this.units) {
      if (u.craft.side === side && !seen.has(key)) this.units.delete(key);
    }
    this.fence();
    this.sides[side].ready = ready;
    this.lay(side);
  }

  /** A new unit: on its way in, or in its place. */
  private enlist(craft: Craft, now: number, entry: Entry | null): Unit {
    const k = scaleFor(this.field.width);
    const unit: Unit = {
      el: null as unknown as HTMLElement,
      hull: null,
      jets: [],
      craft,
      flight: null,
      march: null,
      station: stationOf(craft, this.field, k),
      task: "home",
      busy: 0,
      entering: false,
      since: null,
      ride: null,
      gone: null,
      grow: null,
      weak: false,
      due: 0,
      anims: [],
    };
    if (isGround(craft)) {
      unit.march = new March(craft, this.field, (t) =>
        unit.since === null ? null : Math.max(0, this.clockAt(craft.side, t) - unit.since),
      );
      return unit;
    }
    const times = entry?.of.get(craft.key.slice(craft.side.length + 1));
    const land = entry && times ? entry.at + times.land : 0;
    if (entry && times && land > now) {
      const from = entry.at + times.from;
      const { state, orders } = entryCourse(craft, this.field, from, land);
      unit.flight = new Flight(hullOf(craft), k, orders, from, state);
      unit.task = "own";
      unit.busy = land;
      unit.entering = true;
    } else {
      unit.flight = new Flight(hullOf(craft), k, () => ({ f: 0, l: 0 }), now);
    }
    return unit;
  }

  /** The free space of every ship, worked out once for each field. */
  private fence() {
    for (const u of this.units.values()) if (u.flight) u.flight.inside = freeSpace(u.craft, this.field);
  }

  private wire(u: Unit, el: HTMLElement) {
    if (u.el !== el) {
      u.el = el;
      u.hull = el.querySelector<HTMLElement>("[data-hull]");
    }
    u.jets = [...el.querySelectorAll<HTMLElement>("[data-jet]")].map((j) => [j.dataset.jet as Jet, j]);
    u.weak = el.hasAttribute("data-damaged");
  }

  /** Its place, its size or its wing changed: it flies there from where it is. */
  private regroup(u: Unit, craft: Craft, now: number) {
    const was = u.craft;
    const dir = dirOf(craft.side);
    const [f, l] = [dir * (was.home.x - craft.home.x), was.home.y - craft.home.y];
    u.craft = craft;
    u.station = stationOf(craft, this.field, scaleFor(this.field.width));
    u.flight?.shift(now, f, l, u.task === "station");
    // The drill goes on from the new place: its orders are given again.
    if (u.task === "station") u.task = "home";
    u.march?.move(craft, this.field, now, f, l);
    const from = was.size / Math.max(1, craft.size);
    if (Math.abs(from - 1) > 0.01) u.grow = { t: now, from: from * this.growthAt(u, now) };
  }

  /** Destroyed or withdrawing. */
  private fate(u: Unit, now: number) {
    if (u.gone) return;
    if (u.el.hasAttribute("data-dying")) {
      u.gone = "wreck";
      u.march?.fall(now);
      const delay = parseFloat(u.el.style.getPropertyValue("--die-delay")) || 0;
      u.flight?.wreck(now, lastBlow(this.flying(u), now + delay + 80));
    } else if (u.el.hasAttribute("data-leaving")) {
      u.gone = "leaving";
      const { flight, craft } = u;
      if (!flight) return;
      // They turn away and burn: the light ships are round in a moment, the heavy ones take their time.
      const start = now + (isCapital(craft) ? 0 : 250) + seeded(craft.key, 71) * 450;
      const burn = sign(craft.key, 72) * (Math.PI - 0.1 * seeded(craft.key, 73));
      const power = flight.hull.flee;
      flight.command(now, (t) => (t < start ? { f: 0, l: 0 } : { f: 0, l: 0, burn, power }));
    }
  }

  /** Whoever is still on the way in goes to its place now; the ships keep the speed they have. */
  hurry(side: Side) {
    const now = performance.now();
    for (const u of this.units.values()) {
      if (u.craft.side !== side || !u.entering || now >= u.busy) continue;
      this.rush(u, now);
      u.due = 0;
    }
    this.tick();
  }
  private rush(u: Unit, now: number) {
    const ms = isCapital(u.craft) || u.flight!.hull.push < 20 ? HURRY_MS.heavy : HURRY_MS.light;
    u.entering = false;
    if (u.busy - now <= ms) return;
    u.busy = now + ms;
    u.flight!.command(now, courseTo(u.flight!.at(now), { f: 0, l: 0 }, now, ms, isFighter(u.craft) ? 2 : 16));
  }

  /** The viewer picks units of this side: everybody back in formation, and there they stay. */
  setHold(side: Side, hold: boolean) {
    if (this.sides[side].hold === hold) return;
    this.sides[side].hold = hold;
    this.sides[side].quiet = null;
    this.lay(side);
  }

  /** A unit of the side is under the pointer: the side stops where it is. */
  setHover(side: Side, hover: boolean) {
    this.sides[side].hover = hover;
  }

  /** The result of the volley is still hidden: everybody waits in formation for what follows. */
  setSettling(settling: boolean) {
    if (this.settling === settling) return;
    this.settling = settling;
    for (const s of [this.sides.left, this.sides.right]) s.quiet = null;
    this.lay();
  }

  /** The hull of this war sun is still coming out of its wormhole: where it is, or null = in its place. */
  setRide(el: Element, ride: Unit["ride"]) {
    for (const u of this.units.values()) if (u.el === el) u.ride = ride;
  }

  /**
   * A wormhole opens at `center`: the ships near it make room from `swell` on and are pushed aside at
   * `out`, when the sun comes through; then they steady themselves. A new call for the same `sun` replaces the last one.
   */
  gate(side: Side, center: Vec, swell: number, out: number, reach: number, sun = "") {
    const now = performance.now();
    const k = scaleFor(this.field.width);
    for (const u of this.units.values()) {
      const { craft, flight } = u;
      if (!flight || craft.side !== side || craft.asyncId === "ws") continue;
      const tag = `gate ${sun}`;
      flight.forget(tag, now);
      const [x, y] = [craft.home.x - center.x, craft.home.y - center.y];
      const far = Math.hypot(x, y) || 1;
      const near = clamp(1.25 - far / reach, 0, 1);
      if (near === 0) continue;
      const [f, l] = [(dirOf(side) * x) / far, y / far];
      const step = Math.min(24 * k, 8 + craft.room) * near;
      if (swell > now) flight.dodge({ from: swell, to: out + 2600, f: f * step, l: l * step, tag });
      const { push, twist, stun } = flight.hull;
      if (out > now) {
        flight.push({ t: out + far * 0.9, vf: f * push * near, vl: l * push * near, w: sign(craft.key, 81) * twist * 0.7 * near, stun, tag });
      }
      u.due = 0;
    }
    this.tick();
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

  /** The centre column may have another height than at the last `sync`. */
  private look() {
    this.field = { ...this.field, plate: this.plate() };
    this.fence();
  }

  /** These units fly orders of their own for a while. */
  private occupy(busy: Busy) {
    for (const [key, until] of busy) {
      const u = this.units.get(key);
      if (!u) continue;
      u.task = "own";
      u.busy = until;
      const s = this.sides[u.craft.side];
      s.busyUntil = Math.max(s.busyUntil, until);
      s.quiet = null;
    }
  }

  victory(side: Side) {
    const now = performance.now();
    this.look();
    const units = [...this.units.values()].filter((u) => u.craft.side === side && !u.gone);
    this.occupy(flyVictory(units.map((u) => this.flying(u)), now, this.field));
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
    const units = [...this.units.values()].filter((u) => u.gone !== "leaving");
    if (units.length === 0 || volley.phase === "BOMBARDMENT") return null;
    this.hurry("left");
    this.hurry("right");
    this.look();
    const { shots, busy } = planVolley({
      units: units.map((u) => this.flying(u)),
      bolts: volley.bolts,
      start: now,
      field: this.field,
      seed: volley.id % 1_000_003,
      afb: volley.phase === "AFB",
      travel,
    });
    this.occupy(busy);
    this.plans.set(volley.id, shots);
    this.lay();
    return shots;
  }

  element(key: string): HTMLElement | null {
    return this.units.get(key)?.el ?? null;
  }

  /** Field position of a unit's element `ms` from now (for effects that are not a volley). */
  locate(el: Element, ms: number): Vec | null {
    const t = performance.now() + ms;
    for (const u of this.units.values()) if (u.el === el) return toField(u.craft, this.poseOf(u, t));
    return null;
  }

  private poseOf(u: Unit, t: number): Pose {
    const pose = u.flight?.at(t) ?? u.march!.at(t);
    const ride = u.ride?.(t);
    return ride ? { f: pose.f + ride.f, l: pose.l + ride.l } : pose;
  }

  private flying(u: Unit): Flying {
    const due = u.craft.asyncId === "ws" ? this.sunsAt[u.craft.side] : 0;
    return { ...u.craft, due, at: (t) => this.poseOf(u, t), flight: u.flight ?? undefined, march: u.march ?? undefined };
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

  private growthAt(u: Unit, t: number) {
    return u.grow ? u.grow.from + (1 - u.grow.from) * smooth((t - u.grow.t) / GROW_MS) : 1;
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
      for (const u of this.units.values()) {
        if (u.craft.side !== side) continue;
        // The orders of the drill follow the clock: from here on they are others.
        if (u.task === "station") u.flight?.command(now);
        u.due = 0;
      }
    }
    for (const u of this.units.values()) if (now >= u.due) this.fly(u, now);
  };

  /** Orders of the drill: by the clock of the side, slower when the clock slows down. */
  private drill(u: Unit, quiet: number): Orders {
    const { side } = u.craft;
    const { station } = u;
    return (t) => {
      const order = station(Math.max(0, this.clockAt(side, t) - quiet));
      if (order.vf === undefined) return order;
      const rate = this.rateAt(this.sides[side], t);
      return { ...order, vf: order.vf * rate, vl: order.vl! * rate, af: order.af! * rate * rate, al: order.al! * rate * rate };
    };
  }

  /** What the unit does next (orders come in between the pieces of its path). */
  private decide(u: Unit, now: number) {
    if (u.gone) return;
    const s = this.sides[u.craft.side];
    if (u.march) return this.decideMarch(u, u.march, s, now);
    const flight = u.flight!;
    if (s.hold) {
      if (u.task === "held") return;
      if (u.entering && now < u.busy) this.rush(u, now);
      else u.busy = recall(this.flying(u), now, this.field);
      u.task = "held";
      return;
    }
    if (now < u.busy && u.task !== "held") return;
    u.entering = false;
    const task = s.ready && !this.settling && !u.ride ? "station" : "home";
    if (task === u.task) return;
    u.task = task;
    if (task === "station") {
      s.quiet ??= this.clockAt(u.craft.side, now);
      flight.command(now, this.drill(u, s.quiet));
    } else {
      flight.command(now, () => ({ f: 0, l: 0, power: 1 }));
    }
  }

  private decideMarch(u: Unit, march: March, s: SideState, now: number) {
    if (march.track && now >= trackEnd(march.track)) {
      march.track = null;
      u.since = null;
    }
    march.pulses = march.pulses.filter((p) => p.t + p.ms > now);
    if (!s.hold) u.task = "home";
    else if (u.task !== "held" && (march.track || u.since !== null)) {
      march.goHome(now, 420);
      u.task = "held";
    }
    if (!march.track && u.since === null && !s.hold && !this.settling && s.ready) {
      // One after the other, so a line never starts like one body.
      u.since = this.clockAt(u.craft.side, now) + seeded(u.craft.key, 61) * 900;
    }
  }

  /** Lays the next piece of path: samples the flight and hands it to the compositor. */
  private fly(u: Unit, now: number) {
    this.decide(u, now);
    const dir = dirOf(u.craft.side);
    // The next piece starts where a plan of its own ends: what comes then is decided there.
    const own = u.busy > now && u.task === "own" ? Math.min(PIECE_MS, u.busy - now) : PIECE_MS;
    // An even number: the flames have one frame for two of the path.
    const reserve = SPARE_MS + TICK_MS;
    const n = 2 * Math.ceil((own < PIECE_MS ? own + reserve : own) / (2 * SAMPLE_MS));
    if (u.grow && now > u.grow.t + GROW_MS) u.grow = null;
    const { flight, march } = u;
    flight?.trim(now);
    const move: Keyframe[] = [];
    const way: Pose[] = [];
    const turn: number[] = [];
    const burn = u.jets.map((): ({ opacity: number; length: number } | null)[] => []);
    for (let i = 0; i <= n; i += 1) {
      const t = now + i * SAMPLE_MS;
      const state = flight?.at(t);
      const pose = state ?? march!.at(t);
      const frame: Keyframe = { translate: `${(dir * pose.f).toFixed(1)}px ${pose.l.toFixed(1)}px` };
      if (u.grow) frame.scale = this.growthAt(u, t).toFixed(3);
      move.push(frame);
      way.push(pose);
      if (!state) continue;
      turn.push((dir * state.th * 180) / Math.PI);
      if (i % 2) continue;
      const thrust = jetsOf(state);
      u.jets.forEach(([jet], j) => {
        const flame = flameOf(thrust[jet], u.weak);
        // A flame is never quite still.
        flame.length *= 1 + 0.07 * Math.sin(t / 31 + j * 2 + u.craft.home.y);
        burn[j].push(flame.opacity > 0 ? flame : null);
      });
    }
    const still = !u.grow && span(way.map((p) => p.f)) < STILL_PX && span(way.map((p) => p.l)) < STILL_PX;
    const ms = n * SAMPLE_MS;
    const early = own < PIECE_MS ? 0 : seeded(u.craft.key, 91) * SPREAD_MS;
    u.due = now + ms - reserve - early;

    const old = u.anims;
    u.anims = [];
    if (still) u.el.style.setProperty("translate", String(move[0].translate));
    else this.play(u, u.el, move, now, ms);
    if (u.hull && flight) {
      const angle = (v: number) => `${v.toFixed(2)}deg`;
      if (span(turn) > STILL_DEG) this.play(u, u.hull, turn.map((v) => ({ rotate: angle(v) })), now, ms);
      else u.hull.style.setProperty("rotate", angle(turn[0]));
    }
    u.jets.forEach(([jet, el], j) => {
      // A thruster is dark most of the time, and dark it must cost nothing: every running animation is styled
      // again with every frame of the page. ONE animation from the first flame to the last: with two on
      // the same element the compositor flies neither.
      const lit = burn[j].flatMap((f, i) => (f ? [i] : []));
      // One lone spark is not worth an animation, unless it is the end of the flame before.
      if (lit.length === 0 || (lit.length === 1 && lit[0] > 0)) return;
      const [a, b] = [Math.max(0, lit[0] - 1), Math.min(n / 2, lit[lit.length - 1] + 1)];
      const flames = burn[j].slice(a, b + 1).map((f) => {
        const { opacity, length } = f ?? flameOf(0);
        return {
          opacity: opacity.toFixed(2),
          scale: jet === "drive" || jet === "bow" ? `${length.toFixed(2)} 1` : `1 ${length.toFixed(2)}`,
        };
      });
      this.play(u, el, flames, now + 2 * a * SAMPLE_MS, 2 * (b - a) * SAMPLE_MS, a === 0 ? "backwards" : "none");
    });
    old.forEach((f) => f.cancel());
  }

  private play(u: Unit, el: HTMLElement, frames: Keyframe[], start: number, duration: number, fill: FillMode = "both") {
    if (typeof el.animate !== "function") {
      Object.assign(el.style, frames[0]); // no Web Animations (jsdom): the pose of this moment
      return;
    }
    // "both": the frame that is drawn next may be a little older than `now`, and without its first pose the
    // ship would stand in its slot for that one frame.
    const flight = el.animate(frames, { duration, fill });
    flight.startTime = start;
    u.anims.push(flight);
  }
}

/** The place in the formation, the wing or a ship it covers changed. */
const differs = (a: Craft, b: Craft) =>
  Math.abs(a.home.x - b.home.x) + Math.abs(a.home.y - b.home.y) > 0.5 ||
  a.size !== b.size ||
  JSON.stringify(a.squad) !== JSON.stringify(b.squad);

/** The director of one open battle window, or null when the motion settings ask for none. */
export function useFlightDirector(
  /** The mounted field (the window is a portal: it is not there in the first effect). */
  field: HTMLElement | null,
  sunsAt?: Sides<number>,
): FlightDirector | null {
  const { reduced, fast, factionFx } = useMotionPolicy();
  const active = !reduced && !fast && factionFx === "full";
  const [director, setDirector] = useState<FlightDirector | null>(null);
  useEffect(() => {
    if (!active || !field) return;
    const next = new FlightDirector(sunsAt);
    next.attach(field);
    setDirector(next);
    return () => {
      next.detach();
      setDirector(null);
    };
  }, [active, field, sunsAt]);
  return director;
}
