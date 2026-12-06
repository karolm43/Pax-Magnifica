import { useEffect, useRef, type RefObject } from "react";

import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { flareStandard, rallyOf } from "./galvanizeFx";
import type { Volley } from "./useBattleFx";

/**
 * Galvanize (T-0147): every new volley flares the white iron standard of each galvanized unit that
 * rolls in it, as its side opens fire (`galvanizeFx.ts`). Draws nothing itself; never touches state.
 */
export function GalvanizeRally({
  volleys,
  fieldRef,
}: {
  volleys: Volley[];
  fieldRef: RefObject<HTMLDivElement | null>;
}) {
  const seen = useRef(new Set<number>());
  useEffect(() => {
    const field = fieldRef.current;
    if (!field || prefersReducedMotion()) return;
    for (const volley of volleys) {
      if (seen.current.has(volley.id)) continue;
      seen.current.add(volley.id);
      for (const { unit, delayMs } of rallyOf(volley, field)) flareStandard(unit, delayMs);
    }
  }, [volleys, fieldRef]);
  return null;
}
