---
id: T-0621
title: 12 px font floor back to green - lore button, faction backdrop, tactical trail
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

`src/styles/minFontSize.test.ts` (the 12 px UI text floor, T-0299) is red on HEAD. Raise the four offending sizes to
the floor so the guard is green again, without changing anything else in the look.

## Context

- User request 2026-12-16: "fix my changes" - the lore work committed in `f242f243` added sub-12 px text.
- Offenders reported by the guard:
  - `frontend/src/domains/player/components/PlayerTab/board/LoreButton.module.css:70` `font-size 10px`
  - `frontend/src/domains/player/components/PlayerTab/board/LoreButton.module.css:95` `font-size 11px`
  - `frontend/src/domains/setup/FactionBackdrop.module.css:798` `font-size 0.72em`
  - `frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.module.css:11` `font-size 11px`
- Use the design-system small type roles (`--ds-fz-xs` = 0.75rem = 12 px in `frontend/src/ds/tokens.css`, or
  `--text-micro` / `--text-label` in `frontend/src/styles/typography.css`) instead of new literals.
- Do not mark them as exceptions; the user wants them fixed.

## Steps

1. Replace the four sizes with the matching ds/typography token (>= 12 px). For `0.72em` check the parent size so the
   computed size is >= 12 px; prefer a rem token.
2. If a raised size now wraps or clips (lore button label, backdrop caption, trail step), adjust letter-spacing or
   padding in the same rule only.

## Done when

- `npx vitest --run src/styles/minFontSize.test.ts` is green.
- No other rule in the three files changes beyond the size and, if needed, its spacing.
- Anti-vacuity: the guard was red before (4 offenders listed above).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player/components/PlayerTab/board src/domains/setup/FactionBackdrop.tsx src/domains/game-shell/components/TacticalTrail
npx vitest --run src/styles/minFontSize.test.ts src/domains/player/components/PlayerTab src/domains/setup/FactionBackdrop.test.tsx src/domains/game-shell/components/TacticalTrail
```

## Out of scope

- Any other visual change to the lore button, backdrop or trail; `GameIntro*` (designer T-0614).

## Result

Changed files:
- `frontend/src/domains/player/components/PlayerTab/board/LoreButton.module.css`
  - `.paywallBadge` `font-size: 10px` -> `var(--ds-fz-xs)`
  - `.unlockBtn` `font-size: 11px` -> `var(--ds-fz-xs)`
- `frontend/src/domains/setup/FactionBackdrop.module.css`
  - `.paywallBadge` `font-size: 0.72em` -> `var(--ds-fz-xs)`
- `frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.module.css`
  - `.trail` `font-size: 11px` -> `var(--ds-fz-xs)`

No letter-spacing / padding adjustments were needed: `--ds-fz-xs` is `0.75rem` (12 px), the
design-system floor token, and nothing else in the three files changed.

QA (from `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` — FAILED, but only with pre-existing errors in
  parallel T-0595 files not touched here:
  `src/domains/setup/preview/FactionPreviewModal.test.tsx(352,7)` (`startingTech`),
  `src/domains/setup/room/FactionBoard.tsx(19,20)` (`useRef` unused),
  `src/domains/setup/room/FactionBoard.tsx(23,1)` (`hasDeferredStartingTech` unused).
  No errors in any file touched by this ticket.
- `npx eslint src/domains/player/components/PlayerTab/board src/domains/setup/FactionBackdrop.tsx src/domains/game-shell/components/TacticalTrail` — PASS (empty output).
- `npx vitest --run src/styles/minFontSize.test.ts src/domains/player/components/PlayerTab src/domains/setup/FactionBackdrop.test.tsx src/domains/game-shell/components/TacticalTrail` — PASS (12 files, 80 tests).

### Anti-vacuity
- Red before (unmodified HEAD): `npx vitest --run src/styles/minFontSize.test.ts` failed at
  `src/styles/minFontSize.test.ts:149:23` (`expect(offenders).toEqual([])`) with exactly 4 offenders:
  - `\domains\game-shell\components\TacticalTrail\TacticalTrail.module.css:11 font-size 11px`
  - `\domains\player\components\PlayerTab\board\LoreButton.module.css:70 font-size 10px`
  - `\domains\player\components\PlayerTab\board\LoreButton.module.css:95 font-size 11px`
  - `\domains\setup\FactionBackdrop.module.css:798 font-size 0.72em`
- Green after the three CSS edits: same command passes (6/6 tests; `has no UI text size under 12px in any stylesheet or inline style` green).

Skipped checks: none.
Open questions: none.
