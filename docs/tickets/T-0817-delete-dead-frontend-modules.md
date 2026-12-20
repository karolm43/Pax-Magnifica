---
id: T-0817
title: Delete five frontend modules nothing imports
status: done
owner: builder
scope: frontend
created: 2026-12-20
---

## Goal

No visible change. Five component folders that no screen uses are removed. The second `RelicDeckCardBack`
goes with them, so one game object keeps one component (`AGENTS.md`, Frontend conventions).

## Context

- Source: ponytail audit 2026-12-20, finding 5 (knip, plus a second grep over `frontend/src`, `*.test.tsx`,
  `frontend/e2e`, `frontend/trailer` and the config files). No file imports these folders or their `index.ts`:
  - `frontend/src/domains/objectives/components/ObjectiveSeatMatrix/` (222 lines)
  - `frontend/src/shared/ui/Shimmer/` (50 lines)
  - `frontend/src/domains/cards/components/ExplorationCardBack/` (35 lines)
  - `frontend/src/domains/cards/components/RelicDeckCardBack/` (22 lines). The live `RelicDeckCardBack` that
    `CardPool` uses is the export in `frontend/src/domains/cards/components/PoolDeckCardBack/PoolDeckCardBack.tsx:110`;
    keep that one.
  - `frontend/src/domains/cards/components/SecretDeckCardBack/` (22 lines)
- Re-check before deleting: `git grep -n "<Name>" -- frontend` (the only hits must be inside the folder; for
  `RelicDeckCardBack` the `PoolDeckCardBack.tsx` export and its users are expected and stay).

### Scope extended (Attempt 2, user decision 2026-12-20)

After review the orchestrator extended the scope to finish the half-deleted chain. The user first paused the
window deletion (deck-content preview wanted), then decided 2026-12-20: delete the old windows after all
(option A) — their discard view and deck preview already live in `DeckInspector` (discard via `PileSlot`,
deck contents behind Settings → Testing → Look inside decks, `useBrowseDecks`). In scope for Attempt 2:
`ExplorationCardDetailsModal.tsx`, `RelicDeckDetailsCard.tsx`, `SecretDeckDetailsCard.tsx`,
`components/SecretModal/`, `model/secretObjectiveProcessor.ts`, `model/cardDataProcessor.ts`, plus
`getGradientClasses` in `shared/ui/gradientClasses.ts` and `styles/gradients.css:14-125` (keep `:root`
`--gd-*` and `ColorKey`). `DeckInspector`, `PoolDeckCardBack`, `CardPoolBrowser`, `CardPool`,
`CardDetailsModal` stay untouched.

## Steps

1. Re-run the grep per folder; delete the folder when only self-references remain.
2. Remove any barrel line elsewhere that re-exports a deleted folder (expected: none).

## Done when

- The five folders are gone (or listed in `## Result` as kept with the hit that kept them).
- Type check, lint and unit tests are green; the build succeeds.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/cards src/domains/objectives src/shared/ui
npx vitest --run src/domains/cards src/domains/objectives src/shared/ui
npm run build
```

## Out of scope

- The ~440 unused exports knip also reports (separate cleanup, not ticketed).
- `PoolDeckCardBack.tsx` and any styling change.

## Result

Deleted all five folders; no barrel line elsewhere re-exported them (checked `cards/components/index.ts`, `objectives/components/index.ts`, `shared/ui/index.ts` — none exist). Importer check with `rg` over all of `frontend` (src, e2e, trailer, config; excluding node_modules/dist):

- `frontend/src/domains/objectives/components/ObjectiveSeatMatrix/` — only self-hits (`ObjectiveSeatMatrix.tsx`, `index.ts`). Deleted.
- `frontend/src/shared/ui/Shimmer/` — only self-hits (`Shimmer.tsx`, `index.ts`); other `Shimmer` hits are CSS animation names (`exoShimmer`, `shieldShimmer`, etc.) and lore prose. Deleted.
- `frontend/src/domains/cards/components/ExplorationCardBack/` — only self-hits. Deleted.
- `frontend/src/domains/cards/components/RelicDeckCardBack/` — only self-hits; the live `RelicDeckCardBack` in `PoolDeckCardBack/PoolDeckCardBack.tsx:110`, its index re-export and `CardPool.tsx` usage are the kept component. Deleted the folder only.
- `frontend/src/domains/cards/components/SecretDeckCardBack/` — only self-hits. Deleted.

Changed files: deleted the 12 files in the five folders; ticket frontmatter/Result only. No other files touched; not staged/committed.

### QA (in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` — pass (No errors found).
- `npx eslint src` — pass (0 problems; via `node_modules/.bin/eslint.cmd src`, because `npx eslint` hit an npm exec resolution error on this machine — same repo eslint 9.32.0 binary run directly). Targeted `eslint src/domains/cards src/domains/objectives src/shared/ui` also pass.
- `npx vitest --run` — 3912 pass, 1 fail: `src/domains/dice/TableRoll.layout.test.ts` (T-0520/T-0740). Pre-existing and unrelated: it expects `.cardZone`/`.actionZone` `right:` in `TurnControls.module.css`, which T-0740 moved to `styles/windowSlots.css`; none of those files are in this ticket or touched.
- `npx vitest --run src/domains/cards src/domains/objectives src/shared/ui` — 29 files / 221 tests pass.
- `npm run build` — pass (`✓ built in 2m 12s`; only chunk-size warnings).

Skipped: e2e (per instructions).

### Anti-vacuity

Pure deletion of unimported modules, no new behaviour and no new test; existing tests, type check and build are the proof of absence.

### Attempt 2

User decision 2026-12-20 (option A): delete the old details windows. Re-grepped `frontend` (excluding node_modules, dist, e2e/visual) before deleting: `ExplorationCardDetailsModal`, `RelicDeckDetailsCard`, `SecretDeckDetailsCard`, `SecretModal`, `secretObjectiveProcessor`, `cardDataProcessor` were referenced only inside this six-file chain (no test or live screen imports them; `DeckInspector` imports only `cardPoolBrowser`/`deckPiles`). `getGradientClasses` had no importers; only `import type { ColorKey }` remains in `StrategyCard.tsx`. No `.gradient-*` / `.shimmer-container` class users outside `gradientClasses.ts` and `gradients.css`; all `--gd-*` vars are still used broadly and kept.

Changed files:
- Deleted `frontend/src/domains/cards/components/ExplorationCardDetailsModal.tsx`
- Deleted `frontend/src/domains/cards/components/RelicDeckDetailsCard.tsx`
- Deleted `frontend/src/domains/cards/components/SecretDeckDetailsCard.tsx`
- Deleted `frontend/src/domains/cards/components/SecretModal/SecretModal.tsx` (folder removed)
- Deleted `frontend/src/domains/cards/model/secretObjectiveProcessor.ts`
- Deleted `frontend/src/domains/cards/model/cardDataProcessor.ts`
- `frontend/src/shared/ui/gradientClasses.ts` — removed `getGradientClasses`, kept `ColorKey`
- `frontend/src/styles/gradients.css` — removed lines 14-125 (utilities/classes), kept `:root --gd-*`
- Ticket only otherwise. No tests deleted (none imported the removed files).

Not touched: `DeckInspector`, `PoolDeckCardBack`, `CardPoolBrowser`, `CardPool`, `CardDetailsModal`,
`TableRoll.layout.test.ts` (T-0820), `agenda/*` (T-0819), `e2e/visual`, `package.json`.

#### QA (in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` — pass (No errors found).
- `node_modules/.bin/eslint.cmd src` — pass (0 problems).
- `npx vitest --run src/domains/cards src/domains/game-shell src/shared src/domains/library` — 157 files / 1163 tests pass.
- `npm run build` — pass (`✓ built in 5m 37s`; only chunk-size warnings).

#### Anti-vacuity

Pure deletions and CSS/function cleanup with no behaviour change and no new test; type check, lint, the
scoped test suite and build are the proof of absence.
