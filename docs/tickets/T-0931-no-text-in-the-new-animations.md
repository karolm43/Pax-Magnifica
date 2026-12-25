---
id: T-0931
title: No text in the animations drawn in T-0148
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

The animations of T-0148 tell what happens by the picture alone. No word, number or caption is drawn in them.

## Context

- The user (2026-12-25, after the merge of T-0148): "uwaga dla astry niech nie daje tekstu w animacjach". Everything else of T-0148 was accepted and stays as it is. It is a rule for every later animation too.
- The full artistic freedom of T-0148 goes on; this is the one limit the user has set.
- Text that is drawn today:
  - `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx`: `:1421-1422` (AVERNUS, Planet arrives), `:1461-1462` (planet name, Terraformed, +1 res, +1 inf), `:1849` (Custodia Vigilia, Gained exhausted), `:1872` (2 tokens returned, Turn ends), `:1917` (Eidolon Maximum);
  - `frontend/src/domains/map/components/layers/MahactFxMarks.tsx`: `:100` (count of a stack), `:128` (NO RETREAT and its plate);
  - `frontend/src/domains/game-shell/components/KeyMoments/CardSignature.tsx:111`: title and caption under every card signature.
- What happened is still told in words outside the animation: the notice and Activity.
- The words printed on a real card (`PromissoryNote` for the two pacts) belong to the card and stay.

## Steps

1. Take the drawn text out of the places above and look for others in the diff of T-0148 (merge `2ee8246f`). Where the picture then says too little, let the picture say it: colour of the player, faction symbol, the trade goods, votes or tokens themselves. That is your choice.
2. The name for screen readers (`role="status"`, `aria-label`) stays, it is not visible.
3. The Silver Flame and Shard of the Throne: gain and loss, 10 and any other roll can still be told apart without words, also with reduced motion.
4. `docs/rules/R64.md` 64.4 and 64.5 and `docs/ANIMATIONS_LORE.md`: rows that promise a name, a caption or a seal with words say what is drawn now.
5. Tests that look for the visible text look for the accessible name or the drawn element; a guard test: the drawings of these signatures contain no `<text>` element and `CardSignature` renders no visible words of its own.
6. `/dev/fx` keeps its labels outside the stage.

## Done when

- No animation of T-0148 draws a word or a number, on the map, in the battle or on a card.
- Every one of them still shows what happened, and the user accepts it at `/dev/fx`.
- `## Result` has `### Anti-vacuity` for the guard.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments
npx vitest --run src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments src/domains/battle src/pages/DevFxPage.test.tsx src/styles
```

## Out of scope

- The captions of older scenes (heroes, Stellar Converter, wormhole tokens), which were accepted before.
- Timing, motion and look of what is not text.
