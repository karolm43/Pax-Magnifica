---
id: T-0489
title: Colour names instead of colour ids, Leadership gain capped, no contradictory movement hint
status: done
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

## Result

Done (frontend only, no backend QA).

Changed files:

- `frontend/src/entities/lookup/colors.ts` - `findColorData` is now case-insensitive (map keys
  and lookup lowercased), so "LGY"/"GRN" resolve like "lgy"/"grn".
- `frontend/src/domains/setup/playerColors.ts` - `colorLabel` resolves via `findColorData`
  (any alias/name spelling, any case) and `labelOf` spaces camelCase ("LightGray" ->
  "Light Gray"); unknown colours still return the raw alias.
- `frontend/src/domains/strategy/cards/Politics.tsx` - seat tag fallback is
  `colorLabel(p.color)` instead of the raw `p.color`.
- `frontend/src/domains/strategy/PlayerChip.tsx` - `playerName` fallback is now
  `colorLabel(p.color)`; the `<small>{player.color}</small>` caption is dropped (the chip
  already shows the player/faction name, or the colour display name as the fallback).
- `frontend/src/domains/strategy/cards/Leadership.tsx` - headline uses the capped base gain
  `Math.min(baseGain, reinforcements)`; when the cap bites it reads "You gain up to N command
  token(s) (limited by your reinforcements)". Uncapped headline unchanged; the spend summary
  (total gain incl. bought tokens) is untouched.
- `frontend/src/domains/game-shell/components/MovementStepPanel.tsx` - the move hint is hidden
  when `gameState.tacticalMoved === true` and there are no sources, so "No ships can reach this
  system" never appears next to "Your fleet has arrived".
- Tests: `Politics.test.tsx` (existing expectation now "Red"; new LGY seat-tag test),
  `+PlayerChip.test.tsx` (named chip drops caption/raw id, nameless falls back to "Green",
  `colorLabel` case-insensitive), `+cards/Leadership.test.tsx` (reinforcements 1 / base 3 ->
  "up to 1 ... (limited by your reinforcements)"; uncapped case unchanged),
  `+MovementStepPanel.test.tsx` (moved + no sources -> no line; not moved -> line shows).

QA (inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint <my changed files>` - exit 0. The ticket's directory-wide eslint command exits 1
  on one pre-existing error in another builder's in-progress file
  (`StrategyPrimaryStepModal.test.tsx:91` `@typescript-eslint/require-await`, modified in the
  shared tree by a parallel ticket; not touched here).
- `npx vitest --run <my 4 test files>` - 4 files / 10 tests green (re-run after the
  anti-vacuity restores).
- `npx vitest --run src/domains/strategy src/domains/setup src/domains/game-shell/components`
  (ticket command) - 111/112 files, 712/714 tests pass; the 2 failures are in the parallel
  builder's untracked `cards/Imperial.test.tsx` (T-0488), not in this ticket's files.

### Anti-vacuity

Each production change was temporarily reverted by editing only my own file, the new test run
red, then restored and re-run green:

- Leadership: with the capped-headline branch disabled (`false && cappedBaseGain < baseGain`),
  `Leadership.test.tsx` failed: `expected '…You gain 3 command tokens…' to
  contain 'up to 1 command token'` at `Leadership.test.tsx:45` (received text still promised
  "You gain 3 command tokens"). Restored -> green.
- Politics: with the tag fallback back to `p.color`, `Politics.test.tsx:63`
  (`getByRole("button", { name: "Aurelia - Light Gray" })`) failed to find the seat. Restored -> green.
- MovementStepPanel: with the `tacticalMoved` guard removed, `MovementStepPanel.test.tsx`
  failed: `expected <span></span> to be null` (the "No ships can reach" line was present).
  Restored -> green.
- PlayerChip: with `playerName` fallback back to `p.color`, `PlayerChip.test.tsx` failed:
  `Unable to find an element with the text: Green`. Restored -> green.

Open questions: none. Note for review: `colorLabel` keeps returning the raw alias for a truly
unknown colour (pre-existing contract), and `PLAYER_COLOR_OPTIONS` labels now also read
"Light Gray" (same `labelOf`).
