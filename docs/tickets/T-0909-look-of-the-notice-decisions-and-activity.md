---
id: T-0909
title: The notice, the Decisions panel and Activity in one calm, readable look
status: open
owner: designer
scope: frontend
created: 2026-12-24
---

## Goal

You see at a glance what just happened and what the game asks you. The notice, the Decisions panel and Activity look like parts of one game screen and nothing in them shouts.

## Context

- Spec: `docs/plans/notices-and-decisions.md`. T-0908 made it work with plain styles; this ticket owns the whole look of the three together.
- After T-0926 the short Activity (`frontend/src/domains/game-shell/components/GameScreen/Log.tsx`) shows, under each headline, what was found or used; its look is part of this ticket.
- Problems the user named: too many different pop-ups, the battle pushed down by a reaction, Activity hard to read.
- Constraints: `docs/UI_DECISIONS.md` (c), (e), (f), (g), (i), (j), `frontend/src/ds/STYLE.md`, 12 px floor, layers only from `frontend/src/styles/zIndexVariables.css`, gold only for the next
  step, no icons or arrows in place of words, desktop only.
- Hard rules of the spec: the notice reserves no space and never looks like something to answer; the relic keeps its own scene; an open timed reaction is never covered; what happened, the
  card, the other cards and "If you pass" are readable without hovering; the full card text is on hover.
- Places to check: map, battle (panel docked in the centre column), invasion, agenda, technology, strategy pick, the relic scene above an open reaction.
- States to check: one card, several cards, a waiting card, Keep or Take back, nothing to play, Sabotage with a trade offer waiting, a refused action, five quick notices, long names.
- Files: `frontend/src/domains/game-shell/components/{Notifications,ActivityPanel}/**`, `frontend/src/domains/offers/{AbilityPrompts.module.css,DecisionColumn.tsx,ReactionDecision*}`,
  `frontend/src/shared/ui/DecisionFrame/**`, `frontend/e2e/**` selectors.

## Steps

1. Look at the places and states above once in the running game, without saved shots.
2. The look of the notice, the Decisions panel and the Activity lines with their descriptions, as one piece. Behaviour and requests stay as T-0908 left them.
3. The user judges the running game; corrections go under `### Round 2` before tests and reviews.
4. Tests and e2e selectors that the new markup changes; one final set of shots (`docs/tickets/README.md`, `### Screenshots`).
5. `frontend/src/ds/STYLE.md` and `docs/UI_DECISIONS.md`: what was decided.

## Done when

- The user accepts it in the running game.
- Nothing jumps when a reaction opens, a card is skipped, a notice comes or goes, or time runs.
- The notice covers no button the player needs, in any of the places above.
- In a battle at 1920x1080 the open card, Pass and Play are visible without scrolling.
- Another player's move can be read in Activity in one look: who, what, result.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/domains/offers src/shared/ui/DecisionFrame
npx vitest --run src/domains/game-shell src/domains/offers src/shared/ui/DecisionFrame src/styles
npm run build
npm run e2e -- window-slots.e2e.ts
```

## Out of scope

- Which events give a notice, order of decisions, texts of the rules.
- The scenes of the relic, hero, breakthrough, Fracture and Custodians; battle graphics and flight (T-0904).
