---
id: T-0489
title: Colour names instead of colour ids, Leadership gain capped, no contradictory movement hint
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

Politics seat tags and Trade player chips show "Light gray" / "Green" (or nothing), never "LGY" / "GRN" (PT-12).
The Leadership headline says how many tokens the player really gains, capped by their reinforcements (PT-20).
After the fleet has moved, the tactical panel no longer also says "No ships can reach this system" (PT-17).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-12 (`pax-3p/000260.png`), PT-20 (`pax-6p/000418.png`),
  PT-17 (`pax-6p/000085.png`).
- PT-12: `frontend/src/domains/strategy/cards/Politics.tsx:116-122` (tag chain ends in `p.color`; CSS
  `StrategyPrompt.module.css:411` uppercases it); `frontend/src/domains/strategy/PlayerChip.tsx:24` (name fallback)
  and `:59` (`<small>{player.color}</small>`). Existing label helper `frontend/src/domains/setup/playerColors.ts:97-100`
  `colorLabel(alias)` (exact alias match) and `frontend/src/entities/lookup/colors.ts:23` `findColorData` (case
  sensitive). Normalise case before lookup; if the chip already shows the faction/player name, drop the colour
  caption instead of renaming it.
- PT-20: `frontend/src/domains/strategy/cards/Leadership.tsx:92-93` prints uncapped `baseGain`; the cap is already
  computed at `:26,31` (`gain = Math.min(baseGain + bought, reinforcements)`) and disclosed at `:123-125`.
  Rule: `docs/rules/R30.md:128-131` (30.7, VERIFIED: tokens are gained only up to the number in reinforcements).
- PT-17: `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts:88-93` ("Your fleet has
  arrived" when `tacticalMoved`), `frontend/src/domains/game-shell/components/MovementStepPanel.tsx:165-173`
  (independent "No ships can reach this system" when `sources.length === 0`, `:105`). Hide the no-sources line once
  the fleet has moved (`gameState.tacticalMoved === true`).
- Tests: `frontend/src/domains/strategy/cards/Politics.test.tsx`; no Leadership/PlayerChip/MovementStepPanel test
  yet.

## Steps

1. `frontend/src/domains/strategy/cards/Politics.tsx`, `frontend/src/domains/strategy/PlayerChip.tsx` - colour id ->
   display name through one shared helper (extend `colorLabel` to be case-insensitive, or wrap `findColorData`).
2. `frontend/src/domains/strategy/cards/Leadership.tsx` - headline uses the capped gain; when the cap bites, say
   "up to N (limited by your reinforcements)".
3. `frontend/src/domains/game-shell/components/MovementStepPanel.tsx` - no "No ships can reach" line after the move.
4. Tests: `Politics.test.tsx` (seat tag shows a name, not "LGY"); `+frontend/src/domains/strategy/cards/Leadership.test.tsx`
   (reinforcements 1, base gain 3 -> headline says 1); `+frontend/src/domains/game-shell/components/MovementStepPanel.test.tsx`
   (moved + no sources -> no "No ships can reach").

## Done when

- No raw colour id visible in Politics/Trade; the Leadership headline never promises more than reinforcements;
  the two movement lines never show together.
- Tests of step 4 green; `### Anti-vacuity`: the Leadership test fails with step 2 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy src/domains/setup src/entities/lookup src/domains/game-shell/components
npx vitest --run src/domains/strategy src/domains/setup src/domains/game-shell/components
```

## Out of scope

- Seat-name truncation in Politics (`StrategyPrompt.module.css`, T-0497); backend; other strategy cards.
