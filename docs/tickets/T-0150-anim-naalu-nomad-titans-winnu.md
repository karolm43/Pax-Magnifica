---
id: T-0150
title: Animations - Telepathic, Memoria I, Terraform, Blood Ties
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

These faction components get an animation that plays where and when the effect happens: Telepathic (Naalu ability, P1), Memoria I (Nomad flagship, P1), Terraform (Titans note, P1), Blood Ties (Winnu ability, P1; the Custodians moment already exists - do not duplicate it).

## Context

- The user's "how" per item: `docs/ANIMATIONS_PLAN.md` "Next block - `new`" table and each item's line in the
  faction sections. P1 = the designer proposes the look under the drawing rules at the top of the plan.
- Engine facts: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md` "New" table. Depends on T-0140 (Terraform note; checks for Telepathic, Memoria I, Blood Ties):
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
3. Stills into `frontend/test-results/T-0150/`, one or two per item.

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

## Result

Not built. Merged into T-0148, which now holds every parked animation (queue clean-up, user decision 2026-12-23).
