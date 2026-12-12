---
id: T-0438
title: Full names - hand cards, battle header and roll boxes, technology tiles, Politics cards and speaker seats
status: done
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

A player can read every card, unit, technology and player name in the hand, battle window, technology overlay
and Politics window. Names wrap to two lines (or shrink one step, never under 12 px) instead of being cut with
"..."; where space truly ends, the full name is in `title` and the accessible name.

## Context

- Finding item 11 (`docs/audit/2026-12-09/WINDOWS_REVIEW.md:52`): hand cards on every map shot (13.3, 23.2, 28.2,
  28.4, 29.3, 32.3, 32.4, 08.1); battle header / roll boxes (01.1, 01.2, 02.2); tech tiles (12.3, 16.1, 16.2,
  30.4); Politics (13.1 cards, 14.1 speaker seats).
- Files: `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx:362`;
  `frontend/src/domains/battle/BattleOverlay.tsx:532`, `BattleCenter.tsx:114`;
  `frontend/src/domains/technology/TechnologyOverlay.tsx:169`; `frontend/src/domains/strategy/cards/Politics.tsx:37`,
  `:141` (+ their CSS modules).
- 12 px floor guard: `frontend/src/styles/minFontSize.test.ts` (T-0299) - stays green.
- Depends on T-0436 (same `BattleCenter.tsx`) and T-0435 (strategy cards folder).

## Steps

1. Replace single-line ellipsis with a two-line clamp for names in the five places; `title` + accessible name
   carry the full name.
2. Hand card width unchanged; tech tiles may grow in height, not width.
3. Extend the existing component tests with one role-based assertion each (full name reachable by
   `getByRole(..., { name })`).

## Done when

- No "..." on the listed shots for names up to 28 characters; vitest + font guard green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/technology src/domains/strategy/cards
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/technology src/domains/strategy src/styles
```

## Out of scope

- Layout of the windows themselves (T-0434..T-0437). Data names (backend).

## Progress

- Mapped: hand `.cardName` clamp 1 (`BottomHandDock.module.css:379`); battle `.topTitle small` +
  `.versus` nowrap (`BattleOverlay.module.css:94-153`), `.rollSideHead b` ellipsis (`:1707`); tech
  `.tileName` ellipsis (`TechnologyOverlay.module.css:391`); Politics `.seatName` ellipsis
  (`StrategyPrompt.module.css:404`), agenda name already 2 lines; Politics cards reuse `HandCard`.
- Done: CSS + tests for hand (3-line clamp), battle header/roll boxes, tech tile, Politics seats
  (aria-label) and agenda tiles (3 lines). New tests: `TechnologyOverlay.test.tsx`, `Politics.test.tsx`.
- Done: full QA green, anti-vacuity run (7/7 new assertions fail on mutation), Result written.

## Result

Names wrap instead of being cut with "..."; 12 px floor kept everywhere (no size went down).

- Hand card (`BottomHandDock.module.css` `.cardName`): 1-line clamp -> **3-line** clamp with
  `hyphens: auto` + `overflow-wrap: break-word`; width stays 84 px (68 px under 900 px height), the tray
  grows (it is `min-height`). Accessible name + `title` already carried the full name.
- Battle header (`BattleOverlay.module.css` `.topTitle small`, new `.vsNameText`; `BattleOverlay.tsx`):
  place + system wraps to 2 lines with a `title`; each faction name in "A vs B" sits in its own
  `.vsNameText` span (max 22ch, 2 lines, `title`). Roll boxes (`.rollSideHead b`): 2-line clamp with a
  reserved `min-height: 2.4em`, so both roll buttons stay level (T-0153 intent kept; its guard
  `rollSideHead.test.ts` updated to the new contract).
- Tech tile (`TechnologyOverlay.module.css` `.tileName`): 2-line clamp, tile grows in height only. No
  native `title`: hover already opens the full TechCard, a second tooltip would stack.
- Politics (`Politics.tsx`, `StrategyPrompt.module.css`): `.seatName` 2-line clamp; the seat button gets a
  clean `aria-label="<full name> - <tag>"` (before: "sol Commander ... red", icon alt leaked in). Agenda
  tile name 2 -> 3 lines (`height: 3.6em`). Drawn action cards reuse `HandCard` (fixed above).
- Tests: `HandCard.test.tsx` (+1: "Assassinate Representative" by role + CSS), `battleCenterLayout.test.tsx`
  (+2: roll boxes by region name, header CSS/source), `rollSideHead.test.ts` (updated),
  new `TechnologyOverlay.test.tsx` (tile by role with catalog name "Predictive Intelligence"),
  new `Politics.test.tsx` (seat + agenda "Anti-Intellectual Revolution" + drawn card by role).
  Names in tests come from catalog lookups (`getActionCard`, `getAgenda`, `getTechData`).

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/technology src/domains/strategy/cards` -> No issues.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/technology src/domains/strategy src/styles`
  -> 70 files passed (559 tests at the time of the run, incl. `src/styles/minFontSize.test.ts`).

### Anti-vacuity

Mutated one guarded line per behaviour (manual edits; `git apply -R` was denied by permissions), ran the
5 test files, then restored and re-ran QA green:
hand clamp 3->1, roll head `min-height` -> `white-space: nowrap`, `title={d.name}` removed from the vs
name, `text-overflow: ellipsis` added to `.tileName`, seat `aria-label` removed, agenda `height` 3.6em->2.4em.
Result: 7 failed - HandCard "long name", battleCenterLayout x2, rollSideHead "reserves two lines",
TechnologyOverlay "names the tile", Politics x2.

### Skipped

- No live/screenshot check of the shots (no sweep per T-0294); jsdom has no layout, so line counts are
  guarded by CSS assertions only. `npm run build` skipped (no imports/assets/Vite change).

### For the orchestrator

- **3 lines, not 2, on 84 px card tiles** (hand + Politics agenda): at the 12 px floor one line holds
  ~11 characters and single words like "Archaeological" / "Anti-Intellectual" are wider than a line, so
  2 lines cannot meet "no ... up to 28 characters". Under 900 px viewport height (68 px tile) a 26-char
  name can still need a 4th line and is clamped there; the full name stays in `title` + accessible name.
  Reject -> go back to 2 lines and accept clipping of the ~5 longest names.
- Hyphenation relies on `<html lang="en">` (present in `index.html`).
