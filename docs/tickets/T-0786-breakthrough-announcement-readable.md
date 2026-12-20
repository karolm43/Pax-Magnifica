---
id: T-0786
title: Breakthrough announcement is readable - text on a box
status: open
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

## Result
