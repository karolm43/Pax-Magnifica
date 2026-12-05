import type { Point } from "@/entities/data/types";

/**
 * Multi-hop flight paths for the map replay (physical ship movement).
 *
 * A path is the ship's start point plus ordered legs. A `lane` leg flies to its point; a
 * `jump` leg crosses a wormhole: the ship shrinks into a swirl at the entry point and emerges
 * at the leg's point. A `portal` leg crosses a Fracture ingress/egress instead: the ship
 * streaks into a tear in space and shoots out of the linked one (unlike a wormhole swirl).
 * A `breach` leg crosses two active breaches (Crimson Rebellion, RULES.md 62.28): the same
 * violent dive, but through a burning crimson rift at the centre of each system.
 * Consecutive lane legs form one smooth chain (Catmull-Rom through the waypoints) with
 * launch/braking easing at the chain ends only, so a ship cruises through the systems it
 * passes. Anomalies change the flight: leaving a gravity rift slingshots the ship (faster,
 * glowing), entering a nebula damps it (slower, dimmed), an asteroid field slows it while its
 * Antimass Deflectors glow around the hull and fling the rocks away (no weaving - the ship
 * holds its line), a supernova scorches it (hot glow, shaking). A ship that spent Gravity
 * Drive wraps itself in a gravity field for the whole flight.
 *
 * A war sun never flies (user decision 2026-12-04): its whole move, however long, is one `gate`
 * leg. A gate opens where it stands, it sinks in, and comes out of a second gate at its
 * destination, always upright.
 *
 * Everything here is pure: the replay planner uses it for timing and effects, the flight
 * hook for keyframes, so what is drawn always matches the replay duration.
 */

/**
 * `swallow`: the ship failed its gravity rift roll - the leg's point is the rift's center,
 * where it spirals into a black hole and is gone (always the last leg).
 */
export type FlightLegKind = "lane" | "jump" | "portal" | "breach" | "swallow" | "gate";
export type FlightAnomaly = "rift" | "nebula" | "asteroid" | "supernova";

export type FlightLeg = Point & {
  kind: FlightLegKind;
  /** Anomaly of the system this leg ENDS in (where the ship arrives or passes through). */
  anomaly?: FlightAnomaly;
  /**
   * The system this leg ENDS in holds another player's ships and the ship only passes
   * through it (legal only with a pass-through permit, e.g. Y'sia Y'ssrila): it slips
   * through translucent, like a chameleon (RULES.md 64.5).
   */
  cloak?: boolean;
  /** `swallow` only: the unit never turns, so it sinks straight in instead of circling. */
  upright?: boolean;
};

/** Units that travel through gates and never turn on the board: war suns (map unit id). */
export function travelsByGate(unitId: string): boolean {
  return unitId === "ws";
}

/** The whole move of a war sun, whatever the route: one gate here, one at `arrival`. */
export function gateLegs(arrival: Point): FlightLeg[] {
  return [{ x: arrival.x, y: arrival.y, kind: "gate" }];
}

export type FlightEffectKind =
  | "wormholeIn"
  | "wormholeOut"
  | "portalIn"
  | "portalOut"
  | "breachIn"
  | "breachOut"
  | "riftWarp"
  | "nebulaDamp"
  | "asteroidDust"
  | "supernovaFlare"
  | "gravityDrive"
  | "cannonFlash"
  | "cannonImpact"
  | "blackHole"
  | "gateIn"
  | "gateOut";

/** A board effect along the path, timed relative to the flight start. */
export type FlightEffect = Point & {
  kind: FlightEffectKind;
  atMs: number;
  durationMs: number;
};

export const NATIVE_NORTHWEST_ANGLE = -135;
/** Wormhole crossing: shrink into the swirl, a beat of nothing, emerge. */
export const JUMP_MS = 1800;
/**
 * Ignition: the ship lifts off and its engines spool up, without turning. It comes about
 * onto its course while it gains speed and swings to its parked heading while it brakes,
 * so it never pivots in place (user decision: "too much rotation, not flying").
 * Settle: it sets down on the board once stopped.
 */
export const IGNITION_MS = 380;
export const SETTLE_MS = 300;
/**
 * War sun gate, ms from the start of the move: the entry gate opens (the war sun at rest), it
 * sinks in, a beat of nothing, the exit gate opens, it emerges and settles. Fixed length, however
 * many systems the move crosses. `EFFECT_DURATION_MS.gateIn / gateOut` run on the same clock:
 * the entry gate closes while nothing is on the board, the exit gate as the war sun settles.
 */
export const GATE_MS = 3000;
export const GATE_SINK_AT = 450;
export const GATE_GONE_AT = 1200;
export const GATE_EXIT_OPENS_AT = 1350;
export const GATE_EMERGE_AT = 1750;
const GATE_OUT_AT = 2600;
const GATE_STEPS = 12;
/** How bright the war sun flares at the threshold (like `emerge*` in the battle window). */
const GATE_LIGHT = 1.2;
/**
 * Longest stretch of a flight spent coming about (start) or swinging to park (end): short,
 * so a ship holds its course for most of the flight instead of weaving (user decision
 * 2026-11-28: "too wiggly - ships should move like ships"). On short hops the turn still takes
 * `TURN_MIN_MS`, so the nose comes round instead of snapping.
 */
const TURN_WINDOW_MS = 800;
const TURN_WINDOW_SHARE = 0.22;
const TURN_MIN_MS = 520;
const TURN_MAX_SHARE = 0.4;
/**
 * From a wormhole to a berth this close (px) the ship emerges in its parked heading and glides
 * into place, instead of turning onto a tiny course and straight back.
 */
const BERTH_HOP_PX = 150;
/** The nose steers toward the path this far ahead (px), so turns lead into corners. */
const LOOK_AHEAD_PX = 120;
/**
 * Curve tension through the systems on the way (0.5 = Catmull-Rom). Lower = a straighter
 * course that only rounds the corners, no S-bends between hexes.
 */
const PATH_TENSION = 0.25;
/** Lifted off the board in flight: slightly bigger, with a deeper shadow below. */
const LIFT_SCALE = 0.1;
const JUMP_SHRINK = 0.42;
const JUMP_HIDDEN = 0.16;
/**
 * Fracture ingress/egress: quicker and more violent than a wormhole. The ship accelerates
 * into the tear stretching into a streak, flashes out, and shoots out of the linked tear.
 */
export const PORTAL_MS = 1500;
const PORTAL_DIVE = 0.4;
const PORTAL_EMERGE = 0.55;
/** How far past the tear the streak carries (px), in and out. */
const PORTAL_STREAK_PX = 42;
const RIFT_SPEED = 1.55;
const NEBULA_SPEED = 0.62;
const ASTEROID_SPEED = 0.8;
/** Distance (px, along the path) around an asteroid field / supernova that the ship feels it. */
const HAZARD_REACH_PX = 115;
/**
 * Antimass Deflectors: the field around the hull is fully up within SHIELD_FULL_PX of an
 * asteroid field and ramps up / down over the next SHIELD_RAMP_PX (distance along the path).
 */
const SHIELD_FULL_PX = 70;
const SHIELD_RAMP_PX = 70;
/** Supernova buffeting (px). */
const SHAKE_PX = 2.4;
/**
 * Slipping through rival ships: fully translucent within CLOAK_FULL_PX of the system's
 * waypoint, fading in / out over the next CLOAK_RAMP_PX; CLOAK_FADE of the opacity goes.
 */
const CLOAK_FULL_PX = 60;
const CLOAK_RAMP_PX = 90;
const CLOAK_FADE = 0.72;
export const EFFECT_DURATION_MS: Record<FlightEffectKind, number> = {
  wormholeIn: 1100,
  wormholeOut: 1100,
  portalIn: 1000,
  portalOut: 1000,
  breachIn: 1150,
  breachOut: 1150,
  riftWarp: 1100,
  nebulaDamp: 1500,
  asteroidDust: 1600,
  supernovaFlare: 1400,
  gravityDrive: 2200,
  cannonFlash: 420,
  cannonImpact: 800,
  blackHole: 3300,
  gateIn: 1550,
  gateOut: 1600,
};
/** The effect starts a beat before the ship reaches the system. */
const ANOMALY_EFFECT: Record<FlightAnomaly, { kind: FlightEffectKind; leadMs: number }> = {
  rift: { kind: "riftWarp", leadMs: 120 },
  nebula: { kind: "nebulaDamp", leadMs: 200 },
  asteroid: { kind: "asteroidDust", leadMs: 300 },
  supernova: { kind: "supernovaFlare", leadMs: 250 },
};
const DENSE_SAMPLES_PER_LEG = 24;
const KEYFRAME_EVERY_MS = 45;

/** Legacy single-arc duration (history replays without a route). */
export function flightDuration(deltaX: number, deltaY: number): number {
  const distance = Math.hypot(deltaX, deltaY);
  return Math.min(1500, Math.max(780, 650 + distance * 0.35));
}

/**
 * Live moves fly with weight, like an armada (user decisions: "way too fast", then "a little
 * bit slower", then "I want to see weight", then 2026-11-28 "too slow"): about 1.7 s per
 * system; a short hop (landing, reaching a wormhole) still takes a beat.
 */
function legBaseMs(distance: number): number {
  return Math.min(2800, Math.max(850, 1100 + distance * 2.1));
}

type Chain = {
  kind: "chain";
  points: Point[];
  /** Pace of each leg of the chain (1 = cruise). */
  speeds: number[];
  anomalies: (FlightAnomaly | undefined)[];
  /** Per point (the start included): the ship slips through rival ships there. */
  cloaks: boolean[];
  durationMs: number;
};
type Jump = {
  kind: "jump";
  from: Point;
  to: Point;
  /** Translucent at the entry / exit gate (both inside systems with rival ships). */
  cloakFrom?: boolean;
  cloakTo?: boolean;
  durationMs: number;
  /** The violent dive through a tear (Fracture portal or breach) instead of a swirl. */
  portal: boolean;
  /** The tear is a burning breach (RULES.md 62.28). */
  breach?: boolean;
};
type Swallow = { kind: "swallow"; center: Point; durationMs: number; upright?: boolean };
type Gate = { kind: "gate"; from: Point; to: Point; durationMs: number };
export type FlightSegment = Chain | Jump | Swallow | Gate;

/**
 * Swallowed by a gravity rift: caught at the rift, the ship is dragged round it in one
 * tightening half circle, stretched thin (spaghettified) and shrunk to nothing at its center.
 * Its nose never turns by more than half a circle (no extra spins).
 */
export const SWALLOW_MS = 2400;
const SWALLOW_TURNS = 0.5;
const SWALLOW_MAX_TURN_DEG = 180;
const SWALLOW_STEPS = 32;

function legSpeed(
  previousAnomaly: FlightAnomaly | undefined,
  anomaly: FlightAnomaly | undefined,
): number {
  let speed = 1;
  if (previousAnomaly === "rift") speed *= RIFT_SPEED;
  if (anomaly === "nebula") speed *= NEBULA_SPEED;
  if (anomaly === "asteroid") speed *= ASTEROID_SPEED;
  return speed;
}

/** Splits a path into smooth fly chains and wormhole jumps, each with its duration. */
export function flightSegments(start: Point, legs: FlightLeg[]): FlightSegment[] {
  const segments: FlightSegment[] = [];
  let chain: Chain | undefined;
  let cursor: Point = start;
  let cursorAnomaly: FlightAnomaly | undefined;
  let cursorCloak = false;
  for (const leg of legs) {
    const to = { x: leg.x, y: leg.y };
    const cloak = leg.cloak === true;
    if (leg.kind === "swallow") {
      chain = undefined;
      segments.push({
        kind: "swallow",
        center: to,
        durationMs: SWALLOW_MS,
        ...(leg.upright ? { upright: true } : {}),
      });
    } else if (leg.kind === "gate") {
      chain = undefined;
      segments.push({ kind: "gate", from: cursor, to, durationMs: GATE_MS });
    } else if (leg.kind !== "lane") {
      chain = undefined;
      const breach = leg.kind === "breach";
      const portal = leg.kind === "portal" || breach;
      segments.push({
        kind: "jump",
        from: cursor,
        to,
        durationMs: portal ? PORTAL_MS : JUMP_MS,
        portal,
        ...(breach ? { breach } : {}),
        ...(cursorCloak ? { cloakFrom: true } : {}),
        ...(cloak ? { cloakTo: true } : {}),
      });
    } else {
      if (!chain) {
        chain = {
          kind: "chain",
          points: [cursor],
          speeds: [],
          anomalies: [],
          cloaks: [cursorCloak],
          durationMs: 0,
        };
        segments.push(chain);
      }
      const speed = legSpeed(cursorAnomaly, leg.anomaly);
      chain.points.push(to);
      chain.speeds.push(speed);
      chain.anomalies.push(leg.anomaly);
      chain.cloaks.push(cloak);
      chain.durationMs += legBaseMs(Math.hypot(to.x - cursor.x, to.y - cursor.y)) / speed;
    }
    cursor = to;
    cursorAnomaly = leg.anomaly;
    cursorCloak = cloak;
  }
  for (const segment of segments) segment.durationMs = Math.round(segment.durationMs);
  return segments;
}

/** Lift-off before the first segment; a gate opens at once, with no engines to spool up. */
function leadMs(segments: FlightSegment[]): number {
  return segments[0]?.kind === "gate" ? 0 : IGNITION_MS;
}

/** A war sun's move: its frames carry no rotation at all. */
function isUpright(segments: FlightSegment[]): boolean {
  return segments.some((s) => s.kind === "gate" || (s.kind === "swallow" && s.upright === true));
}

/** Setting down after the last segment; a gate already ends with the war sun at rest. */
function tailMs(segments: FlightSegment[]): number {
  return segments.at(-1)?.kind === "gate" ? 0 : SETTLE_MS;
}

export function flightPathDuration(start: Point, legs: FlightLeg[]): number {
  const segments = flightSegments(start, legs);
  return (
    leadMs(segments) +
    segments.reduce((total, s) => total + s.durationMs, 0) +
    tailMs(segments)
  );
}

// --- Geometry --------------------------------------------------------------

/** Cardinal spline segment p1 -> p2 (tangents scaled by `PATH_TENSION`). */
function catmullRom(p0: Point, p1: Point, p2: Point, p3: Point, t: number): Point {
  const t2 = t * t;
  const t3 = t2 * t;
  const h00 = 2 * t3 - 3 * t2 + 1;
  const h10 = t3 - 2 * t2 + t;
  const h01 = -2 * t3 + 3 * t2;
  const h11 = t3 - t2;
  const axis = (a: number, b: number, c: number, d: number) =>
    h00 * b + h10 * PATH_TENSION * (c - a) + h01 * c + h11 * PATH_TENSION * (d - b);
  return { x: axis(p0.x, p1.x, p2.x, p3.x), y: axis(p0.y, p1.y, p2.y, p3.y) };
}

type DenseSample = Point & { cost: number; dist: number; leg: number };

/**
 * Dense samples along a chain with cumulative "cost" = distance / pace, so slow legs take
 * longer, and cumulative distance `dist` for steering. A single hop is a straight line: the
 * ship holds its heading across the whole flight.
 */
function denseChain(chain: Chain): DenseSample[] {
  const pts = chain.points;
  const samples: DenseSample[] = [{ ...pts[0], cost: 0, dist: 0, leg: 0 }];
  for (let leg = 0; leg < pts.length - 1; leg += 1) {
    const p0 = pts[Math.max(0, leg - 1)];
    const p1 = pts[leg];
    const p2 = pts[leg + 1];
    const p3 = pts[Math.min(pts.length - 1, leg + 2)];
    for (let i = 1; i <= DENSE_SAMPLES_PER_LEG; i += 1) {
      const point = catmullRom(p0, p1, p2, p3, i / DENSE_SAMPLES_PER_LEG);
      const previous = samples[samples.length - 1];
      const distance = Math.hypot(point.x - previous.x, point.y - previous.y);
      samples.push({
        ...point,
        cost: previous.cost + distance / chain.speeds[leg],
        dist: previous.dist + distance,
        leg,
      });
    }
  }
  return samples;
}

/** Launch / cruise / braking: eases only at the chain ends. */
function easeInOut(u: number): number {
  return u < 0.5 ? 4 * u * u * u : 1 - (-2 * u + 2) ** 3 / 2;
}

function invertEase(target: number): number {
  let low = 0;
  let high = 1;
  for (let i = 0; i < 24; i += 1) {
    const mid = (low + high) / 2;
    if (easeInOut(mid) < target) low = mid;
    else high = mid;
  }
  return (low + high) / 2;
}

function sampleAtCost(dense: DenseSample[], cost: number): { point: Point; index: number } {
  let index = 1;
  while (index < dense.length - 1 && dense[index].cost < cost) index += 1;
  const a = dense[index - 1];
  const b = dense[index];
  const span = b.cost - a.cost;
  const f = span <= 0 ? 1 : Math.min(1, Math.max(0, (cost - a.cost) / span));
  return { point: { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f }, index };
}

function angleOf(from: Point, to: Point): number {
  return (Math.atan2(to.y - from.y, to.x - from.x) * 180) / Math.PI - NATIVE_NORTHWEST_ANGLE;
}

/**
 * Steering heading at `point` (between samples `index - 1` and `index`): toward the path a
 * little ahead, like a helmsman, so the nose turns smoothly into a corner instead of
 * snapping at it. At the very end of the chain it keeps the final tangent.
 */
function headingAt(dense: DenseSample[], index: number, point: Point = dense[index]): number {
  const target = dense[index].dist + LOOK_AHEAD_PX;
  let ahead = index;
  while (ahead < dense.length - 1 && dense[ahead].dist < target) ahead += 1;
  const aim = dense[ahead];
  if (Math.hypot(aim.x - point.x, aim.y - point.y) > 4) return angleOf(point, aim);
  return angleOf(dense[Math.max(0, dense.length - 3)], dense[dense.length - 1]);
}

function unwrapAngle(previous: number, next: number): number {
  let unwrapped = next;
  while (unwrapped - previous > 180) unwrapped -= 360;
  while (unwrapped - previous < -180) unwrapped += 360;
  return unwrapped;
}

const smoothstep = (p: number) => p * p * (3 - 2 * p);
const clamp01 = (value: number) => Math.min(1, Math.max(0, value));

// --- Keyframes -------------------------------------------------------------

export type PathKeyframeOptions = {
  start: Point;
  legs: FlightLeg[];
  rotateToTrajectory: boolean;
  startRotationDeg: number;
  parkRotationDeg: number;
  /** The ship spent Gravity Drive: it flies wrapped in a gravity field. */
  gravityDrive?: boolean;
};

type Frame = {
  timeMs: number;
  point: Point;
  rotation: number;
  scale: number;
  /** 0 = resting on the board, 1 = lifted in flight. */
  lift: number;
  glow?: FlightAnomaly;
  /** Stretched along the nose (1 = normal): the streak into / out of a Fracture tear. */
  stretch?: number;
  /** Antimass Deflector field strength (0..1) while crossing an asteroid field. */
  shield?: number;
  /** How translucent (0..1) while slipping through a system with rival ships. */
  cloak?: number;
  /** Width relative to the height (1 = normal): a war sun narrows into the tall gate. */
  narrow?: number;
  /** Extra brightness (0 = normal) and opacity (1 = solid) at the threshold of a gate. */
  light?: number;
  opacity?: number;
};

const NO_GLOW = "drop-shadow(0px 0px 0px rgba(0, 0, 0, 0))";

function shadow(lift: number): string {
  const offset = (3 + 15 * lift).toFixed(1);
  const blur = (2 + 9 * lift).toFixed(1);
  const alpha = (0.25 + 0.3 * lift).toFixed(2);
  return `drop-shadow(0px ${offset}px ${blur}px rgba(0, 0, 0, ${alpha}))`;
}
const GLOW: Record<FlightAnomaly, string> = {
  rift: "drop-shadow(0px 0px 7px rgba(192, 132, 252, 0.95))",
  nebula: "drop-shadow(0px 0px 5px rgba(148, 163, 184, 0.7))",
  asteroid: "drop-shadow(0px 0px 4px rgba(214, 180, 140, 0.65))",
  supernova: "drop-shadow(0px 0px 9px rgba(251, 146, 60, 0.95))",
};

/** Screen direction of a heading in rotation units (the art natively faces north-west). */
function headingVector(rotation: number): Point {
  const radians = ((rotation + NATIVE_NORTHWEST_ANGLE) * Math.PI) / 180;
  return { x: Math.cos(radians), y: Math.sin(radians) };
}

type Hazard = { kind: "asteroid" | "supernova"; dist: number };

/** Asteroid fields and supernovas the chain passes, by distance along it. */
function chainHazards(chain: Chain, dense: DenseSample[]): Hazard[] {
  const hazards: Hazard[] = [];
  chain.anomalies.forEach((anomaly, leg) => {
    if (anomaly !== "asteroid" && anomaly !== "supernova") return;
    const sample = lastSampleOfLeg(dense, leg);
    if (sample) hazards.push({ kind: anomaly, dist: sample.dist });
  });
  return hazards;
}

/**
 * How strongly a hazard acts at `dist` along the chain (0..1): a bell around the system,
 * fading out at the chain ends so launch and landing points stay exact.
 */
function hazardStrength(hazard: Hazard, dist: number, length: number): number {
  const away = Math.abs(dist - hazard.dist);
  if (away >= HAZARD_REACH_PX) return 0;
  const bell = 0.5 * (1 + Math.cos((Math.PI * away) / HAZARD_REACH_PX));
  return bell * clamp01(dist / 50) * clamp01((length - dist) / 50);
}

/** 1 within `full` px of `at` (along the chain), easing to 0 over the next `ramp` px. */
function plateau(at: number, dist: number, full: number, ramp: number): number {
  return smoothstep(clamp01((full + ramp - Math.abs(dist - at)) / ramp));
}

/** Deflector field strength at `dist` along the chain: a plateau around the asteroid field. */
function shieldStrength(hazard: Hazard, dist: number): number {
  return plateau(hazard.dist, dist, SHIELD_FULL_PX, SHIELD_RAMP_PX);
}

/** Distances along the chain of the points where the ship slips through rival ships. */
function chainCloaks(chain: Chain, dense: DenseSample[]): number[] {
  return chain.cloaks.flatMap((cloak, point) => {
    if (!cloak) return [];
    if (point === 0) return [0];
    const sample = lastSampleOfLeg(dense, point - 1);
    return sample ? [sample.dist] : [];
  });
}

type ChainTurns = {
  /** Heading held when the chain starts: the ship comes about from it while launching. */
  from?: number;
  /** Heading it swings to while braking at the chain's end (the parked heading). */
  to?: number;
  /** Heading held from start to end: a short glide from a wormhole to the berth. */
  hold?: number;
};

function chainFrames(
  chain: Chain,
  startMs: number,
  options: PathKeyframeOptions,
  entryRotation: number,
  turns: ChainTurns,
): Frame[] {
  const dense = denseChain(chain);
  const total = dense[dense.length - 1].cost;
  const count = Math.min(60, Math.max(12, Math.round(chain.durationMs / KEYFRAME_EVERY_MS)));
  const span = Math.max(1, chain.durationMs);
  const window = Math.min(
    TURN_MAX_SHARE,
    Math.max(TURN_MIN_MS / span, Math.min(TURN_WINDOW_SHARE, TURN_WINDOW_MS / span)),
  );
  // Each turn is fixed once, the shorter way round. Picking the way anew on every frame could
  // flip it when the course bends past half a circle, which read as a spin.
  let comeAbout: number | undefined;
  if (turns.from !== undefined) {
    const launched = sampleAtCost(dense, easeInOut(window) * total);
    comeAbout = unwrapAngle(turns.from, headingAt(dense, launched.index, launched.point));
  }
  let parking: { from: number; to: number } | undefined;
  const hazards = chainHazards(chain, dense);
  const cloaks = chainCloaks(chain, dense);
  const length = dense[dense.length - 1].dist;
  const frames: Frame[] = [];
  let previousHeading = entryRotation;
  for (let i = 0; i <= count; i += 1) {
    const u = i / count;
    const sampled = sampleAtCost(dense, easeInOut(u) * total);
    const { index } = sampled;
    let point = sampled.point;
    // Comes about while gaining speed, swings to its parked heading while braking.
    let heading: number;
    if (turns.hold !== undefined) {
      heading = turns.hold;
    } else if (turns.from !== undefined && comeAbout !== undefined && u < window) {
      heading = turns.from + (comeAbout - turns.from) * smoothstep(u / window);
      previousHeading = comeAbout;
    } else {
      heading = unwrapAngle(previousHeading, headingAt(dense, index, point));
      previousHeading = heading;
    }
    if (turns.to !== undefined && u >= 1 - window) {
      parking ??= { from: heading, to: unwrapAngle(heading, turns.to) };
      heading =
        parking.from +
        (parking.to - parking.from) * smoothstep(clamp01((u - (1 - window)) / window));
    }
    const leg = dense[index].leg;
    let glow: FlightAnomaly | undefined =
      chain.anomalies[leg] === "nebula"
        ? "nebula"
        : leg > 0 && chain.anomalies[leg - 1] === "rift"
          ? "rift"
          : undefined;
    // Asteroid field: the deflector field glows up around the hull. Supernova: buffeted by
    // the blast, glowing hot.
    const dist = dense[index].dist;
    let shield = 0;
    for (const hazard of hazards) {
      if (hazard.kind === "asteroid") {
        shield = Math.max(shield, shieldStrength(hazard, dist));
        continue;
      }
      const strength = hazardStrength(hazard, dist, length);
      if (strength <= 0) continue;
      if (strength > 0.2) glow = hazard.kind;
      point = {
        x: point.x + SHAKE_PX * Math.sin(i * 2.9) * strength,
        y: point.y + SHAKE_PX * Math.cos(i * 4.3) * strength,
      };
    }
    const cloak = cloaks.reduce((most, at) => Math.max(most, plateau(at, dist, CLOAK_FULL_PX, CLOAK_RAMP_PX)), 0);
    const rotation = options.rotateToTrajectory ? heading : 0;
    frames.push({
      timeMs: startMs + u * chain.durationMs,
      point,
      rotation,
      scale: 1,
      lift: 1,
      glow,
      shield,
      cloak,
    });
  }
  return frames;
}

/**
 * Wormhole crossing: the ship dives into the swirl holding its heading and shrinks away,
 * then emerges from the linked gate already facing its next course. No spinning.
 */
function jumpFrames(jump: Jump, startMs: number, rotation: number, exitRotation: number): Frame[] {
  const exit = unwrapAngle(rotation, exitRotation);
  const frames = jump.portal
    ? portalFrames(jump, startMs, rotation, exit)
    : wormholeFrames(jump, startMs, rotation, exit);
  // Translucent on the side of the gate that lies among rival ships.
  return frames.map((frame) => {
    const cloak = frame.timeMs - startMs < jump.durationMs / 2 ? jump.cloakFrom : jump.cloakTo;
    return cloak ? { ...frame, cloak: 1 } : frame;
  });
}

function wormholeFrames(jump: Jump, startMs: number, rotation: number, exit: number): Frame[] {
  const shrinkEnd = startMs + jump.durationMs * JUMP_SHRINK;
  const emergeStart = shrinkEnd + jump.durationMs * JUMP_HIDDEN;
  const end = startMs + jump.durationMs;
  return [
    { timeMs: startMs, point: jump.from, rotation, scale: 1, lift: 1 },
    { timeMs: shrinkEnd, point: jump.from, rotation, scale: 0, lift: 1 },
    { timeMs: emergeStart, point: jump.to, rotation: exit, scale: 0, lift: 1 },
    { timeMs: end, point: jump.to, rotation: exit, scale: 1, lift: 1 },
  ];
}

/**
 * Fracture ingress -> egress: the ship accelerates into the tear, stretching into a streak,
 * and is gone in a flash past it; it shoots out of the egress tear as a streak, snaps back
 * to its shape and flies on. Faster and harder than a wormhole's slow swirl.
 */
function portalFrames(jump: Jump, startMs: number, rotation: number, exit: number): Frame[] {
  const at = (share: number) => startMs + jump.durationMs * share;
  const ahead = (from: Point, heading: number, px: number): Point => {
    const direction = headingVector(heading);
    return { x: from.x + direction.x * px, y: from.y + direction.y * px };
  };
  const streak = PORTAL_STREAK_PX;
  return [
    { timeMs: startMs, point: jump.from, rotation, scale: 1, lift: 1 },
    {
      timeMs: at(PORTAL_DIVE * 0.75),
      point: ahead(jump.from, rotation, streak * 0.35),
      rotation,
      scale: 1,
      lift: 1,
      stretch: 2.4,
    },
    {
      timeMs: at(PORTAL_DIVE),
      point: ahead(jump.from, rotation, streak),
      rotation,
      scale: 0,
      lift: 1,
      stretch: 4,
    },
    {
      timeMs: at(PORTAL_EMERGE),
      point: ahead(jump.to, exit, -streak),
      rotation: exit,
      scale: 0,
      lift: 1,
      stretch: 4,
    },
    {
      timeMs: at(PORTAL_EMERGE + 0.12),
      point: ahead(jump.to, exit, -streak * 0.35),
      rotation: exit,
      scale: 1,
      lift: 1,
      stretch: 2.4,
    },
    { timeMs: startMs + jump.durationMs, point: jump.to, rotation: exit, scale: 1, lift: 1 },
  ];
}

/**
 * A war sun through its gate, always upright: it narrows and dwindles into the entry gate,
 * flaring at the threshold, and comes out of the exit gate the same way in reverse.
 */
function gateFrames(gate: Gate, startMs: number): Frame[] {
  /** `inside` 0 = on the board, 1 = gone. */
  const at = (ms: number, point: Point, inside: number): Frame => ({
    timeMs: startMs + ms,
    point,
    rotation: 0,
    scale: 1 - 0.82 * inside,
    lift: 0,
    narrow: 1 - 0.75 * inside,
    light: GATE_LIGHT * smoothstep(inside),
    opacity: 1 - smoothstep(clamp01((inside - 0.65) / 0.35)),
  });
  const steps = Array.from({ length: GATE_STEPS }, (_, i) => (i + 1) / GATE_STEPS);
  return [
    at(0, gate.from, 0),
    at(GATE_SINK_AT, gate.from, 0),
    ...steps.map((t) =>
      at(GATE_SINK_AT + t * (GATE_GONE_AT - GATE_SINK_AT), gate.from, t * t),
    ),
    at(GATE_EMERGE_AT, gate.to, 1),
    ...steps.map((t) =>
      at(GATE_EMERGE_AT + t * (GATE_OUT_AT - GATE_EMERGE_AT), gate.to, (1 - t) ** 2),
    ),
    at(gate.durationMs, gate.to, 0),
  ];
}

/** A war sun lost in a rift: dragged straight into the black hole, upright, dwindling away. */
function sinkFrames(swallow: Swallow, startMs: number, caught: Frame): Frame[] {
  const { center } = swallow;
  const frames: Frame[] = [{ ...caught, timeMs: startMs }];
  for (let step = 1; step <= SWALLOW_STEPS; step += 1) {
    const t = step / SWALLOW_STEPS;
    const pull = t * t;
    frames.push({
      timeMs: startMs + t * swallow.durationMs,
      point: {
        x: caught.point.x + (center.x - caught.point.x) * pull,
        y: caught.point.y + (center.y - caught.point.y) * pull,
      },
      rotation: 0,
      scale: 1 - smoothstep(clamp01((t - 0.2) / 0.8)),
      lift: caught.lift * (1 - t),
      glow: "rift",
      narrow: 1 - 0.45 * pull,
    });
  }
  return frames;
}

/** The half circle into the black hole, from where the ship was caught (`from`). */
function swallowFrames(
  swallow: Swallow,
  startMs: number,
  rotation: number,
  from: Point,
  turn: boolean,
): Frame[] {
  const { center } = swallow;
  const radius = Math.hypot(from.x - center.x, from.y - center.y);
  const angle0 = Math.atan2(from.y - center.y, from.x - center.x);
  // Orbit the way the nose already points, so the capture reads as one motion.
  const nose = headingVector(rotation);
  const tangent = { x: -Math.sin(angle0), y: Math.cos(angle0) };
  const direction = nose.x * tangent.x + nose.y * tangent.y >= 0 ? 1 : -1;
  const frames: Frame[] = [{ timeMs: startMs, point: from, rotation, scale: 1, lift: 1 }];
  let heading = rotation;
  for (let step = 1; step <= SWALLOW_STEPS; step += 1) {
    const t = step / SWALLOW_STEPS;
    const pull = t * t;
    const angle = angle0 + direction * SWALLOW_TURNS * 2 * Math.PI * t ** 1.5;
    const point = {
      x: center.x + Math.cos(angle) * radius * (1 - pull),
      y: center.y + Math.sin(angle) * radius * (1 - pull),
    };
    const previous = frames[frames.length - 1].point;
    if (turn && Math.hypot(point.x - previous.x, point.y - previous.y) > 0.5) {
      const motion = unwrapAngle(heading, angleOf(previous, point));
      // The nose is wrenched round onto the curve over its first part, half a circle at most.
      heading += (motion - heading) * smoothstep(clamp01(t / 0.3));
      heading = Math.min(
        rotation + SWALLOW_MAX_TURN_DEG,
        Math.max(rotation - SWALLOW_MAX_TURN_DEG, heading),
      );
    }
    frames.push({
      timeMs: startMs + t * swallow.durationMs,
      point,
      rotation: turn ? heading : 0,
      scale: 1 - smoothstep(clamp01((t - 0.2) / 0.8)),
      lift: 1,
      glow: "rift",
      stretch: 1 + 2.6 * pull,
    });
  }
  return frames;
}

/** Heading a chain starts on (rotation units). */
function chainStartHeading(segment: FlightSegment | undefined): number | undefined {
  return segment?.kind === "chain" ? headingAt(denseChain(segment), 0) : undefined;
}

/** The last stretch from a wormhole to a berth close by: too short to turn onto a course. */
function isBerthHop(segments: FlightSegment[], index: number): boolean {
  const segment = segments[index];
  if (index === 0 || index !== segments.length - 1 || segment.kind !== "chain") return false;
  if (segments[index - 1].kind !== "jump" || segment.points.length !== 2) return false;
  const [from, to] = segment.points;
  return Math.hypot(to.x - from.x, to.y - from.y) < BERTH_HOP_PX;
}

/**
 * Keyframes for the whole path plus its total duration (linear timing: pace is baked in):
 * ignition (lift off, engines spool up) -> flight (come about while launching, steer along
 * the route, swing to the parked heading while braking) -> settle (set down).
 *
 * `thrust` animates the flying ship's engine flames on the same timeline: they flare as it
 * launches, burn with its speed, die down as it brakes and go cold once it lands.
 * `shield` (Antimass Deflectors in an asteroid field) and `drive` (Gravity Drive) animate the
 * ship-attached force fields the same way.
 */
export function buildPathKeyframes(options: PathKeyframeOptions): {
  keyframes: Keyframe[];
  thrust: Keyframe[];
  shield: Keyframe[];
  drive: Keyframe[];
  durationMs: number;
} {
  const segments = flightSegments(options.start, options.legs);
  const turn = options.rotateToTrajectory;
  const startRotation = turn ? options.startRotationDeg : 0;
  const park = turn ? options.parkRotationDeg : 0;
  const lastSegment = segments.at(-1);
  const upright = isUpright(segments);
  const lead = leadMs(segments);
  const atRest: Frame = {
    timeMs: 0,
    point: options.start,
    rotation: startRotation,
    scale: 1,
    lift: 0,
  };
  const frames: Frame[] = lead > 0 ? [atRest, { ...atRest, timeMs: lead, lift: 1 }] : [atRest];
  let clock = lead;
  let rotation = startRotation;
  const framesOf = (segment: FlightSegment, index: number): Frame[] => {
    const last = frames[frames.length - 1];
    switch (segment.kind) {
      case "gate":
        return gateFrames(segment, clock);
      case "swallow":
        return segment.upright
          ? sinkFrames(segment, clock, last)
          : swallowFrames(segment, clock, rotation, last.point, turn);
      case "chain":
        return chainFrames(
          segment,
          clock,
          options,
          rotation,
          isBerthHop(segments, index)
            ? { hold: rotation }
            : {
                // Comes about while launching; after a wormhole it already faces its course.
                from: index === 0 ? rotation : undefined,
                to: segment === lastSegment ? park : undefined,
              },
        );
      case "jump": {
        const next = index + 1;
        const exit =
          next < segments.length && isBerthHop(segments, next)
            ? park
            : (chainStartHeading(segments[next]) ?? rotation);
        return jumpFrames(segment, clock, rotation, turn ? exit : 0);
      }
    }
  };
  segments.forEach((segment, index) => {
    const produced = framesOf(segment, index);
    // Each segment starts where the previous one ended: drop the duplicated joint frame.
    frames.push(...produced.slice(1));
    clock += segment.durationMs;
    rotation = produced[produced.length - 1]?.rotation ?? rotation;
  });
  const last = frames[frames.length - 1];
  const tail = tailMs(segments);
  if (tail > 0) {
    clock += tail;
    // Swallowed: nothing is left to set down.
    const gone = lastSegment?.kind === "swallow";
    frames.push({
      timeMs: clock,
      point: last.point,
      rotation: gone ? last.rotation : turn ? unwrapAngle(rotation, park) : 0,
      scale: gone ? 0 : 1,
      lift: 0,
    });
  }
  const durationMs = Math.max(1, clock);
  const offsetOf = (frame: Frame) => Math.min(1, frame.timeMs / durationMs);
  const keyframes = frames.map((frame): Keyframe => {
    const scale = frame.scale * (1 + LIFT_SCALE * frame.lift);
    // The nose axis of the art is its NW diagonal: turn it onto x, stretch, turn back. Every
    // frame carries the same function list, so frames interpolate component-wise.
    const stretch = frame.stretch ?? 1;
    const squeeze = (1 / Math.sqrt(stretch)).toFixed(3);
    // Slipping through rival ships: see-through, washed out and a little bright, like a
    // chameleon taking the colour of the space around it.
    const cloak = frame.cloak ?? 0;
    const place = `translate(-50%, -50%) translate(${frame.point.x}px, ${frame.point.y}px)`;
    return {
      offset: offsetOf(frame),
      opacity: Number(((frame.opacity ?? 1) * (1 - CLOAK_FADE * cloak)).toFixed(3)),
      filter: `${shadow(frame.lift)} ${frame.glow ? GLOW[frame.glow] : NO_GLOW} saturate(${(1 - 0.7 * cloak).toFixed(3)}) brightness(${(1 + 0.3 * cloak + (frame.light ?? 0)).toFixed(3)})`,
      transform: upright
        ? `${place} scale(${(scale * (frame.narrow ?? 1)).toFixed(4)}, ${scale.toFixed(4)})`
        : `${place} rotate(${frame.rotation}deg) scale(${scale}) rotate(45deg) scale(${stretch}, ${squeeze}) rotate(-45deg)`,
    };
  });
  const thrust = thrustLevels(frames).map(
    (level, index): Keyframe => ({
      offset: offsetOf(frames[index]),
      opacity: Math.min(1, level * 2.5),
      transform: `scale(${level.toFixed(3)}, ${(0.65 + 0.35 * Math.min(1, level)).toFixed(3)})`,
    }),
  );
  const shield = frames.map(
    (frame): Keyframe => ({
      offset: offsetOf(frame),
      opacity: frame.shield ?? 0,
      transform: `translate(-50%, -50%) scale(${(0.82 + 0.18 * (frame.shield ?? 0)).toFixed(3)})`,
    }),
  );
  const drive = frames.map((frame): Keyframe => {
    const level = options.gravityDrive ? driveLevel(frame, durationMs) : 0;
    return {
      offset: offsetOf(frame),
      opacity: level,
      transform: `translate(-50%, -50%) scale(${(0.7 + 0.3 * level).toFixed(3)})`,
    };
  });
  for (const list of [keyframes, thrust, shield, drive]) {
    list[0].offset = 0;
    list[list.length - 1].offset = 1;
  }
  return { keyframes, thrust, shield, drive, durationMs };
}

/**
 * Gravity field strength: it builds while the ship lifts off, holds through the flight and
 * collapses as the ship settles. Inside a wormhole (scale 0) it is gone with the ship.
 */
function driveLevel(frame: Frame, durationMs: number): number {
  if (frame.scale <= 0) return 0;
  const build = clamp01(frame.timeMs / IGNITION_MS);
  const release = clamp01((durationMs - frame.timeMs) / SETTLE_MS);
  return smoothstep(Math.min(build, release)) * (frame.timeMs <= IGNITION_MS ? 1 : 0.8);
}

/**
 * Engine output per frame (0 = cold, ~1 = cruise burn): spooling up during ignition, a
 * flare while the ship accelerates, a burn that follows its speed, fading as it brakes.
 */
function thrustLevels(frames: Frame[]): number[] {
  const speeds = frames.map((frame, index) => {
    const next = frames[Math.min(frames.length - 1, index + 1)];
    const dt = next.timeMs - frame.timeMs;
    // Inside a wormhole the ship is gone: its jump between the gates is no speed.
    return dt > 0 && frame.scale > 0
      ? Math.hypot(next.point.x - frame.point.x, next.point.y - frame.point.y) / dt
      : 0;
  });
  const top = Math.max(...speeds) || 1;
  return frames.map((frame, index) => {
    if (index === 0 || frame.lift === 0) return 0;
    if (frame.timeMs <= IGNITION_MS) return 0.7;
    const speed = speeds[index] / top;
    const accelerating = speeds[index] > speeds[index - 1] * 1.01;
    return 0.35 + 0.8 * speed + (accelerating ? 0.45 * (1 - speed) : 0);
  });
}

// --- Effects ---------------------------------------------------------------

/** Wormhole swirls and anomaly pulses along the path, timed from the flight start. */
export function flightEffects(
  start: Point,
  legs: FlightLeg[],
  { gravityDrive = false }: { gravityDrive?: boolean } = {},
): FlightEffect[] {
  const effects: FlightEffect[] = [];
  const push = (kind: FlightEffectKind, point: Point, atMs: number) =>
    effects.push({ kind, x: point.x, y: point.y, atMs: Math.round(atMs), durationMs: EFFECT_DURATION_MS[kind] });
  const segments = flightSegments(start, legs);
  // Gravity Drive: space buckles around the ship as it lifts off. A war sun does not lift off:
  // its gate is the whole show.
  if (gravityDrive && !isUpright(segments)) push("gravityDrive", start, 0);
  let clock = leadMs(segments);
  for (const segment of segments) {
    if (segment.kind === "gate") {
      push("gateIn", segment.from, clock);
      push("gateOut", segment.to, clock + GATE_EXIT_OPENS_AT);
    } else if (segment.kind === "swallow") {
      // The rift opens into a black hole just before the ship is caught.
      push("blackHole", segment.center, clock - 400);
    } else if (segment.kind === "jump" && segment.portal) {
      // The tear opens before the ship reaches it and snaps shut behind it.
      push(segment.breach ? "breachIn" : "portalIn", segment.from, clock);
      push(segment.breach ? "breachOut" : "portalOut", segment.to, clock + segment.durationMs * PORTAL_EMERGE - 300);
    } else if (segment.kind === "jump") {
      push("wormholeIn", segment.from, clock);
      push("wormholeOut", segment.to, clock + segment.durationMs * (JUMP_SHRINK + JUMP_HIDDEN) - 250);
    } else {
      const dense = denseChain(segment);
      const total = dense[dense.length - 1].cost;
      segment.points.slice(1).forEach((point, leg) => {
        const anomaly = segment.anomalies[leg];
        if (!anomaly) return;
        // Time the ship reaches this waypoint: invert the chain easing at its cost.
        const cost = lastSampleOfLeg(dense, leg)?.cost ?? total;
        const atMs = clock + invertEase(total > 0 ? cost / total : 1) * segment.durationMs;
        const { kind, leadMs } = ANOMALY_EFFECT[anomaly];
        push(kind, point, atMs - leadMs);
      });
    }
    clock += segment.durationMs;
  }
  return effects.map((effect) => ({ ...effect, atMs: Math.max(0, effect.atMs) }));
}

function lastSampleOfLeg(dense: DenseSample[], leg: number): DenseSample | undefined {
  for (let i = dense.length - 1; i >= 0; i -= 1) if (dense[i].leg === leg) return dense[i];
  return undefined;
}

// --- Cargo packed into a carrier -------------------------------------------

/** Fighters / ground forces shrinking into their carrier before it launches. */
export const PACK_MS = 700;
/** ...and coming back out of it at the destination. */
export const UNPACK_MS = 800;
/** Inside the hull: shrunk to a speck (and fully transparent). */
const PACKED_SCALE = 0.08;
/** Size on reaching the hatch: they shrink as they near the carrier. */
const APPROACH_SCALE = 0.6;

export type CargoRideTimes = { packMs: number; rideMs: number; unpackMs: number };

export function cargoRideDuration({ packMs, rideMs, unpackMs }: CargoRideTimes): number {
  return packMs + rideMs + unpackMs;
}

const CARGO_STEPS = 16;

const easeOutCubic = (u: number) => 1 - (1 - u) ** 3;

/**
 * Pack -> ride -> unpack with the same physics as the ships, relative to the cargo's own
 * start (0,0). Boarding: accelerate, brake into the hangar and only then shrink and vanish.
 * Riding: hidden while the carrier flies. Unpacking: emerge from the carrier's landing point
 * `land`, slide out, brake at `arrival`. Nothing turns, fighters included (user decision
 * 2026-12-04). `lost` = went down with its carrier in a gravity rift: boards and never comes out.
 */
export function buildCargoKeyframes({
  board,
  land,
  arrival,
  lost = false,
  ...times
}: CargoRideTimes & {
  board: Point;
  land: Point;
  arrival: Point;
  lost?: boolean;
}): {
  keyframes: Keyframe[];
  durationMs: number;
} {
  const durationMs = Math.max(1, cargoRideDuration(times));
  const keyframes: Keyframe[] = [];
  const push = (ms: number, point: Point, scale: number, opacity: number) =>
    keyframes.push({
      offset: Math.min(1, ms / durationMs),
      opacity,
      transform: `translate(-50%, -50%) translate(${point.x}px, ${point.y}px) scale(${scale})`,
    });
  const lerp = (a: Point, b: Point, f: number): Point => ({
    x: a.x + (b.x - a.x) * f,
    y: a.y + (b.y - a.y) * f,
  });
  const origin = { x: 0, y: 0 };

  // Boarding: glide toward the carrier shrinking as they near it, then slip under its hull
  // dwindling to a speck as they fade. Drawn below the ship, they go inside it.
  for (let i = 0; i <= CARGO_STEPS; i += 1) {
    const u = i / CARGO_STEPS;
    const travel = easeInOut(clamp01((u - 0.05) / 0.85));
    const dock = smoothstep(clamp01((u - 0.6) / 0.4));
    push(
      u * times.packMs,
      lerp(origin, board, travel),
      1 - (1 - APPROACH_SCALE) * travel - (APPROACH_SCALE - PACKED_SCALE) * dock,
      1 - dock,
    );
  }
  // Riding inside the carrier: hidden, carried to the landing point.
  push(times.packMs + times.rideMs, land, PACKED_SCALE, 0);
  if (lost) {
    push(durationMs, land, PACKED_SCALE, 0);
    keyframes[keyframes.length - 1].offset = 1;
    return { durationMs, keyframes };
  }

  // Unpacking: slide out of the hull, growing and fading in, and brake.
  const unpackStart = times.packMs + times.rideMs;
  for (let i = 1; i <= CARGO_STEPS; i += 1) {
    const u = i / CARGO_STEPS;
    const emerge = smoothstep(clamp01(u / 0.45));
    const travel = easeOutCubic(clamp01(u / 0.85));
    push(
      unpackStart + u * times.unpackMs,
      lerp(land, arrival, travel),
      PACKED_SCALE + (1 - PACKED_SCALE) * emerge,
      emerge,
    );
  }
  keyframes[keyframes.length - 1].offset = 1;
  return { durationMs, keyframes };
}
