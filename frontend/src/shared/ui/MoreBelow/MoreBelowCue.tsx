/**
 * Re-export only (T-0529 attempt 2): the one implementation of `MoreBelowCue` lives in ds
 * (`frontend/src/ds/MoreBelowCue.tsx`, with `MoreBelowCue.module.css`) so the FullscreenWindow
 * scene shell can draw the cue without ds importing from shared/ui. Existing
 * `shared/ui/MoreBelow` imports keep working.
 */
export { MoreBelowCue } from "@/ds/MoreBelowCue";
