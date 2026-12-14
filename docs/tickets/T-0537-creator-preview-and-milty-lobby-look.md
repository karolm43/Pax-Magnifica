---
id: T-0537
title: Look of the lobby creator, slice settings window, Milty preview and Milty lobby tabs
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The creator, the slice settings window, the host Milty preview and the Milty lobby (order strip, Slices / Factions /
Positions tabs, slice cards with mini maps, the map with slices) look like one finished game screen in the draft-table
style of T-0528: readable at 1366x768 and 1920x1080 without page scroll, slice cards comparable at a glance (value and
R / I / F prominent, feature icons), the current turn obvious, nothing covering the top bar.

## Context

- Logic and markup from T-0533 (`frontend/src/domains/setup/creator/LobbyCreator.tsx`), T-0535 (`SliceSettingsModal`,
  `MiltyPreview`, `SliceCard`, `SliceMiniMap`) and T-0536 (`frontend/src/domains/setup/room/milty/*`); lobby look of
  T-0528 (`frontend/src/domains/setup/room/*.module.css`, `DraftTable.module.css`).
- Reference for the information layout (not the art): TI4 Lab draft builder - slice cards with SV, optimal R / I / F
  and feature badges; "Milty slice settings" window with grouped steppers and a worked example.
- Design system `frontend/src/ds/`; z-index only from `frontend/src/styles/zIndexVariables.css`; 12 px type floor
  (`frontend/src/styles/minFontSize.test.ts`); window layout rule (AGENTS.md: no window covers `--map-viewport-top`).
- Screenshot harness: `frontend/e2e/audit/shell.audit.ts` (`npm run e2e:shell`, shots in `fuzz_reports/shell/shots/`).

## Steps

1. `frontend/src/domains/setup/creator/*.module.css` - creator as a two-column form (type cards on top, settings
   grouped), large type chips, steppers aligned; slice settings window grouped like the rules sections.
2. `frontend/src/domains/setup/creator/SliceCard.module.css` / `SliceMiniMap` styles - mini map of the five tiles +
   empty home, value badge, R / I / F pills, feature badges; taken / legal / disabled states.
3. `frontend/src/domains/setup/room/milty/*.module.css` - order strip (current seat highlighted, ban vs pick phase),
   tabs, positions chips (Speaker crown), seat rows with slice letter.
4. `frontend/e2e/audit/shell.audit.ts` - add shots: creator (Random, Milty), slice settings window, Milty preview,
   Milty lobby before start and mid-draft, at 1366x768 and 1920x1080.

## Done when

- Shots at both sizes: no page scroll on the creator and lobby, no clipped buttons, no text under 12 px, top bar free;
  `npm run e2e:shell` passes with 0 findings.
- Existing vitest suites in the touched folders still green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup e2e/audit
npx vitest --run src/domains/setup src/styles
npm run e2e:shell
```

## Out of scope

- Behaviour changes (T-0533..T-0536); main menu (T-0539); faction preview window (T-0540).
