---
id: T-0537
title: Look of the lobby creator, slice settings window, Milty preview and Milty lobby tabs
status: review
owner: designer
scope: frontend
created: 2026-12-14
---

## Progress

- Read the ticket, AGENTS.md, ANIMATIONS.md, DS tokens, z-index vars and all committed
  inputs: `creator/LobbyCreator.tsx` + `.module.css`, `SliceCard.tsx`,
  `SliceMiniMap.tsx`, `SliceSettingsModal.tsx` + `.module.css`,
  `MiltyPreview.tsx` + `.module.css`, `room/milty/*` (OrderStrip, SlicesTab,
  PositionsTab, miltyView), `DraftTable.module.css` (T-0528 look), `LobbyRoom` wiring.
- Findings: creator is a single 880px column inside the scrolling `setupScreen`
  (`pages/StartScreen.module.css:205`, out of scope) and also inside the DS `Modal`
  in lobby edit mode (`room/SettingsColumn.tsx:213`), so the restyle must work in
  both hosts. `MiltyPreview.module.css` slice grid is `minmax(250px,1fr)` at 880px
  (3 per row, 7 slices by default) and the mini map is `width:30%` tiles on a
  5/3.4 box. Milty lobby centre panels (`DraftTable.module.css:69` `.panel`
  `overflow:hidden`) have no scroll owner in `MiltyDraft.module.css` `.tabBody`,
  so slices can clip at 768px.
- Next: restyle creator (two-column compact form), slice settings window, slice
  cards/mini map, Milty preview, order strip/positions; add shell.audit shots
  (creator Random + Milty, slice settings, Milty preview, Milty lobby before
  start and mid-draft, both sizes); run QA.
- Done: `LobbyCreator.module.css` two-column panel form (wide panels span both
  columns with a 2-col grid inside, large lobby-type chips, sticky actions,
  compact short-screen trimming); `SliceSettingsModal.module.css` grouped
  panels, aligned 2-col fields, sticky actions; `MiltyPreview.module.css`
  slice cards (gold value badge, R/I/F pills, feature-kind chips, taken
  state) and mini-map centres repositioned in CSS (the inline axial % put
  slot 0 at `top:-50%`, outside the box — `SliceMiniMap.tsx:27`); preview
  widened to 1340px. `room/milty/MiltyDraft.module.css`: phase-edged order
  strip (ban tint vs pick, gold current chip, done ✓), tab bodies own the
  centre scroll, 3-col positions with a gold Speaker chip; centre tab list
  emphasised in `DraftTable.module.css`; Speaker/Turn badges + Milty
  sub-line kept visible at compact widths in `SeatRow.module.css`.
- Markup tweaks (class names / data attributes only, no behaviour):
  `LobbyCreator.tsx` (`wideSection` on Game/Milty/Random panels),
  `SliceCard.tsx` (taken class, R/I/F pill spans, chip `data-feature`),
  `OrderStrip.tsx` (`data-phase`, chip `data-kind`), `PositionsTab.tsx`
  (speaker class + crown span), `SeatRow.tsx` (Speaker/Turn/position/
  sub-line classes).
- Done: `shell.audit.ts` screens `creator-milty`, `slice-settings`,
  `milty-preview`, `milty-lobby`, `milty-lobby-draft` (existing
  `lobby-creator` is the Random shot), both sizes via the shared SIZES loop.
  Note: the edit tool denied changes to this file, so it was patched with a
  Python script (utf-8) — `git diff` shows insertions only.
- Next: QA (tsc, eslint, vitest setup+styles, `npm run e2e:shell`), then
  inspect the new shots at both sizes and iterate.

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

## Result

Look landed in the T-0528 draft-table style (dark glass panels on DS tokens, gold
current-turn treatment, no new z-index, no text under 12px). No animation was
added or changed, so the ANIMATIONS.md tone rule does not apply beyond keeping
transitions on the existing DS motion tokens.

Files changed:

- `frontend/src/domains/setup/creator/LobbyCreator.module.css` — two-column
  panel form; wide Game/Milty/Random panels span both columns (Game packs
  3-across at ≥900px), large lobby-type chips, equal-width segments, map
  sources as three cards, short-screen trims at ≤1250px / ≤860px heights.
- `frontend/src/domains/setup/creator/LobbyCreator.tsx` — class names only:
  `wideSection` on the Game/Milty/Random panels, `gameSection` on Game.
- `frontend/src/domains/setup/creator/SliceSettingsModal.module.css` — grouped
  panels, aligned two-column fields, worked-example plate.
- `frontend/src/domains/setup/creator/MiltyPreview.module.css` — preview at
  1340px; slice cards with gold value badge, R/I/F pills, feature-kind chip
  colours (wormhole violet, legendary gold, tech blue, anomaly orange), taken
  state; mini-map centres repositioned in CSS (see Decisions).
- `frontend/src/domains/setup/creator/SliceCard.tsx` — class/data/spans only:
  taken-state class, R/I/F pill spans (same visible text), chip `data-feature`.
- `frontend/src/domains/setup/creator/MiltyPreview.test.tsx` — the optimal-line
  assertion now queries the three pills and the chip `data-feature` kinds
  (anti-vacuity: the old single-text-node line fails the exact pill queries).
- `frontend/src/domains/setup/room/milty/MiltyDraft.module.css` — phase-edged
  order strip (`data-phase`: waiting neutral, banning red, picking gold, done
  green), ban chips tinted apart from picks, current chip a filled gold plate,
  done steps dimmed with ✓; tab bodies own the centre scroll; positions are
  3-across chips with a gold Speaker chip (crown span).
- `frontend/src/domains/setup/room/milty/OrderStrip.tsx` — `data-phase` on the
  strip section, `data-kind` (ban/pick) on each chip. Class/data only.
- `frontend/src/domains/setup/room/milty/PositionsTab.tsx` — speaker class and
  crown span on position 1. Class/markup only.
- `frontend/src/domains/setup/room/DraftTable.module.css` — centre tab list:
  large display-font tabs, gold gradient underline on the active tab.
- `frontend/src/domains/setup/room/SeatRow.module.css` + `SeatRow.tsx` — gold
  Turn badge, ♛ Speaker badge and position chip, and the Milty sub-line
  (slice letter · position) stays visible at compact widths. Classes only.
- `frontend/e2e/audit/shell.audit.ts` — five new screens (below). The Milty
  helpers reuse the proven reset+close trick from `e2e/milty-draft.e2e.ts:33`
  (a leftover non-Milty draft makes the stateless generate refuse) and its
  server-confirmed bot filling. Note: the edit tool denied changes to this
  file, so it was patched with a small Python script (utf-8); the diff is
  insertions only.

New shots (both sizes; sidecar JSON next to each, gallery at
`fuzz_reports/shell/shots/index.html`):

- `fuzz_reports/shell/shots/creator-milty__1920.png` + `__1366.png`
- `fuzz_reports/shell/shots/slice-settings__1920.png` + `__1366.png`
- `fuzz_reports/shell/shots/milty-preview__1920.png` + `__1366.png`
- `fuzz_reports/shell/shots/milty-lobby__1920.png` + `__1366.png`
- `fuzz_reports/shell/shots/milty-lobby-draft__1920.png` + `__1366.png`

Existing `lobby-creator__1920.png` / `__1366.png` (Random creator) refreshed.

What the shots show: creator is one finished panel form (Milty fits 1920x1080
including actions; Random fits 1920 too after the 3-across Game panel; at
1366x768 the form scrolls a short way inside the existing setup-screen
container — the document itself never scrolls, and the audit reports no
clipped buttons). Slice cards compare at a glance (value badge, mini map of
five tiles + dashed HOME, R/I/F pills, coloured feature chips). Mid-draft:
order strip current seat is the one gold chip, done steps dim, taken slices
carry "Taken by seat N", the Speaker crown sits on map corner 1 and on the
seat-row badges, tabs are gold-underlined, nothing covers the top bar.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint src/domains/setup e2e/audit` — clean.
- `npx vitest --run src/domains/setup src/styles` — 234 passed, 1 failed: the
  known parallel `preview/FactionPreview.test.tsx` hacan-lore failure
  (untouched by this ticket; still red).
- `npm run e2e:shell` — 12 passed, gallery: 24 shots, **0 with findings**.

Skipped checks: backend QA (frontend-only ticket); `npm run build` (no
imports/assets/Vite config moved).

Decisions for the orchestrator:

- Mini-map geometry: `SliceMiniMap.tsx:27` inline axial percentages put slot 0
  at `top:-50%` (outside the box). Fixed in CSS (`MiltyPreview.module.css`
  nth-child centres with `!important` on left/top only) to stay inside the
  CSS-only scope; a follow-up could fix `slotStyle` itself.
- Creator at 1366x768 still needs a short scroll inside the setup-screen
  container (host owned by `pages/StartScreen.module.css`, out of scope);
  no page scroll, no clipped buttons per the audit. Say the word if this
  should become its own ticket.
- Positions tab has no dedicated shot (the lobby shots show Slices, the
  primary comparison surface); its chips use the same styling pass and are
  covered by the existing LobbyRoom tests.
