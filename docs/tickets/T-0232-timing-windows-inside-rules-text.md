---
id: T-0232
title: Every timing window inside a card's rules text is highlighted, not only the one in the header
status: open
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

A card with two abilities and two timing windows (for example the PAX Argent commander Trrakan Aun Zulok, or
Elder Qanoj, 2RAM and Claire Gibson whose header window is empty) shows every timing window of its text in the
same green window style the UI already uses for the header window. No window is printed twice.

## Context

- User report 2026-12-08: the UI highlights the timing window in green; cards whose second window sits inside the
  text (or whose `abilityWindow` is `null` since T-0210) lose that highlight.
- Data: `assets/data/leaders/black_spectrum.json` — `bsp_argentcommander` (`abilityWindow` = the second window,
  which the text also contains), `bsp_l1z1xcommander`, `bsp_solcommander`, `bsp_xxchacommander` (`null`, windows
  inside `abilityText`, e.g. "After a planet is readied during the action phase:\n").
- Renderers: `frontend/src/domains/player/components/PlayerTab/board/RulesText.tsx` (used by `LeaderWing.tsx:102`,
  `FactionSheet.tsx:65-66`, `SheetUnit.tsx:232`, `shared/ui/DecisionFrame/DecisionFrame.tsx:272`),
  `domains/cards/components/LeaderDetailsCard.tsx:23-25`, `PromissoryNoteCard/PromissoryNoteCard.tsx:32-33`,
  `game-shell/components/KeyMoments/KeyMomentStage.tsx:201`; find any other card-text renderer (technologies,
  Components library, action cards) with grep for the window style.
- Style: reuse the existing window class (`RulesText.module.css` `.window`); no new look.

## Steps

1. One shared helper (e.g. `shared/rulesText/timingSegments.ts`): split a rules text into segments; a timing
   segment is a line/clause that ends with ":" and opens with a timing phrase (When / After / Before / At the start
   / At the end / During / ACTION / Once per …). Generic, no card ids.
2. `RulesText` and the other renderers use it: every timing segment rendered with the window style; the header
   window is not printed again when the text already contains it.
3. Grep the card data (`assets/data/**` PAX entries in `assets/config/pax.json` and `frontend/src/entities/data`)
   and list in `## Result` every PAX card whose text holds more than one timing window or a window while its
   window field is `null` — the user asked for that list.
4. Vitest: Trrakan (two windows, header not doubled), Elder Qanoj (null header, window in text), an official card
   with one window (unchanged).

## Done when

- The four commanders above show each window in green, once; official cards look as before.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player src/domains/cards src/shared src/domains/game-shell/components/KeyMoments
npx vitest --run src/domains/player src/domains/cards src/shared src/domains/game-shell src/domains/library
```

## Out of scope

- `src/**`, card data changes, new visual style.
