---
id: T-0786
title: Breakthrough announcement is readable - text on a box
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

When a player gets a breakthrough, the on-screen announcement of what it does is readable: the text sits on a solid
box (player colour accent) with a readable font size and contrast. User (2026-12-19, Polish): "jak ktoś dostaje
przełom, to napis co robi jest nieczytelną czcionką i kolorem, może jakiś box czy coś" - it is the on-screen
announcement, not a toast or the Activity feed.

## Context

- Grep `frontend/src` for the breakthrough announcement (Thunder's Edge breakthroughs; e.g. `domains/thunders-edge`,
  the announcement/banner component). Reuse the existing announcement / card component and DS tokens; no raw colours.
- 12 px floor, WCAG AA contrast on the box.
- **User decision 2026-12-20 (Polish): NO screenshots.** One pass; the user checks it in the game.

## Steps

1. Text on a box with DS surface tokens and a player-colour accent.

## Done when

- The breakthrough text sits on a solid box (DS surface token, not transparent), font >= 12 px, AA contrast token
  pair named in `## Result`; QA below green.
- No screenshots, no e2e runs; the user reviews in the game.
- No behaviour, request or label change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <announcement component folder>
npx vitest --run <announcement component folder> src/styles
```

## Out of scope

- Backend; game logic.
- `frontend/e2e/visual/**` (T-0748), `frontend/src/domains/exploration/**` (T-0775).

## Progress

- Done: box on `.abilityText[data-full]` (only the breakthrough scene uses it) + CSS test; QA green.

## Result

Files:
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.module.css` - `.abilityText[data-full]`
  (the `BreakthroughScene` ability text, `KeyMomentStage.tsx:520`) now sits on a solid box: `background: var(--ds-ground)`,
  1 px `--ds-h22` edge, 3 px player-colour top accent `rgb(var(--pc))` + a faint player-colour glow,
  `--ds-radius-lg`, padding 14/20, `--ds-font-text` at 16 px (was 14 px), line-height 1.55, max-width 560 px.
  Contrast pair: **`--ds-ink-hi` on `--ds-ground`** (about 16:1; AA needs 4.5:1). Gold `<b>` emphasis stays.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.breakthrough.test.tsx` - new case pins the
  box background, the ink token, the player-colour accent and font >= 12 px.

No markup, behaviour, label, request or z-index change. Raw-colour baseline unchanged (no new literals).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint KeyMomentStage.breakthrough.test.tsx`
exit 0 (ESLint does not lint .css); `npx vitest --run src/domains/game-shell/components/KeyMoments src/styles`:
31 files, 339 tests passed.
Skipped: screenshots and e2e (user decision 2026-12-20).
