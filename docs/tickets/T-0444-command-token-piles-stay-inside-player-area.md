---
id: T-0444
title: Command token piles stay inside their pool and the player area at any count
status: done
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

With many command tokens (e.g. 7 tactic, 8+ fleet, 16 in reinforcements, Mahact edict tokens, PAX extra
tokens), the tokens drawn in each pool of the command sheet stay inside that pool's sector and never spill out of
the player area. The number stays readable; past what fits, the pile tightens and then shows "+n".

## Context

- User report 2026-12-12: "command tokens go outside the player area when there are many of them". Not caught by
  the window sweep (it does not open the player board with high counts).
- Command sheet: `frontend/src/domains/player/components/PlayerTab/board/CommandWing.tsx` - `PILE_MAX = 8`
  (`:28`), `Pile` (`:121-151`, overlapping row of `CommandCounter`, `+n` at `:148`), `TgPile` (`:154-164`),
  `Pool` placed by `anchorStyle` (`:59-65`, `:83-89`), pools `:235-280+` (tactic, fleet incl. edict, strategy,
  trade goods, reinforcements).
- Styles: `CommandWing.module.css` - `.wing:4`, `.mat:19`, `.pool:94`, `.pile:132`,
  `.pool[data-kind="reinf"] .pile:142`, `.token:146`, `.more:165`.
- Other places that draw command tokens in the player area - check them with the same high counts:
  `frontend/src/domains/player/components/CCPool/CCPool.tsx`,
  `PlayerCardShared/LogisticsPlate.tsx:58`, `PlayerCardShared/StoresStrip.tsx:59`,
  `UnitCard/CommandTokenCard.tsx` (+ `UnitCard.module.css:382-388`), `ReinforcementTokensGroup`.
- Tests: `PlayerTab/board/PlayerBoard.test.tsx` (fixture `:38-40`).

## Steps

1. Reproduce in the dev UI page / a PlayerBoard fixture with tactic 8, fleet 10 (+2 edict), strategy 8,
   reinforcements 16, trade goods 20, at 1280x800 and 1920x1080; note in `## Result` which views overflow.
2. `CommandWing.tsx` / `.module.css` - each pile's width is bounded by its sector: overlap step shrinks with the
   count (CSS var set from `shown`), and `PILE_MAX` per pool is lowered where the sector is too small; `+n` stays
   inside the pool; `.pool` gets `overflow: hidden`-safe bounds (no clipping of the number or label).
3. The same bound for every other view from the Context list that overflows.
4. `PlayerBoard.test.tsx` - a high-count case: each pool's group (`getByRole("group", { name: /Tactic pool/ })`
   etc.) shows the right number; `+n` present when over the pile limit.

## Done when

- No token drawn outside its pool / the player area at the counts in step 1, at both sizes; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player
npx vitest --run src/domains/player src/styles
```

## Out of scope

- Token rules and counts (backend). Map command counters.

## Progress

- Done: geometry moved to `board/commandSheetGeometry.ts` (`PILE_WIDTH`, `PILE_SIDE`, `pileLayout`);
  `CommandWing.tsx` `PileRow` draws one row with `--step`; CSS single row, `+n` badge inside the row.
- Done: `commandSheetGeometry.test.ts` + high-count case in `PlayerBoard.test.tsx`; QA green for scope;
  anti-vacuity run done. Ticket set to review.

## Result

Cause (step 1, worked out from the CSS geometry; no browser run): `.pile` wrapped at `max-width: 28cqi`
(32cqi reinf). With a 9.6cqi token at a 6.8cqi step, only 3 tokens fit in a row, so 8 tokens made 3 rows and
16 reinforcements made 6. The pool (`translate(-50%,-50%)` around its anchor) grew past the mat's top edge
(tactic) and out of the fleet, strategy and reinforcement triangles. Even a single 28cqi row left the tactic,
fleet, strategy and reinforcement sectors (tactic/strategy narrow to a corner below the pile). Trade goods
already fit. All sizes are in `cqi` of the mat, so 1280x800 and 1920x1080 overflow the same way. The fix does
not depend on viewport size.

Other views from the Context list draw **numbers, not piles**: `CCPool` (3 gauges), `StoresStrip` (`3T 4F 2S`
text), `LogisticsPlate` (passes through to `CCPool`), `CommandTokenCard` (one token + count). None overflow
with a high count, so they are unchanged.

Fix:
- `frontend/src/domains/player/components/PlayerTab/board/commandSheetGeometry.ts` (new): the mat geometry
  moved out of `CommandWing.tsx` (`SECTORS`, `ANCHOR`, `VIEW`...), plus `PILE_WIDTH` per sector (tactic 26,
  fleet 22, strategy 24, tg 28, reinf 26 cqi), `PILE_SIDE` (tactic/strategy pile above the label, where those
  triangles are wide), `POOL_ROWS` (row heights mirrored from the CSS) and `pileLayout(count, width, token)`:
  one row, step = min(maxStep, room/(shown-1)), never below `minStep` (25% of a token). The visible count is
  min(count, `PILE_MAX` 8, what fits at `minStep`), and the rest becomes `+n`. Result: tactic/strategy/reinf
  show 7 tokens, fleet 6, trade goods 8.
- `CommandWing.tsx`: `PileRow` sets `--pile-w`, `--token-w`, `--step` inline. `Pool` gets `data-pile-side`.
  The inline per-token `zIndex` is removed; each token is `isolation: isolate`, so later tokens still lie on
  top and the badge paints last.
- `CommandWing.module.css`: `.pile` is one `nowrap` row with a fixed 9cqi height. Tokens overlap by
  `calc(var(--step) - var(--token-w))`. `.more` is an absolute badge (bottom-right of the row, dark pill,
  `font-size: max(12px, 3.6cqi)`), so it stays inside the pool. `.label` and `.fleetUse` get explicit
  line-heights (mirrored in `POOL_ROWS`).
- Tests: `commandSheetGeometry.test.ts` checks, for every sector and counts 0-30, that the pile is no wider
  than `PILE_WIDTH` and that the pile row's four corners lie inside the sector's printed field (94% polygon).
  `PlayerBoard.test.tsx` has a new case for tactic 8, fleet 10 + 2 edict, strategy 8, reinf 16 and tg 20: it
  checks each group by role and name, the number of tokens drawn (7/6/7/7) and the badges `+1/+4/+1/+9/+12`.

QA (in `frontend/`):
- `npx vitest --run src/domains/player src/styles` -> 18 files, 83 tests passed.
- `npx eslint src/domains/player` -> clean (exit 0).
- `npx tsc --noEmit -p tsconfig.app.json` -> 433 errors, **all** in
  `src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` (uncommitted parallel work, out of
  scope). There are 0 errors under `src/domains/player`.

### Anti-vacuity run

1. Reverted the key hunks: `pileLayout` cap `Math.min(count, PILE_MAX, fits)` -> `fits + 99`, and
   `PILE_SIDE` tactic/strategy -> `"bottom"`.
2. `npx vitest --run src/domains/player/components/PlayerTab/board` -> 4 failed:
   `pileLayout > tightens the overlap` (`expected { shown: 8 } to match { shown: 7, more: 9 }`),
   `tactic: the pile row fits` (`tactic corner -27.6,-50.8: expected false to be true`),
   `strategy: the pile row fits` (`strategy corner 79.4,38.2: expected false to be true`),
   `PlayerBoard > keeps a high token count...` (`expected 8 to be 7`).
3. Restored both hunks -> the same folder is green, 29/29.

Skipped / for the orchestrator:
- Visual check at 1280x800 and 1920x1080 was not run (no Playwright, as instructed). The geometry test covers
  containment from the CSS row heights. The pixel check is left to the T-0294 window-sweep re-run. That sweep
  should open the player board with the high-count fixture.
- Fleet pile draws only the player's own `fleetCC` tokens. Edict tokens are counted in the number (`12*`) but
  not drawn, which is unchanged behaviour.
- The labels `.pool[data-kind="reinf"] .label` (2.7cqi) and `.fleetUse` (3.4cqi) can fall under 12 px on a
  small mat. This was there before and is not flagged by the `minFontSize` guard (cqi units). Left as is; a
  follow-up should decide whether to floor them. (Floored in Attempt 2.)

### Attempt 2

This attempt answers the reviewer's CHANGES_REQUESTED. Status stays `review`.

1. **Row sizes come from the CSS (SHOULD_FIX).** `POOL_ROWS` is removed from `commandSheetGeometry.ts`.
   `commandSheetGeometry.test.ts` now reads `CommandWing.module.css` with `readFileSync`, the same way
   `src/styles/minFontSize.test.ts` does. It takes the values from the rules `.pool` (gap), `.label`,
   `.pool[data-kind="reinf"] .label`, `.value`, `.pile` and `.fleetUse` (font-size x line-height, or
   height). It understands `<n>cqi` and the floored `max(<px>px, <n>cqi)`. Any other value form makes the test
   throw, so it cannot silently pass. The CSS now has a comment pointing at the test.
   - **Token size:** `PileToken` gains `aspect`, the height as a share of the width (command and fleet PNGs
     are 85x75, `tg.png` 55x55). The box checked against the sector is now the real token, width x aspect,
     centred in the row, joined with the row box that holds the `+n` badge. A token taller than its row
     now fails the test.
   - **Mat widths:** the check runs at 260, 380 and 720 px, because the 12 px floors make rows taller (in
     cqi) on a narrow mat. It covers every sector and counts 0 to 30.
2. **`+n` says what it counts (NIT).** A cut pile is now `role="img"`, and its accessible name is also the
   badge's `title`, e.g. `+4 more of your fleet tokens (6 of 10 drawn)`. So the fleet pool's `12*` (with
   Edict) is not read as 6 + 4. Other piles say "your command tokens", "your command tokens in
   reinforcements" or "your trade goods". A whole pile keeps `aria-hidden`, because it would only repeat the
   pool's own name. `PlayerBoard.test.tsx` checks this by role and name, plus the `title`, and checks that a
   3-token pile has no such image.
3. **Font floors (NIT).** `.pool[data-kind="reinf"] .label` is now `max(12px, 2.7cqi)` and `.fleetUse` is
   `max(12px, 3.4cqi)`. The geometry test still passes with these floors at 260 px.

Files: `board/commandSheetGeometry.ts`, `board/commandSheetGeometry.test.ts`, `board/CommandWing.tsx`,
`board/CommandWing.module.css`, `board/PlayerBoard.test.tsx` (all under
`frontend/src/domains/player/components/PlayerTab/`).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> 0 errors. The parallel `describeActivity.tsx` breakage from
  Attempt 1 has since been fixed.
- `npx eslint src/domains/player` -> clean.
- `npx vitest --run src/domains/player src/styles` -> 18 files, 84 tests passed.

#### Anti-vacuity (Attempt 2)

Each change below was made on its own against
`npx vitest --run .../board/commandSheetGeometry.test.ts` and then restored:
- CSS `.label` `font-size: 4.2cqi` -> `9cqi`: 3 failed.
- CSS `.pile` `height: 9cqi` -> `14cqi`: 6 failed. These were `reads the pool's row sizes from the
  stylesheet` (`expected {...} to deeply equal {...}`), `tactic x0 @260px corner 0.0,-85.6: expected false`,
  `fleet x3 @260px corner 77.3,-38.8`, `strategy x4 @260px corner 79.4,33.1` and
  `tg x6 @260px corner -51.7,81.6`.
- CSS `.pool[data-kind="reinf"] .label` floor `12px` -> `20px`: 2 failed.
- TS `COMMAND_TOKEN.aspect` `75/85` -> `1.6` (token taller than its row): 4 failed (tactic, fleet, strategy,
  reinf, e.g. `reinf x0 @260px corner -52.0,1.6: expected false`).

After restoring all of them, the folder passes 30/30. The CSS file is byte-identical apart from my edits: no
BOM, CRLF kept.

Still open: the visual check at 1280x800 and 1920x1080 is left to the T-0294 re-run (no Playwright). The 260
px lower bound for the mat is my assumption for a narrow single-column board.
