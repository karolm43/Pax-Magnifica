import { useAppStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { getColorAlias } from "@/entities/lookup/colors";
import { lookupUnit } from "@/entities/lookup/units";
import {
  BOOST_NAMES,
  draftAsLeg,
  legCargoCount,
  legShipCount,
  neededBoosts,
  newLegId,
  stagedElsewhere,
} from "./flightPlan";
import {
  asyncOfBase,
  draftCapacity,
  draftProblems,
  otherRoleCount,
  pickKey,
  type PickTarget,
} from "./routeTypes";

export type LegBoosts = { gravityDrive: boolean; tempesta: boolean; imperator: boolean };

/**
 * The leg being picked in the Move Ships step (``moveDraft``), shared by the unit picker next
 * to the source system on the map (``MoveUnitPicker``) and the leg editor in the tactical
 * window (``MoveRouteBox``): both edit the SAME draft, so the counters always agree. Nothing
 * enters the flight plan until ``stage`` (RULES.md 32.4: ships are declared, then fly together).
 */
export function useLegEditor(boosts: LegBoosts) {
  const gameData = useGameData();
  const draft = useAppStore((s) => s.moveDraft);
  const movePlan = useAppStore((s) => s.movePlan);
  const bumpDraftPick = useAppStore((s) => s.bumpDraftPick);
  const stageMoveDraft = useAppStore((s) => s.stageMoveDraft);
  const faction = draft?.faction ?? null;
  const player = gameData?.playerData?.find((p) => p.faction === faction);
  const colorAlias = getColorAlias(player?.color);
  const unitName = (asyncId: string) =>
    lookupUnit(asyncId, faction ?? "", player)?.name ?? asyncId.toUpperCase();

  const route = draft?.route ?? null;
  // Units staged in OTHER legs of the plan cannot be picked again here.
  const withoutStaged = (target: PickTarget): PickTarget => ({
    ...target,
    max: target.max - stagedElsewhere(movePlan, draft?.legId, target),
  });
  const bump = (target: PickTarget, delta: number) => bumpDraftPick(withoutStaged(target), delta);
  const roomFor = (target: PickTarget) =>
    draft ? withoutStaged(target).max - otherRoleCount(draft.picks, draft.from, target) : 0;
  const pickedOf = (target: PickTarget) => draft?.picks[pickKey(target)]?.count ?? 0;

  const enabled = {
    gravity_drive: boosts.gravityDrive,
    tempesta: boosts.tempesta,
    imperator: boosts.imperator,
  };
  const legBoosts = draft && route ? neededBoosts(route, draft.picks) : [];
  const problems = draft
    ? [
        ...draftProblems(
          draft,
          (bt) => unitName(asyncOfBase(bt)),
          boosts.gravityDrive || boosts.tempesta || boosts.imperator,
        ),
        ...legBoosts
          .filter((b) => !enabled[b])
          .map((b) => `This leg needs ${BOOST_NAMES[b]} - turn it on in the movement step.`),
      ]
    : [];
  const cap = draft ? draftCapacity(draft) : { used: 0, total: 0 };
  const shipCount = draft ? legShipCount(draft.picks) : 0;
  const cargoCount = draft ? legCargoCount(draft.picks) : 0;
  const stormMissing = Boolean(route?.ionStormChoice) && draft?.ionStormToken === undefined;
  const canStage =
    draft !== null &&
    shipCount + cargoCount > 0 &&
    route?.route != null &&
    problems.length === 0 &&
    !stormMissing;

  const stage = () => {
    if (!draft || !canStage) return;
    const leg = draftAsLeg(draft, draft.legId ?? newLegId(), draft.ionStormToken);
    if (leg) stageMoveDraft(leg);
  };

  return {
    draft,
    route,
    player,
    colorAlias,
    unitName,
    bump,
    roomFor,
    pickedOf,
    problems,
    cap,
    shipCount,
    cargoCount,
    stormMissing,
    canStage,
    stage,
  };
}
