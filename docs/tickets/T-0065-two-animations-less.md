---
id: T-0065
title: Two animations without a feel of their faction go
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

Miniaturization (Ral Nel) and Galvanize (Last Bastion) no longer play an animation; the piece or token simply appears. Both factions keep their hero and better moments.

## Context

- The user, 2026-12-04: every faction has its own feel, "but not for everything, only for the signature, the coolest things, and the hero". See `docs/tickets/T-0043-faction-animation-review.md`.
- `moment:miniaturize` (`RALNEL_BOARD_FX`, `MiniaturizeMark`) and `moment:galvanize` (`GALVANIZE`, `GalvanizeMark`) in `KeyMoments/heroBoardFx.ts`, `KeyMoments/keyMoments.ts` and
  `map/components/layers/*FxMarks.tsx`. How three others were removed: T-0054, step 6.
- The lines in the Activity feed stay.

## Steps

1. Remove recipe, moment, mark, defs, CSS, `/dev/fx` entry, sounds used by nobody else, tests and the rows in `docs/rules/R64.md`; `docs/ANIMATIONS_LORE.md`: last cell "Removed in T-0065.".
2. Nothing waits for a moment that no longer exists: the queue goes on, and the token or structure is visible at once, not only after the former length of the animation.
3. Tests: the facts still make their feed line and no board moment.

## Done when

- `grep -i "miniaturize\|galvanize"` in `frontend/src` finds only card data, the feed and units or tokens; the tests are green.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers
npx vitest --run src/pages src/domains/game-shell src/domains/map src/shared/ui
```

## Out of scope

- Other animations, the engine, `domains/tutorial`, `domains/agenda`, `domains/battle`.

## Result

Status: `review`. Both animations are gone end to end: recipe, keyed moment, mark, defs, CSS,
`/dev/fx` entry, tests. The feed facts (`galvanized`, `structures_landed`) keep their lines in
`describeActivity`; nothing in `KeyMomentStage` waits for them any more, so the queue goes on and
the token (UnitStack `GalvanizeBadge`) / structure (board data) is there from the first render.

### Changed files

- `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts` — removed the `galvanize`
  KeyMoment; `RalNelFx` is `"survival" | "dispatch"`; `bastionMoments` keeps only The Icon,
  `ralnelMoments` keeps Survival Instinct and Last Dispatch.
- `frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts` — removed
  `GALVANIZE_BOARD_FX`, `RALNEL_BOARD_FX.miniaturize`, `FxMark` `"galvanize"` / `"miniaturize"`.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx` — dropped the
  recipe branches, `boardOnly` entry, playFx branch, switch case, `DURATION.galvanize`; the
  Bastion caption is now `IconCaption` (icon only) and `resolveUnitName` is no longer imported.
- `frontend/src/domains/map/components/layers/BastionFxMarks.tsx` — removed `GalvanizeMark`,
  `ARCS`, `boltPath` and the unused `assetUrl` import.
- `frontend/src/domains/map/components/layers/RalNelFxMarks.tsx` — removed `MiniaturizeMark` and
  `GRID`.
- `frontend/src/domains/map/components/layers/HeroBoardFxLayer.tsx` — no render branch and no
  defs entry for either mark.
- `frontend/src/domains/map/components/layers/HeroFxMarks.tsx` — the two `Exclude<FxMark, …>`
  lists no longer name the removed marks.
- `frontend/src/domains/map/components/layers/BastionFx.module.css`,
  `RalNelFx.module.css` — the Galvanize / Miniaturization blocks and header lines are gone.
- `frontend/src/pages/DevFxPage.catalog.ts` — no `galvanize` entry; the Ral Nel entries come from
  the two remaining recipes.
- Tests: `KeyMoments/bastionFx.test.ts` (the `galvanized` fact gives `[]`, The Icon unchanged),
  `KeyMoments/ralnelFx.test.ts` (`structures_landed` gives no moment, Survival/Last Dispatch
  unchanged), `layers/BastionFxMarks.test.tsx`, `layers/RalNelFxMarks.test.tsx` (mark tests of
  the removed drawings dropped, the rest kept).
- Docs: `docs/ANIMATIONS_LORE.md` — the last cell of the `moment:galvanize` and
  `moment:miniaturize` rows reads "Removed in T-0065.".

### QA

```
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py
  70 passed, exit 0
cd frontend
npx tsc --noEmit -p tsconfig.app.json
  TypeScript: No errors found, exit 0
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers
  No issues found, exit 0
npx vitest --run src/pages src/domains/game-shell src/domains/map src/shared/ui
  94 files / 591 tests passed, exit 0
```

`grep -i "miniaturize\|galvanize"` over `frontend/src` now finds only the galvanized-unit rules
and feed (`entities/units/galvanized.ts`, movement, battle, `UnitStack`, `describeActivity`,
data), plus "galvanized unit/token" comments. No recipe, mark, defs or moment key.

### Notes / open questions

- `docs/rules/R64.md` had no rows for these two moments (section 64.4 lists heroes only; grep for
  `galvanize` / `miniatur` in the file returns nothing), so nothing was removed there. The file is
  modified in the working tree by another ticket; this builder did not touch it.
- No sound was removed: every sample of both recipes (`laser`, `armorHit`, `sustain`,
  `mechPowerDown`, `diceClack`, `podLand`) is used by other effects.
- One early `tsc` run reported unused variables in `src/domains/presence/PlayerHands.test.tsx`
  (another ticket's uncommitted file, out of scope). It was gone on the next run; the final run is
  clean.
- `docs/ANIMATIONS_LORE.md` still states "87 ids" and the old counts in its header, as it also did
  after T-0054 removed three; the ticket asked only for the last cell, so the counts were left.

