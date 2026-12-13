---
id: T-0479
title: "Your saga" card on the home screen
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

Under the Transmission hero, the home screen shows your last game as the cover of a chronicle:
- Your faction portrait as a tall plate.
- The chapter title in our display font, e.g. "Round 4 - The Fall of the Barony", with the opener line
  under it.
- A standings strip: faction icons with VP against the target.
- Three key moments as small illustrated beats, using leader or portrait art like the KeyMoments stage.
- A big "Continue the saga" button.

With no saved games, the same card becomes an invitation: "Your saga has not begun", plus Play and Training
game buttons.

## Context

- Data: `frontend/src/pages/home/useLastSaga.ts` (T-0478). Do not fetch on your own.
- Style and art to reuse: `ChronicleBook` look (`frontend/src/domains/chronicle/ChronicleBook.tsx:266-283`),
  `KeyMomentStage` art (`frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx:196`),
  `FactionPortraitLayer` / `portraitCandidates` (`frontend/src/domains/setup/FactionBackdrop.tsx:35-62`),
  `CircularFactionIcon`. It replaces the old "Recent games" panel (`frontend/src/pages/MainMenu.tsx:104-148`).
  Keep a small "All saves" link to the existing `LoadGameModal`.
- Reference rule: `docs/tickets/ref/TIONLINE_REFERENCE.md` "Lead with our strengths". This card has no
  tionline counterpart. It is ours.
- 12 px floor, z-layers, reduced motion as in T-0472. Depends on T-0478 and T-0472 (same `MainMenu.tsx`).

## Steps

1. `+frontend/src/pages/home/SagaCard.tsx` + `+SagaCard.module.css` — both states (saga / invitation).
2. `frontend/src/pages/MainMenu.tsx` / `MainMenu.module.css` — place the card under the hero and remove the
   old recent-games panel (its "All saves" entry point stays).
3. `+frontend/src/pages/home/SagaCard.test.tsx` — by role: saga state shows the chapter heading, the standings
   list and the "Continue the saga" button (which calls `load`); the null state shows the invitation buttons.
   `frontend/src/pages/MainMenu.test.tsx` stays green.

## Done when

- The home shows your last game as a chronicle cover with portrait, standings and 3 key moments, and Continue
  loads it. Without saves it invites you to start.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run build
```

## Out of scope

- Hook logic (T-0478), backend (T-0477), the Chronicle modal itself.
