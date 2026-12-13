---
id: T-0482
title: "How a round works" page - an interactive round timeline
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

`/round` shows one game round as a horizontal timeline of four phases: Strategy → Action → Status → Agenda.
Each phase is a large station illustrated with our real components:
- **Strategy:** the strategy cards.
- **Action:** command tokens, a system tile, unit sprites.
- **Status:** objectives.
- **Agenda:** an agenda card.

Clicking a station opens its explanation beneath it (intro, key points, tip) with links to the matching
`/rules/<slug>` topics. Keyboard arrows move between phases. On narrow screens the timeline becomes vertical.

## Context

- Page shell and plain content from T-0480 (`frontend/src/pages/public/RoundPage.tsx`).
- Text comes only from `CHAPTERS` (`frontend/src/domains/tutorial/tutorialContent.ts:29-251`: `round`
  `:141-153`, phases `:154-251`). Do not write new rules text. Missing text belongs in a separate ticket.
- Rules deep links: `frontend/src/domains/rules/topicHref.ts:17-24` (slugs from `GET /bot/rules`).
- Art to reuse: strategy card images and component art already rendered by `frontend/src/domains/strategy/**`,
  `frontend/src/domains/objectives/**`, `frontend/src/domains/agenda/**`, unit sprites
  (`frontend/src/shared/ui/Unit/unitSprites.css`). Find the existing image components and import them.
- Style rule: `docs/tickets/ref/TIONLINE_REFERENCE.md` "Lead with our strengths". 12 px floor, reduced
  motion, DS tabs/roles (`tablist` / `tab` / `tabpanel`). Depends on T-0480 and T-0481 (one designer at a time).

## Steps

1. `+frontend/src/pages/public/round/RoundTimeline.tsx` (+ css) — stations as `tab`s, the panel as
   `tabpanel`, illustrations from existing components.
2. `frontend/src/pages/public/RoundPage.tsx` — render the timeline.
3. `+frontend/src/pages/public/round/RoundTimeline.test.tsx` — 4 tabs in order; selecting "Agenda" shows the
   agenda chapter text; ArrowRight moves the selection; rules links point to `/rules/...`.

## Done when

- `/round` is an illustrated, keyboard-navigable timeline using only existing text and art.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/public
npx vitest --run src/pages/public src/styles
npm run build
```

## Out of scope

- Editing tutorial texts. The in-game HowToPlay modal.
