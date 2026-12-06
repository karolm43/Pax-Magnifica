import type { MapStatePreview } from "@/entities/game/types";
import type { EntityStack } from "@/entities/positioning";
import type { ControlTokenDisplayMode } from "@/entities/game/controlTokenDisplay";
import type { FlightEffect, FlightLeg } from "@/entities/replay/flightPath";

import type { StateCounts } from "@/entities/data/types";

export type { StateCounts };

export type DelayedDamage = { damageAtMs: number; states: StateCounts };

export type MapUnitTransition = {
  kind: "moved" | "removed" | "retreated" | "settled" | "added";
  stack: EntityStack;
  toX: number;
  toY: number;
  locationKey: string;
  delayMs?: number;
  layoutUnitStates?: StateCounts;
  layoutStateOffsets?: StateCounts;
  appearAtMs?: number;
  holdFromMs?: number;
  damageAtMs?: number;
  delayedDamageStates?: StateCounts;
  startRotationDeg?: number;
  parkRotationDeg?: number;
  holdRotationDeg?: number;
  hideAfterMs?: number;
  badgeCountChange?: boolean;
  residualAsset?: boolean;
  sourceHold?: boolean;
  continuation?: {
    toX: number;
    toY: number;
    delayMs: number;
    startRotationDeg?: number;
    parkRotationDeg?: number;
    /** From `toX`/`toY` of the transition; absent = the single arc (war suns: their gate). */
    flightPath?: FlightLeg[];
  };
  /**
   * Multi-hop route (live moves): waypoints after the start; the last leg ends at
   * `toX`/`toY`. Absent = the legacy single arc from the stack to `toX`/`toY`.
   */
  flightPath?: FlightLeg[];
  /** The ship spent Gravity Drive on this move: it flies wrapped in a gravity field. */
  gravityDrive?: boolean;
  /**
   * Cargo (fighters / ground forces) packed into a carrier: shrinks into it at
   * `board`, rides hidden for `rideMs`, unpacks from the carrier's landing point
   * `land` to `toX`/`toY`. World coordinates; times from `delayMs`.
   */
  cargoRide?: CargoRide;
};

export type CargoRide = {
  boardX: number;
  boardY: number;
  landX: number;
  landY: number;
  packMs: number;
  rideMs: number;
  unpackMs: number;
  /** Went down with its carrier in a gravity rift: boards, never unpacks. */
  lost?: boolean;
};

/** A wormhole swirl, war sun gate or anomaly pulse drawn on the board during a flight. */
export type MapFlightEffect = Omit<FlightEffect, "atMs"> & {
  delayMs: number;
  /** Whose flight it belongs to (the Prototype War Sun has its own gate). */
  faction?: string;
  /** U1 faction unit look of the shooter (Hel-Titan Space Cannon: "ht:1" / "ht:2", T-0144). */
  look?: string;
};

/**
 * A confirmed fleet move announced by the Activity feed (`move_route` fact): ordered route,
 * how each hop was crossed, anomalies on the way and the moving faction.
 */
export type LiveFleetMove = {
  kind: "move";
  faction: string;
  route: string[];
  /** One per hop: `lane` or the link that jumped it (`wormhole` / `portal` / `jump`). */
  hops: string[];
  anomalies: Record<string, string[]>;
  /** Ships / cargo a gravity rift removed on the way (Activity `rift_lost`). */
  lost?: RiftLoss[];
  /** Map unit ids of ships that spent Gravity Drive on this move (Activity `gravity_drive`). */
  boosted?: string[];
};

/** Units of a move swallowed by a gravity rift: map unit id, how many, the rift system. */
export type RiftLoss = { unitId: string; count: number; at: string };

/** Ground forces committed from space to planets (Activity `invasion.commit`). */
export type LiveLanding = {
  kind: "landing";
  faction: string;
  planets: string[];
};

/** One Space Cannon roll group of a volley: where it shot from, how many dice, how many hit. */
export type CannonShot = {
  /** System of the shooter (the active system, or an adjacent one for a PDS). */
  position: string;
  /** `space` or the planet id the shooter stands on. */
  zone: string;
  dice: number;
  hits: number;
};

/** A Space Cannon Offense volley (Activity `spacecannon.fire` + `cannon_shot` facts). */
export type LiveCannon = {
  kind: "cannon";
  /** Shooter's faction. */
  faction: string;
  targetFaction: string;
  /** The active system the ships sit in. */
  active: string;
  shots: CannonShot[];
};

/** A live board action replayed on every client. */
export type LiveMove = LiveFleetMove | LiveLanding | LiveCannon;

export type MapCombatLaser = {
  fromX: number;
  fromY: number;
  toX: number;
  toY: number;
  delayMs: number;
  durationMs: number;
  color: "attacker" | "defender" | "cannon";
  /** U1 faction unit look of the shooter (Hel-Titan Space Cannon: "ht:1" / "ht:2", T-0144). */
  look?: string;
};

export type MapCommandTokenPlacement = {
  kind: "activation" | "added" | "removed";
  position: string;
  faction: string;
  index: number;
  x: number;
  y: number;
  delayMs: number;
  durationMs: number;
};

export type MapControlTokenTransition = {
  kind: "added" | "removed";
  position: string;
  planet: string;
  faction: string;
  x: number;
  y: number;
  delayMs: number;
  durationMs: number;
};

export type MapReplayPlan = {
  transitions: MapUnitTransition[];
  lasers: MapCombatLaser[];
  commandTokens: MapCommandTokenPlacement[];
  controlTokens: MapControlTokenTransition[];
  flightEffects: MapFlightEffect[];
  arrivalLocations: Set<string>;
  delayedDamage: Map<string, DelayedDamage>;
  baseUnitStates: Map<string, StateCounts>;
  finalRevealLocations: Set<string>;
  tacticalTargetPosition?: string;
  focusPosition?: string;
  showTacticalActivation: boolean;
  changedPositions: Set<string>;
  durationMs: number;
};

export type LocatedStack = {
  position: string;
  stack: EntityStack;
  worldX: number;
  worldY: number;
};

export type UnitLocation = {
  position: string;
  holder: string;
  faction: string;
  unitId: string;
};

/** The replay-relevant parts of a map preview, plus display options. */
export type AuthoritativeTransitionOptions = Pick<
  MapStatePreview,
  | "movementState"
  | "retreats"
  | "combats"
  | "activeFaction"
  | "tacticalPosition"
> & {
  controlTokenDisplayMode?: ControlTokenDisplayMode;
  changedPositions?: Set<string>;
  /** Live move from the Activity feed; replaces `movementState` for planning. */
  liveMove?: LiveMove;
};

export type PlannedMovement = {
  transition: MapUnitTransition;
  source: UnitLocation;
  sourceKey: string;
  destinationKey: string;
  target: UnitLocation;
  finalDestination?: LocatedStack;
  arrival: LocatedStack;
  staged: boolean;
  /** Swallowed by the gravity rift in this system (flies there, never arrives). */
  lostAt?: string;
};

export type ReplayInventory = {
  expectedTotals: Map<string, number>;
  finalTotals: Map<string, number>;
  locations: Map<string, UnitLocation>;
};

/** A movement with factions resolved: compact AsyncTI4 movement state or a live move. */
export type ResolvedMovement = {
  targetPosition: string;
  targetHolder: string;
  sources: {
    position: string;
    holder: string;
    units: {
      faction: string;
      unitId: string;
      states: StateCounts;
      /** Destination holder for this unit (landings spread over planets). */
      toHolder?: string;
      /** Swallowed by the gravity rift in this system: never reaches the target. */
      lostAt?: string;
    }[];
  }[];
};
