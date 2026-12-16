---
id: T-0567
title: Battle window - header below the banner, battle summary reachable, readable withdrawal caption, assign-hits rows not cut
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

A held-play banner covers the combat header title. In round 2 the battle summary sits below the fold and the
"Fleet withdrew" caption is unreadable over the planet art. In Assign hits at 1366 the defender roll rows are cut at
the card bottom and the "Assign hits" button label wraps. After this ticket the battle header always sits under the
banner slot, the summary is reachable with a visible cue, captions have a backing, and the assign-hits card fits.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: AG-17 (`:109`), AG-18 (`:110`, `battle/BattleFleet.tsx:730,1023`),
  AG-27 (`:119`); pattern 1.
- `frontend/src/domains/battle/BattleOverlay.tsx:506` (`<FullscreenWindow ...>` without `layout`),
  `BattleOverlay.module.css` (large file - change only the rules you need), `BattleFleet.tsx`,
  `BattleCenter.tsx:34,236` (already uses `MoreBelowCue`).
- Shared shell: `frontend/src/ds/FullscreenWindow.tsx:19-26`. The battle stage is a full-bleed scene; moving it onto
  `layout="scene"` is optional - the requirement is the same clearance (`--map-viewport-top`, `--banner-slot-h`) and
  one visible scroll cue.
- T-0521: the battle return pill lives in `PillTray` - keep it. T-0561 added the withdrawal wording - text unchanged.
- Every roll is a physical d10 on the 3D stage (AGENTS.md) - do not touch dice.
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `BattleOverlay.tsx` / `.module.css` - header and stage start below `max(--map-viewport-top, --banner-slot-h)`.
2. `BattleFleet.tsx` (+ CSS) - withdrawal / fleet captions on a scrim with design-system text contrast; summary block
   reachable with the existing `MoreBelowCue`.
3. Assign-hits card at 1366 - roll rows fit or scroll inside the card with a cue; the button label on one line.
4. Tests in `frontend/src/domains/battle/` - caption scrim class, cue rendered when the summary overflows.
5. Visual check: `AUDIT_ONLY=activeCombat,COMBAT_ASSIGN_HITS npm run e2e:windows` at 1366 and 1920, including a held
   play over combat; shots in `## Result`.

## Done when

- AG-17, AG-18, AG-27 gone on the shots; no `no-clipped-button` on combat keys.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- Dice stage, battle lore texts, combat rules, the banner component (T-0563), hidden-under-production (T-0569).
