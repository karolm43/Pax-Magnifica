import {
  asyncOfBase,
  draftCapacity,
  draftProblems,
  pickGalvanized,
  pickKey,
  shipMax,
  type DraftPick,
  type MoveDraft,
  type MoveRouteData,
} from "./routeTypes";

/**
 * Flight plan of the Move Ships step (RULES.md 32.4): the player stages one LEG per source
 * system (ships + cargo + route), sees the combined result, then flies everything with one
 * `POST /tactical/move-batch`. Pure helpers - no React, no store.
 */

/** One-ship move bonuses ("+1 move for ONE ship this action"), as named by the route preview. */
export type MoveBoost = "gravity_drive" | "tempesta" | "imperator";

export const BOOST_NAMES: Record<MoveBoost, string> = {
  gravity_drive: "Gravity Drive",
  tempesta: "Ionian Fuel Refinery",
  imperator: "Imperator",
};

const BOOSTS = Object.keys(BOOST_NAMES) as MoveBoost[];

export type StagedLeg = {
  id: string;
  from: string;
  faction: string;
  via: string[];
  picks: Record<string, DraftPick>;
  /** Route preview the leg was staged with (route, ships, cargo along it). */
  route: MoveRouteData;
  /** Ion Storm choice for this leg's route (only when the preview asked for it). */
  ionStormToken?: boolean;
};

/** Leg shape of `POST /tactical/move-batch` (= `MoveShipsRequest`). */
export type MoveLegRequest = {
  faction: string;
  fromPosition: string;
  ships: { baseType: string; count: number; galvanized?: number }[];
  cargo: {
    baseType: string;
    count: number;
    fromZone: string;
    fromPosition: string;
    galvanized?: number;
  }[];
  route: string[] | null;
  ionStormToken: boolean | null;
  gravityDrive: boolean;
  tempesta: boolean;
  imperator: boolean;
};

const count = (picks: Record<string, DraftPick>, kind: DraftPick["kind"]) =>
  Object.values(picks)
    .filter((p) => p.kind === kind)
    .reduce((n, p) => n + p.count, 0);

export const legShipCount = (picks: Record<string, DraftPick>) => count(picks, "ship");
export const legCargoCount = (picks: Record<string, DraftPick>) => count(picks, "cargo");

/** One-ship bonus switches of the movement step. */
export type LegBoosts = { gravityDrive: boolean; tempesta: boolean; imperator: boolean };

const isOn = (boosts: LegBoosts, name: string): boolean =>
  (name === "gravity_drive" && boosts.gravityDrive) ||
  (name === "tempesta" && boosts.tempesta) ||
  (name === "imperator" && boosts.imperator);

/**
 * One-ship bonuses a leg uses: a picked ship that does not reach on its own (and not with a
 * picked Gravleash companion) uses the first combination the player has switched on; with none
 * switched on, the first one the route preview offers is named.
 */
export function neededBoosts(
  route: MoveRouteData,
  picks: Record<string, DraftPick>,
  boosts: LegBoosts,
): MoveBoost[] {
  const picked = new Set(
    Object.values(picks)
      .filter((p) => p.kind === "ship" && p.count > 0)
      .map((p) => p.baseType),
  );
  const needed = new Set<MoveBoost>();
  for (const ship of route.ships) {
    if (!picked.has(ship.baseType) || !ship.reachable || ship.alone) continue;
    if (ship.withShips.some((bt) => picked.has(bt))) continue;
    const options = ship.bonusOptions;
    const combo = options.find((o) => o.every((name) => isOn(boosts, name))) ?? options[0] ?? [];
    for (const name of combo) {
      if ((BOOSTS as string[]).includes(name)) needed.add(name as MoveBoost);
    }
  }
  return BOOSTS.filter((b) => needed.has(b));
}

/** The leg being edited in the route box, as a stageable leg (null = nothing to stage yet). */
export function draftAsLeg(
  draft: MoveDraft,
  id: string,
  ionStormToken?: boolean,
): StagedLeg | null {
  const route = draft.route;
  if (!route?.route) return null;
  if (legShipCount(draft.picks) + legCargoCount(draft.picks) === 0) return null;
  return {
    id,
    from: draft.from,
    faction: draft.faction,
    via: draft.via,
    picks: draft.picks,
    route,
    ionStormToken: route.ionStormChoice ? ionStormToken : undefined,
  };
}

/** Why the picked units cannot fly along the previewed route (the backend would refuse too). */
export function legProblems(
  draft: MoveDraft,
  boosts: LegBoosts,
  nameOf: (baseType: string) => string = (bt) => bt,
): string[] {
  const route = draft.route;
  if (!route) return [];
  const problems = draftProblems(
    draft,
    nameOf,
    boosts.gravityDrive || boosts.tempesta || boosts.imperator,
  );
  for (const p of route.route ? Object.values(draft.picks) : []) {
    const ship = p.kind === "ship" && route.ships.find((s) => s.baseType === p.baseType);
    if (!ship || p.count <= shipMax(ship)) continue;
    problems.push(
      ship.reachable
        ? `Only ${shipMax(ship)} ${nameOf(p.baseType)} can reach - take the others off this leg.`
        : `${nameOf(p.baseType)} cannot reach${ship.reason ? `: ${ship.reason}` : ""}.`,
    );
  }
  for (const boost of neededBoosts(route, draft.picks, boosts)) {
    if (!isOn(boosts, boost)) {
      problems.push(`This leg needs ${BOOST_NAMES[boost]} - turn it on in the movement step.`);
    }
  }
  const cap = draftCapacity(draft);
  if (legShipCount(draft.picks) > 0) {
    if (cap.used > cap.total) {
      problems.push(
        `Too little capacity: the cargo needs ${cap.used}, the ships carry ${cap.total}.`,
      );
    }
  } else if (legCargoCount(draft.picks) > 0) {
    problems.push("Fighters and ground forces need a ship to carry them.");
  }
  return problems;
}

/** Why this draft cannot join the flight plan yet; null = it can. */
export function legBlocker(
  draft: MoveDraft,
  boosts: LegBoosts,
  nameOf?: (baseType: string) => string,
): string | null {
  const path = draft.route?.route;
  if (legShipCount(draft.picks) + legCargoCount(draft.picks) === 0) return "Pick units first.";
  if (!draft.route) return "Looking for the route.";
  if (!path) return draft.route.reason || "No legal route.";
  // The preview still shows the route from before the last waypoint click.
  if (draft.via.some((v) => !path.includes(v))) return "Looking for the route.";
  const [problem] = legProblems(draft, boosts, nameOf);
  if (problem) return problem;
  return draft.route.ionStormChoice && draft.ionStormToken === undefined
    ? "Choose the Ion Storm wormhole in the tactical window."
    : null;
}

/** A second drop from the same system: the counts add up (the route preview caps them). */
export function mergePicks(
  have: Record<string, DraftPick>,
  added: Record<string, DraftPick>,
): Record<string, DraftPick> {
  const next = { ...have };
  for (const [key, pick] of Object.entries(added)) {
    const old = next[key];
    next[key] = old
      ? { ...old, count: old.count + pick.count, max: Math.max(old.max, pick.max) }
      : pick;
  }
  return next;
}

/** Units of this pick key already staged in OTHER legs (the same ships cannot fly twice). */
export function stagedElsewhere(
  plan: StagedLeg[],
  exceptId: string | undefined,
  target: Pick<DraftPick, "kind" | "position" | "zone" | "baseType">,
): number {
  const key = pickKey(target);
  return plan
    .filter((leg) => leg.id !== exceptId)
    .reduce((n, leg) => n + (leg.picks[key]?.count ?? 0), 0);
}

/** Bonuses needed by more than one leg: each extends only one ship per action. */
export function boostConflicts(
  legs: StagedLeg[],
  boosts: LegBoosts,
): { boost: MoveBoost; froms: string[] }[] {
  return BOOSTS.flatMap((boost) => {
    const froms = legs
      .filter((leg) => neededBoosts(leg.route, leg.picks, boosts).includes(boost))
      .map((leg) => leg.from);
    return froms.length > 1 ? [{ boost, froms }] : [];
  });
}

/** Request body of one leg; only the bonuses this leg needs are spent on it. */
export function legRequest(leg: StagedLeg, enabled: LegBoosts): MoveLegRequest {
  const boosts = neededBoosts(leg.route, leg.picks, enabled);
  const picks = Object.values(leg.picks).filter((p) => p.count > 0);
  // Sent only for stacks with galvanized units (RULES.md 62.27).
  const token = (p: DraftPick) => {
    const { max, value } = pickGalvanized(leg.route, p);
    return max > 0 ? { galvanized: value } : {};
  };
  return {
    faction: leg.faction,
    fromPosition: leg.from,
    ships: picks
      .filter((p) => p.kind === "ship")
      .map((p) => ({ baseType: p.baseType, count: p.count, ...token(p) })),
    cargo: picks
      .filter((p) => p.kind === "cargo")
      .map((p) => ({
        baseType: p.baseType,
        count: p.count,
        fromZone: p.zone,
        fromPosition: p.position,
        ...token(p),
      })),
    route: leg.route.route,
    ionStormToken: leg.route.ionStormChoice ? (leg.ionStormToken ?? null) : null,
    gravityDrive: boosts.includes("gravity_drive"),
    tempesta: boosts.includes("tempesta"),
    imperator: boosts.includes("imperator"),
  };
}

/**
 * When a ship that "may move before or after your other ships" (Hil Colish, RULES.md 62.19)
 * flies - always the player's explicit choice, no "Auto" (user decision 2026-11-27); `null` =
 * not chosen yet (the plan cannot fly while the choice is asked).
 */
export type SeparateOrder = "before" | "after";

/** A leg flying a ship that moves separately (by the route preview of the engine's hook). */
export function movesSeparately(leg: StagedLeg): boolean {
  return leg.route.ships.some(
    (ship) =>
      ship.movesSeparately === true &&
      Object.values(leg.picks).some(
        (p) => p.kind === "ship" && p.baseType === ship.baseType && p.count > 0,
      ),
  );
}

/** True when the order choice matters: a separately moving leg AND other legs in the plan. */
export function needsSeparateOrder(legs: StagedLeg[]): boolean {
  const separate = legs.filter(movesSeparately).length;
  return separate > 0 && separate < legs.length;
}

/**
 * Flights the plan is sent as, in order. "Before": the separate legs fly first as their own
 * request (the state is committed, the rest then fly with its delta in its NEW system);
 * "after": one request with the separate legs last.
 */
export function flightBatches(legs: StagedLeg[], order: SeparateOrder | null): StagedLeg[][] {
  if (!needsSeparateOrder(legs)) return legs.length > 0 ? [legs] : [];
  const separate = legs.filter(movesSeparately);
  const rest = legs.filter((leg) => !movesSeparately(leg));
  return order === "before" ? [separate, rest] : [[...rest, ...separate]];
}

/**
 * A leg re-planned after an earlier flight of the same plan (Hil Colish "before": its delta
 * wormhole is now in its NEW system). `fresh` = the route preview of the leg's source and
 * waypoints on the current board. Returns the leg with the new route, or why it cannot fly.
 */
export function replannedLeg(
  leg: StagedLeg,
  fresh: MoveRouteData,
  nameOf: (baseType: string) => string = (bt) => bt,
): StagedLeg | string {
  const where = `Ships from ${leg.from}`;
  if (!fresh.route) return `${where} can no longer reach the active system: ${fresh.reason || "no legal route"}.`;
  const route = fresh.route;
  for (const p of Object.values(leg.picks)) {
    if (p.count <= 0) continue;
    if (p.kind === "ship") {
      const ship = fresh.ships.find((s) => s.baseType === p.baseType);
      if (!ship || shipMax(ship) < p.count) {
        return `${where}: ${nameOf(p.baseType)} can no longer reach the active system${ship?.reason ? ` (${ship.reason})` : ""}.`;
      }
    } else if (p.position !== leg.from && !route.includes(p.position)) {
      return `${where}: the new route no longer passes ${p.position} to pick up ${nameOf(p.baseType)}.`;
    }
  }
  return { ...leg, route: fresh, ionStormToken: fresh.ionStormChoice ? leg.ionStormToken : undefined };
}

export type IncomingFleet = {
  /** Ships flying in (asyncId -> count), fighters included. */
  ships: Record<string, number>;
  /** Cargo carried in (asyncId -> count). */
  cargo: Record<string, number>;
  nonFighterShips: number;
  fighters: number;
  groundForces: number;
  /** Capacity the incoming ships bring. */
  capacity: number;
};

/** Everything the plan brings into the active system (combined preview before flying). */
export function planIncoming(legs: StagedLeg[]): IncomingFleet {
  const incoming: IncomingFleet = {
    ships: {},
    cargo: {},
    nonFighterShips: 0,
    fighters: 0,
    groundForces: 0,
    capacity: 0,
  };
  for (const leg of legs) {
    for (const p of Object.values(leg.picks)) {
      if (p.count <= 0) continue;
      const asyncId = asyncOfBase(p.baseType);
      const bucket = p.kind === "ship" ? incoming.ships : incoming.cargo;
      bucket[asyncId] = (bucket[asyncId] ?? 0) + p.count;
      if (p.baseType === "fighter") incoming.fighters += p.count;
      else if (p.kind === "ship") incoming.nonFighterShips += p.count;
      else incoming.groundForces += p.count;
      if (p.kind === "ship") {
        const ship = leg.route.ships.find((s) => s.baseType === p.baseType);
        incoming.capacity += (ship?.capacity ?? 0) * p.count;
      }
    }
  }
  return incoming;
}

let legSeq = 0;
/** Fresh id for a staged leg. */
export function newLegId(): string {
  legSeq += 1;
  return `leg-${legSeq}`;
}
