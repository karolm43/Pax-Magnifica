import { useCallback, useMemo } from "react";
import { fetchJson } from "@/api/fetchJson";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useAppStore } from "@/state/appStore";
import {
  BOOST_NAMES,
  boostConflicts,
  draftAsLeg,
  flightBatches,
  legBlocker,
  legCargoCount,
  legRequest,
  legShipCount,
  needsSeparateOrder,
  newLegId,
  planIncoming,
  replannedLeg,
  type IncomingFleet,
  type SeparateOrder,
  type StagedLeg,
} from "./flightPlan";
import type { MoveDraft, MoveRouteData } from "./routeTypes";

const unitCount = (picks: MoveDraft["picks"]) => legShipCount(picks) + legCargoCount(picks);

/** Fresh route preview of a leg (its source + waypoints) on the board as it is NOW. */
async function freshRoute(leg: StagedLeg): Promise<MoveRouteData> {
  return fetchJson<MoveRouteData>(
    `/bot/tactical/move-route?faction=${encodeURIComponent(leg.faction)}&from_position=${encodeURIComponent(leg.from)}&via=${encodeURIComponent(leg.via.join(","))}`,
    "moveRoute",
  );
}

export type FlightPlanState = {
  /** Legs that "Fly" sends: staged legs + the leg open in the editor (when complete). */
  legs: StagedLeg[];
  /** Everything picked, also units whose leg is not ready (``blocker`` then says why). */
  ships: number;
  cargo: number;
  systems: number;
  incoming: IncomingFleet;
  /** Why the plan cannot fly yet (null = ready, or nothing staged). */
  blocker: string | null;
  /** The plan holds a ship that may move before or after the others (Hil Colish) + other legs. */
  separateOrderAsked: boolean;
  separateOrder: SeparateOrder | null;
  setSeparateOrder: (order: SeparateOrder) => void;
  fly: () => Promise<void>;
  discard: () => void;
};

/**
 * Flight plan of the Move Ships step (RULES.md 32.4) as the tactical window uses it: legs to
 * send, combined numbers for the preview, and ``fly`` = one ``/tactical/move-batch``. The leg
 * open in the editor is flown too, so "Fly" never silently drops what the player just picked.
 */
export function useFlightPlan(): FlightPlanState {
  const plan = useAppStore((s) => s.movePlan);
  const draft = useAppStore((s) => s.moveDraft);
  const waiting = useAppStore((s) => s.waitingDrafts);
  const gravityDrive = useAppStore((s) => s.gravityDrive);
  const tempesta = useAppStore((s) => s.tempesta);
  const imperator = useAppStore((s) => s.imperator);
  const flying = useAppStore((s) => s.flyingLegs);
  const clearMovePlan = useAppStore((s) => s.clearMovePlan);
  const separateOrder = useAppStore((s) => s.separateMoveOrder);
  const setSeparateOrder = useAppStore((s) => s.setSeparateMoveOrder);
  const setNotice = useAppStore((s) => s.setNotice);
  const { moveBatch } = useBoardEditor();

  // The open leg joins the plan when it is complete; otherwise it holds "Fly" with its reason,
  // and so does every pick that waits behind it.
  const boosts = useMemo(
    () => ({ gravityDrive, tempesta, imperator }),
    [gravityDrive, tempesta, imperator],
  );
  const openReason = draft ? legBlocker(draft, boosts) : null;
  const openLeg =
    draft && openReason === null
      ? draftAsLeg(draft, draft.legId ?? "open", draft.ionStormToken)
      : null;
  const unready = [
    ...(draft && !openLeg && unitCount(draft.picks) > 0 ? [draft] : []),
    ...waiting,
  ];
  const settled = plan.filter(
    (l) => l.id !== openLeg?.id && !unready.some((d) => d.legId === l.id),
  );
  const legs = openLeg ? [...settled, openLeg] : settled;
  const all = [...flying, ...legs, ...unready];

  // A staged leg whose bonus was switched off again must not spend it.
  const grounded = settled.find((l) => legBlocker(l, boosts) !== null);
  const conflicts = boostConflicts(legs, boosts);
  const blocker = unready.length > 0
    ? unready[0] === draft
      ? `Units from ${draft.from}: ${openReason}`
      : `Units from ${unready[0].from} are not in the plan yet - click their system.`
    : grounded
      ? `Units from ${grounded.from}: ${legBlocker(grounded, boosts)}`
    : conflicts.length > 0
      ? `${BOOST_NAMES[conflicts[0].boost]} extends only ONE ship per action - legs from ${conflicts[0].froms.join(" and ")} both need it.`
      : needsSeparateOrder(legs) && separateOrder === null
        ? "Choose whether the separately moving ship flies before or after the others."
        : null;

  const faction = legs[0]?.faction ?? null;
  const fly = useCallback(async () => {
    const store = useAppStore.getState();
    if (!faction || legs.length === 0 || blocker || store.flyingLegs.length > 0) return;
    // From here the sent legs are out of the plan: drops made during the request stay in it.
    const sent = legs.map((leg) => (leg.id === "open" ? { ...leg, id: newLegId() } : leg));
    store.launchLegs(sent, openLeg ? draft : null);
    try {
      // Hil Colish before / after the other ships: one or two flights in that order.
      const batches = flightBatches(sent, separateOrder);
      for (const [index, planned] of batches.entries()) {
        // A later flight re-plans its legs on the board the earlier one left (the routes were
        // previewed with Hil Colish where it started); the player's waypoints are kept.
        let batch = planned;
        if (index > 0) {
          const replanned = await Promise.all(
            planned.map(async (leg) => replannedLeg(leg, await freshRoute(leg))),
          );
          const problem = replanned.find((r): r is string => typeof r === "string");
          if (problem) {
            setNotice(problem, "error");
            return;
          }
          batch = replanned as StagedLeg[];
        }
        await moveBatch(faction, batch.map((leg) => legRequest(leg, boosts)));
        store.landLegs(batch);
      }
    } catch {
      // The reason (422, naming the leg) is shown by the notice panel; the plan stays to fix.
    } finally {
      store.settleFlight();
    }
  }, [faction, legs, draft, openLeg, blocker, boosts, separateOrder, moveBatch, setNotice]);

  return {
    legs,
    ships: all.reduce((n, l) => n + legShipCount(l.picks), 0),
    cargo: all.reduce((n, l) => n + legCargoCount(l.picks), 0),
    systems: new Set(all.map((l) => l.from)).size,
    incoming: planIncoming([...flying, ...legs]),
    blocker,
    separateOrderAsked: needsSeparateOrder(legs),
    separateOrder,
    setSeparateOrder,
    fly,
    discard: clearMovePlan,
  };
}
