---
id: T-0587
title: Look of the turn log - headers, step headings, dense lines, search and export bar
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The feed looks like a calm, dense game log in our style: round header as a band, phase row with its time on the
right, turn row with the player's tag and time, step headings as small caps (MOVEMENT, INVASION), lines in one compact
font size with the kind icon at the left, fold arrows on headers, a slim search field with the export icon at the top.
Long logs stay readable at a glance: who (player colour), what (sentence), when (header times).

## Context

- Behaviour from T-0584, T-0585; placement from T-0586. This ticket changes looks only.
- Reference (user decision 2026-12-14): flat list, `lg-round` / `lg-phase` / `lg-turn` foldable headers with an arrow
  and a right-aligned time, `lg-step` small-caps heading, each line an icon + text, player names bold in their colour
  with the faction symbol, typed refs (planet, system, unit, tech, card) underlined-on-hover with a preview; one text
  size (`--fs-sm`, line-height 1.4) for lines.
- Files: `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.module.css` (+ class hooks in
  `ActivityPanel.tsx` only), `Named.tsx` styles if refs need the hover underline; tokens from `frontend/src/ds/`;
  12 px floor (`frontend/src/styles/minFontSize.test.ts`).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `ActivityPanel.module.css` - header levels, step headings, line rows, fold arrows, search/export bar, "since your
   last action" note restyled to fit.
2. Ref hover style (planet/system/unit/card names) consistent across the feed.
3. Check by eye with a real save of 2+ rounds at 1366x768 and 1920x1080; list what you saw in `## Result`.

## Done when

- The log reads as described; tests green; no text under 12 px.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel src/styles
```

## Out of scope

- Grouping logic, sentences, rail placement, backend.

## Result

Not executed. Superseded by T-0586 (director 2026-12-16, user: "no work twice"): the turn log look is designed together with the right rail. No code changed.
