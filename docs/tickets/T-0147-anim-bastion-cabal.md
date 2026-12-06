---
id: T-0147
title: Animations - Galvanize, Proxima Targeting VI, Vortex, Al'raith Ix Ianovar
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

These faction components get an animation that plays where and when the effect happens: Galvanize (Bastion ability: galvanized units look different in battle, own effect from the lore), Proxima Targeting VI (`proxima`: Harrow-style bombardment shots at your own ground forces; galvanized units cancel hits), Vortex (`vtx`, P1: start from the `Now` idea in the plan), Al'raith Ix Ianovar (`cabalbt`: its own Fracture entry, not the generic one).

## Context

- The user's "how" per item: `docs/ANIMATIONS_PLAN.md` "Next block - `new`" table and each item's line in the
  faction sections. P1 = the designer proposes the look under the drawing rules at the top of the plan.
- Engine facts: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md` "New" table. Depends on T-0139 (Galvanize, Proxima notes), T-0140 (Al'raith check):
  start only when that ticket is `review` or `done`; use the note fields it added.
- Where signature animations live: `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts`
  (`SIGNATURE_FX`) + `SignatureMarks.tsx`, battle variants through `BattleSignatureFx.tsx`; every new entry needs a
  row in `docs/rules/R64.md` 64.5 (guard `tests/test_signature_fx_guard.py`) - put the row text in `## Result`,
  the scribe pastes it. Watch everything at `/dev/fx`.
- Card texts from `assets/`, colours from `assets/factions/<faction>.png`, real unit sprites in the player colour;
  strength follows the card's effect. Dice are physical d10s (`useDiceStage`); never invent dice animations.

## Steps

1. One recipe per item in the existing fx grammar; reuse `PromissoryNote`, unit sprites and map layers.
2. Tests (vitest): each recipe fires on its note/fact and not otherwise; reduced motion handled.
3. Stills into `frontend/test-results/T-0147/`, one or two per item.

## Done when

- Each item plays on the right place on the stills; QA green; `## Result` holds the R64 64.5 /
  `ANIMATIONS_LORE.md` row text per item.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles
npm run build
```

## Out of scope

- `src/` (backend: missing facts go back to the builder ticket named above), sprite sheets, other items.
