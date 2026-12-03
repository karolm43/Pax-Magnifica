import type { PlayerData } from "@/entities/data/types";
import type { EffectMove } from "@/state/appStore";
import type { HeldPiece } from "@/domains/presence/heldStore";
import { baseTypeOf, isCargoUnit, isStructureUnit, movesAsCargo } from "./cargo";
import { summarizeSelection, type MultiSelection } from "./selectionCapacity";

/** A unit stack on the map, as its DOM node describes it (``data-ship-*``). */
export type BoardStack = {
  asyncId: string;
  faction: string;
  position: string;
  zone: string;
  count: number;
};

export const stackKey = (stack: Pick<BoardStack, "asyncId" | "zone">) =>
  `${stack.asyncId}|${stack.zone}`;

/** The unit stack under the pointer, or null. */
export function unitStackAt(clientX: number, clientY: number): BoardStack | null {
  return stackOf(
    document.elementFromPoint(clientX, clientY)?.closest<HTMLElement>("[data-ship-async]"),
  );
}

/** Is there anything left in the source system that could still join the hand? */
export function canTakeMoreUnits(
  hand: MultiSelection,
  players: PlayerData[] | undefined,
  effect: EffectMove | null,
): boolean {
  const nodes = document.querySelectorAll<HTMLElement>(
    `[data-ship-pos="${CSS.escape(hand.fromPosition)}"]`,
  );
  return Array.from(nodes).some((node) => {
    const stack = stackOf(node);
    return stack !== null && "selection" in scoopStack(hand, stack, false, players, effect);
  });
}

function stackOf(el: HTMLElement | null | undefined): BoardStack | null {
  const { shipAsync, shipFaction, shipPos, shipZone, shipCount } = el?.dataset ?? {};
  if (!shipAsync || !shipFaction || !shipPos) return null;
  return {
    asyncId: shipAsync,
    faction: shipFaction,
    position: shipPos,
    zone: shipZone ?? "space",
    count: Number(shipCount ?? 1),
  };
}

export type ScoopResult =
  | { selection: MultiSelection }
  /** ``refusal`` = the sentence for the player. */
  | { refusal: string; reason: "foreign" | "taken" | "capacity" };

/**
 * Takes units of ``stack`` into the hand: one, or as many as fit (``all``). Ships come as a whole
 * stack; cargo only up to the free capacity in the hand (RULES.md 32.3 T1). A preview - the
 * backend judges the move.
 */
export function scoopStack(
  hand: MultiSelection,
  stack: BoardStack,
  all: boolean,
  players: PlayerData[] | undefined,
  effect: EffectMove | null,
): ScoopResult {
  const foreign = (refusal: string): ScoopResult => ({ refusal, reason: "foreign" });
  if (stack.faction !== hand.faction) return foreign("Not your units");
  if (stack.position !== hand.fromPosition) return foreign("Only units from the same system");
  if (isStructureUnit(stack.asyncId)) return foreign("Structures cannot move");
  if (
    effect &&
    (stack.zone !== "space" || !effect.dests[`${stack.position}|${baseTypeOf(stack.asyncId)}`])
  ) {
    return foreign("This effect cannot move that unit");
  }
  const key = stackKey(stack);
  const have = hand.items[key]?.count ?? 0;
  let room = stack.count - have;
  if (room <= 0) return { refusal: "Already in your hand", reason: "taken" };
  const player = players?.find((p) => p.faction === hand.faction);
  if (movesAsCargo(stack.asyncId, stack.faction, player)) {
    const { capacity, used } = summarizeSelection(hand, players);
    room = Math.min(room, capacity - used);
    if (room <= 0) {
      return {
        refusal: capacity === 0 ? "No cargo space in your hand" : "Cargo space is full",
        reason: "capacity",
      };
    }
  }
  return {
    selection: {
      ...hand,
      items: {
        ...hand.items,
        [key]: { asyncId: stack.asyncId, fromZone: stack.zone, count: have + (all ? room : 1) },
      },
    },
  };
}

/** The selection as pieces in the hand: one entry per unit type, ships before cargo. */
export function heldUnits(selection: MultiSelection): HeldPiece[] {
  const counts = new Map<string, number>();
  for (const item of Object.values(selection.items)) {
    counts.set(item.asyncId, (counts.get(item.asyncId) ?? 0) + item.count);
  }
  return [...counts]
    .map(([id, count]) => ({ kind: "unit" as const, id, count }))
    .sort((a, b) => Number(isCargoUnit(a.id)) - Number(isCargoUnit(b.id)));
}
