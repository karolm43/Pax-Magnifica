---
id: T-0437
title: Clipped panels - Harrow extra-die tiles, Space Cannon rows, agenda card text, "Score nothing" button
status: done
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

Four small windows show everything they contain: the Harrow "Extra die" pick list has no empty dashed tile cut
by the scroll edge; the Space Cannon panel row under "Your Space Cannon" is full height; the agenda card text is
readable to the end (or shows it scrolls); the "Score nothing" button in the status window is fully visible.

## Context

- Findings (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): N3 (23.4), N4 (25.1), N5 (27.1, text ends at "Against: All
  players except the player who cast"), N6 (32.4).
- Files: `frontend/src/domains/offers/DecisionTiles.tsx:343`;
  `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.tsx:474`;
  `frontend/src/domains/agenda/AgendaCard.tsx:64`;
  `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx:687` (+ their CSS modules).
- Clipped-text guard in the sweep: `frontend/e2e/audit/windows.audit.ts:394-418` (`no-clipped-text`).

## Steps

1. `DecisionTiles.tsx` - no placeholder tile when there are no more options; the grid wraps instead of a cut row.
2. `SpaceCannonStepPanel.tsx` - the row keeps its natural height (no fixed height / overflow hidden on the list).
3. `AgendaCard.tsx` - full text: grow the text box or add the same scroll cue as T-0436 step 3.
4. `StatusPhasePanel.tsx` - action row inside the window's padding (sticky footer), never under the bottom edge.
5. One role-based vitest per component where a test file already exists; do not create snapshot tests.

## Done when

- The four states look right at 1280x800 in the dev UI page; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/agenda src/domains/game-shell/components
npx vitest --run src/domains/agenda src/domains/game-shell/components/StatusPhasePanel src/domains/offers
```

## Out of scope

- `DecisionColumn.tsx`, `OffersModal.tsx`, `AbilityPrompts.module.css` (T-0435). Backend.

## Progress

- Diagnosis (from the 2026-12-12 shots):
  - N3: the "empty dashed tile" is the real "No extra die" decline option (`src/core/hooks/factions/l1z1x.py:274`),
    rendered by `DeclineRow` as a full 56 px tile and cut by the battle column's scroll edge. Not a placeholder.
  - N4: `SpaceCannonStepPanel` has no fixed height; the whole tactical window scrolls in `.scroll`
    (`TacticalActionWindow.module.css:254`), so the turn card starts below the fold on a short window.
  - N5: `.agendaText` already scrolls (`AgendaOverlay.module.css:354`) but shows no cue.
  - N6: "Score nothing" is the last child of the scrolling `.well` (`StatusPhasePanel.module.css:139`).
- Plan: compact decline row; turn card scrolls itself into view; agenda "More below" cue; sticky finish bar.
- Done: all four code changes + tests (StatusPhasePanel, AgendaCard, SpaceCannonStepPanel, new
  DecisionTiles.test.tsx). QA run; see ## Result.

## Result

Files (frontend only, nothing committed):
- N3 `frontend/src/domains/offers/DecisionFields.module.css` (`.declineRow .tile`, the CSS module of
  `DecisionTiles.tsx`): decline tiles are compact (40 px, not 56 px). The "empty dashed tile" was the real
  "No extra die" option (`src/core/hooks/factions/l1z1x.py:274`), cut by the battle centre column's scroll
  edge. It was never a placeholder, so nothing was removed. `DecisionTiles.tsx` itself is unchanged. New
  `frontend/src/domains/offers/DecisionTiles.test.tsx` (role-based + CSS contract).
- N4 `SpaceCannonStepPanel.tsx` / `.module.css`: the list had no fixed height or `overflow: hidden`. The whole
  tactical window scrolls (`TacticalActionWindow.module.css:254`). The viewer's turn (GLS toggle + turn card)
  is now one `role="group"` (`.turnSlot`) that calls `scrollIntoView({block:"nearest"})` when the turn opens.
  Test added to `SpaceCannonStepPanel.test.tsx`.
- N5 `frontend/src/domains/agenda/AgendaCard.tsx` + `AgendaOverlay.module.css`: `AgendaTextBox` wraps the
  scrolling `.agendaText` and shows a fade + "More below" button (12 px) while text is below the edge; the
  button scrolls 70 % of the box. Same behaviour as T-0436's `useMoreBelow`. Tests in `AgendaCard.test.tsx`.
- N6 `StatusPhasePanel.tsx` / `.module.css`: "Score nothing / Done scoring" sits in a sticky footer
  (`.finishBar`, `role="group" aria-label="Finish scoring"`, `position: sticky; bottom: 0`, opaque
  `--ds-ground` floor) at the end of the scrolling `.well`. `ScoreStep` is exported for the test.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint` on the 8 changed tsx/ts files: exit 0.
- `npx vitest --run src/domains/offers src/domains/agenda src/domains/game-shell/components/StatusPhasePanel
  src/styles src/domains/game-shell/components/SpaceCannonStepPanel.test.tsx`: 30 of 31 files passed and
  180 of 181 tests passed. The one failure is `src/domains/offers/AbilityPrompts.test.ts` › "visibleAvailableNow
  (T-0423 attempt 2) › the desk gate…". `AbilityPrompts.tsx` and `AbilityPrompts.test.ts` hold uncommitted
  changes from the parallel T-0423 session; this ticket did not touch them.
- Skipped: Playwright and the 1280x800 visual check. These are deferred to the T-0294 window sweep re-run.
  `npm run build` was not run because no imports, assets or Vite config moved.

For the orchestrator:
- N3 is only fully fixed together with T-0436's "More below" cue on the battle `.center`. The Harrow frame is
  docked in that column. The compact decline only saves height.
- `AgendaTextBox` and `BattleCenter.tsx` `useMoreBelow` are two copies of the same hook. A shared
  `useMoreBelow` in `shared/` could replace both once T-0436 lands (outside this ticket's file list).

### Attempt 2

Reviewer CHANGES_REQUESTED (no blockers), all points addressed:
- **Shared cue (SHOULD_FIX 2).** New `frontend/src/shared/ui/MoreBelow/` holds `useMoreBelow.ts` (hook),
  `MoreBelowCue.tsx` (wrapper + ds `buttonClass("default", "sm")` button), `MoreBelow.module.css` (icon gap,
  click-through, chevron nudge), `index.ts` and `MoreBelow.test.tsx`. Constants: `MORE_BELOW_SLACK = 8` px
  covers sub-pixel rounding and is under one 12 px line. `MORE_BELOW_MIN_STEP = 80` px is the floor of the
  70 % scroll step (Attempt 1's agenda copy used 60, now gone). `BattleCenter.tsx` lost its local
  `useMoreBelow` / `ScrollCue` body: `ScrollCue` now renders `MoreBelowCue` with the battle's
  `.scrollCue` / `.scrollCueBtn` placement classes, and the unused `useState`, `RefObject` and
  `IconChevronDown` imports are dropped. `BattleOverlay.module.css` is unchanged; its `.scrollCueBtn` still
  repeats `gap` / `pointer-events`, which is harmless. `AgendaCard.tsx` uses the shared hook and cue, and
  its own `.agendaMoreBtn` CSS is removed.
- **Nits.** `data-more-below` is now asserted in `AgendaCard.test.tsx` (set while text is hidden, gone at
  the end). The cue button is ds `sm` = `--ds-btn-h-sm` 32 px, asserted ≥ 24 px in `MoreBelow.test.tsx`.
  `SpaceCannonStepPanel.tsx`: `isMine(faction)` is computed before the early return, and the scroll effect
  depends on `[turnKey, turnMine]`, so a late flip of the seat still scrolls. New test "still scrolls when
  the turn becomes this seat's after the panel opened". `StatusPhasePanel.module.css`: `.section` defines
  `--section-pad-x` / `--section-pad-bottom`, and `.finishBar` margins and padding derive from them
  (asserted).

QA (in `frontend/`):
- `npx vitest --run src/domains/agenda src/domains/battle src/domains/game-shell/components/StatusPhasePanel
  src/domains/game-shell/components/SpaceCannonStepPanel.test.tsx src/domains/offers src/shared/ui src/styles`
  passed: 94 files, 773 tests (`battleCenterLayout.test.tsx` included).
- `npx eslint src/shared/ui/MoreBelow src/domains/battle/BattleCenter.tsx src/domains/agenda
  src/domains/game-shell/components/SpaceCannonStepPanel.tsx …SpaceCannonStepPanel.test.tsx
  src/domains/game-shell/components/StatusPhasePanel src/domains/offers/DecisionTiles.test.tsx`: exit 0.
- `npx tsc --noEmit -p tsconfig.app.json`: exit 2. Every error is in
  `src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` (lines 2598-2636, JSX syntax). That
  file is uncommitted work of a parallel session, not touched here. No error is in any file of this ticket.
- Skipped: Playwright and the 1280x800 visual check (deferred to the T-0294 sweep re-run); `npm run build`.

### Anti-vacuity

A real run on 2026-12-12. Each key hunk was reverted, the targeted tests were run, the hunk was restored,
and the full QA set above was re-run green (94 files, 773 tests).

| reverted hunk | failing test |
|---|---|
| `StatusPhasePanel.module.css` `.finishBar`: `position: sticky` removed | `StatusPhasePanel.test.tsx` › ScoreStep finish bar › keeps the footer stuck to the bottom of the scrolling well on an opaque floor |
| `AgendaCard.tsx` cue: `{more ? …}` → `{more && false ? …}` | `AgendaCard.test.tsx` › long text shows that it scrolls › offers More below while the text runs past the box and drops it at the end |
| `SpaceCannonStepPanel.tsx` effect deps `[turnKey, turnMine]` → `[turnKey]` | `SpaceCannonStepPanel.test.tsx` › turn card stays in view › still scrolls when the turn becomes this seat's after the panel opened |
| `DecisionFields.module.css` `.declineRow .tile` `min-height: 40px; padding` removed | `DecisionTiles.test.tsx` › DeclineRow › keeps the decline tile compact next to the 56 px option tiles |
| `useMoreBelow.ts` `> MORE_BELOW_SLACK` → `>=` | `MoreBelow.test.tsx` › shows the cue only while more than the slack is hidden below |

The first four ran together (4 failed / 10 passed in 4 files, one failure per file, each the targeted
test). The fifth ran alone (1 failed / 2 passed).
