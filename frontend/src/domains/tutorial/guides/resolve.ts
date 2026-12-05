import { findSearchHits } from "@/domains/search/searchHits";
import { searchKey } from "@/domains/search/searchKeys";
import { findTutorialTargets } from "../targets";
import type { GuideTarget } from "./types";

/**
 * The elements a guide target stands for right now (none = not on screen). Region ids use the
 * tutorial registry; systems and planets are found on the board by the map search tags.
 */
export function resolveGuideTarget(target: GuideTarget): HTMLElement[] {
  if (target.kind === "region") return findTutorialTargets(target.id);
  return findSearchHits([searchKey(target.kind, target.id)], true).slice(0, 1);
}

/** Every element of a target list, each once. */
export function resolveGuideTargets(targets: readonly GuideTarget[]): HTMLElement[] {
  return [...new Set(targets.flatMap(resolveGuideTarget))];
}
