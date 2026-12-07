/**
 * Galvanize (Last Bastion ability, T-0147) in the battle window. Card
 * (`assets/data/abilities/te_abilities.json` "galvanize"): "Galvanized units roll 1 additional die for
 * combat rolls and unit abilities." Source of the look: the ability's flavour (`cardLore.ts`
 * "galvanize"): "the Bastion commander raised the white iron standard. Along the mud line, exhausted
 * riflemen locked fresh magazines and climbed back to the wall." A galvanized unit carries that white
 * iron standard (`BattleFleet`, `galvanizeFx.module.css`), and the standard flares as its side rolls -
 * the extra die it brings. Not the removed electricity pun (T-0065).
 */
import { getFactionImage } from "@/entities/lookup/factions";
import type { Volley } from "./useBattleFx";

/**
 * The faction whose emblem the pennant carries (user decision 2026-12-07): the owner of the ability,
 * `te_abilities.json` "galvanize" -> `"faction": "bastion"` (The Last Bastion).
 */
export const GALVANIZE_FACTION = "bastion";

/** CSS `url()` of the Last Bastion emblem on the pennant (the local faction image, R2.4 offline). */
export function galvanizeEmblem(): string {
  return `url("${getFactionImage(GALVANIZE_FACTION)}")`;
}

/** How long one flare of the standard lasts (ms). */
export const FLARE_MS = 700;

/** The standard of a galvanized unit flares (Web Animations, no React state); still under reduced motion. */
export function flareStandard(unit: Element, delayMs: number): void {
  const standard = unit.querySelector("[data-galv-standard]");
  if (!standard || typeof standard.animate !== "function") return;
  if (globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  standard.animate(
    [
      { filter: "brightness(1)", scale: "1" },
      { filter: "brightness(2.1) drop-shadow(0 0 7px rgb(255 196 84))", scale: "1.12", offset: 0.22 },
      { filter: "brightness(1)", scale: "1" },
    ],
    { duration: FLARE_MS, delay: Math.max(0, delayMs), easing: "ease-out" },
  );
}

/**
 * Which galvanized units of a volley roll, and when their side opens fire: the units of a side whose
 * type fired a bolt in this volley (`data-ship-base` = the bolt's `baseType`, as the volley planner
 * matches shooters). A Proxima roll is the tech's own BOMBARDMENT, not a unit's roll: nothing rallies.
 */
export function rallyOf(volley: Volley, field: ParentNode): { unit: Element; delayMs: number }[] {
  if (volley.proxima) return [];
  return (["left", "right"] as const).flatMap((side) => {
    const bolts = volley.bolts.filter((b) => b.from === side);
    if (bolts.length === 0) return [];
    const types = new Set(bolts.map((b) => b.baseType));
    const first = Math.min(...bolts.map((b) => b.delayMs));
    return [...field.querySelectorAll(`[data-galvanized][data-ship-side="${side}"]`)]
      .filter((unit) => types.has(unit.getAttribute("data-ship-base") ?? ""))
      .map((unit) => ({ unit, delayMs: first }));
  });
}
