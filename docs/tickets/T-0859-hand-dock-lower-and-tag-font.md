---
id: T-0859
title: Hand dock about 15% lower and the card owner line uses the game's label font
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The open hand dock takes less height (tray ~150 px instead of 176 px, about 15% lower) on every tab, and the small
owner/tag line on hand cards (e.g. "SAAR" under a promissory note) uses the same label typography as the rest of the
game instead of standing out.

## Context

- User report 2026-12-21: "caly panel reki jest za wysoki, trzeba go zmniejszyc troche" (decision: ~15%, ~150 px);
  "czcionka na kartach na rece jakas dziwna... mamy spojne fonty w grze a ten sie wyroznia".
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css:270-278` `.body { height: 176px }`
  (one tray for every tab, T-0848/T-0856 - keep "same height on every tab"); `.fan .card { height: 146px }` (`:309-321`),
  `.planetFan` (`:231-241`), Techs `.techFan` + `zoom: 1.1` (`:395-412`, T-0856 - keep their look, one row if it fits).
- Font: base `.cardTag` (`:535-548`) is the standard engraved label (`--ds-label-font`, `--ds-label-track`, uppercase);
  the fan override `.fan .cardTag` (`:337-341`) swaps it to `400 1em var(--ds-font-text)` with `-0.025em` tracking but
  keeps uppercase -> uppercase Plex Sans, unlike every other label. Title `.cardName` (`:520-533`, fan `:330-335`).
  Roles: `frontend/src/ds/STYLE.md:51-56`. Component: `HandCard.tsx:357-393`.
- `--hand-dock-clear` is measured (`useHandDockClear.ts:12-16`) - other windows follow automatically; check nothing
  overlaps after the change.
- Constraints: 12 px text floor, `zIndexVariables.css`, ARIA-role tests, the per-tab equal-height test in
  `BottomHandDock.test.tsx`.

## Steps

1. Baseline shots: Actions, Notes, Planets, Techs tabs, 1920x1080 and 1366x768.
2. Lower the tray to ~150 px on every tab; cards/planets/techs scale to fit, text stays >= 12 px and readable.
3. Give the fan tag line the game's label typography (consistent with other labels); title stays readable.
4. Update the height test and any test pinning 176 px or the tag font.
5. After shots side by side in `## Result`.

## Done when

- Tray ~150 px, identical on every tab; nothing clipped; text >= 12 px.
- Owner/tag line matches other labels in the UI.
- tsc, eslint, vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Dock behaviour, card drag/playability, tab set.
