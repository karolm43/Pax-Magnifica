/**
 * Re-export only (T-0529 attempt 2): the one implementation of `useMoreBelow` lives in ds
 * (`frontend/src/ds/useMoreBelow.ts`) so the FullscreenWindow scene shell can use it without ds
 * importing from shared/ui. Existing `shared/ui/MoreBelow` imports keep working.
 */
export { MORE_BELOW_MIN_STEP, MORE_BELOW_SLACK, useMoreBelow } from "@/ds/useMoreBelow";
