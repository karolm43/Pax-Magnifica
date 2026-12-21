---
id: T-0859
title: Hand dock about 15% lower and the card owner line uses the game's label font
status: done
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

## Progress

- Located shared tray and tag override (`BottomHandDock.module.css:275,337`), pinned tests (`BottomHandDock.test.tsx:148`, `HandCard.test.tsx:132`). No e2e height pin. Next: isolated game captures; `shell.audit.ts:3` only covers pre-game.
- Baseline shots done (`fuzz_reports/T-0859/before-*.png`, script `shots.mjs.txt` piped to node; seeds p1 hand via PUT /bot/state on :5349/:8149).
- CSS done: `.body` 150, `.fan .card` 124, fan pad 8/6, planetFan pad 10/4 + planet tile 132 (dock-scoped), `.fan .cardTag` keeps base label font. Next: after shots, tests.
- After shots, tests, QA done. Ticket ready for review.
- Attempt 2: planet hack replaced by `--planet-card-h`, `.cardTag` weight, Techs guard, final shots on own servers :5351/:8151 (stopped). Done.

## Result

Final implementation (Attempt 2 supersedes Attempt 1's attribute-selector hack, which is gone).

Files:
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css`
  - `.body` height 176 -> 150 px (one tray for every tab, same rule as before).
  - `.fan` padding 8/8 -> 8/6; `.fan .card` 146 -> 124 px (shorter art window; name and tag rows unchanged).
  - `.planetFan` padding 12/6 -> 10/4 and sets `--planet-card-h: 132px` (dock planets only).
  - `.fan .cardTag` no longer swaps to `400 1em Plex Sans` / `-0.025em`; it keeps the base engraved label and only
    sets `font-size: 1em` + `line-height: 1.2` (12 px floor under `--ui-scale`).
  - Base `.cardTag` gains `font-weight: var(--weight-rail)`, so it matches `.ds-label` (`themeContract.css:152-157`):
    label font, weight, tracking, capitals.
  - Techs (`zoom: 1.1`, wrap) untouched.
- `frontend/src/domains/player/components/PlanetCard/PlanetCard.module.css`: `.mainStack` and `.legendaryWrapper`
  `height: 150px` -> `height: var(--planet-card-h, 150px)` (default unchanged everywhere else).
- `BottomHandDock.test.tsx`
  - Tray pin 176 -> 150.
  - New "fits every tab's tiles in the 150 px tray": checks fan padding + card, then planet padding +
    `--planet-card-h: 132px` on `.planetFan`, with PlanetCard using `var(--planet-card-h, 150px)` on both rules.
    It also checks Techs: three ~34 px rows + gaps + padding.
  - New "fan tag keeps the game's engraved label typography": base tag has label font, weight and tracking; the fan
    override sets no font/family/tracking.
- `HandCard.test.tsx`: fan card pin 146 -> 124.

Final measurements (final CSS, own servers :5351/:8151; fresh Sol solo game, home setup done, hand seeded via
`PUT /bot/state`: 8 action cards, 6 notes, 5 planets incl. Hope's End and Primor with their legendary ability strips
plus Mirage, Mallice exhausted, 9 techs). ALL six tabs (Planets, Action cards, Objectives, Notes, Relics, Techs)
re-taken at 1920x1080 and 1366x768:
- Tray computed 150 px on every tab at both sizes; `scrollHeight == clientHeight` (149/149) everywhere, so nothing
  is clipped and nothing scrolls.
- No rendered text node under 12 px.
- Dock height 267 -> 241 px at 1920 and 227 -> 205 px at 1366.
- Dock planet tiles (plain, legendary pairs, exhausted) are all 132 px. The 13 planet tiles rendered outside the dock
  are all still 150 px computed, at both sizes.
- Fan tag computed `Slider 700` with label tracking (1.08 px at 1920).
- Long state tags: "START/END" ellipsizes to "START/..." at 1366 (full window stays in the tile title). "Playable
  now" could not be reached in the strategy-phase fixture, so it is not shown.

Screenshots in `fuzz_reports/T-0859/`, where `<tab>` is planets, actioncards, objectives, notes, relics or techs:
- Baseline from Attempt 1: `before-<size>-<tab>.png`.
- Final: `final-<size>-<tab>.png` and `final-<size>-playerpanel.png`.
- Capture script: `shots.mjs.txt`. Pipe it to `node --input-type=module` from `frontend/` with env `T_BASE` and `T_OUT`.
- Attempt 1 `after-*` shots were deleted because they showed the old hack.

QA (frontend/), on the final code:
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/player/components/PlanetCard`: exit 0.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/player/components/PlanetCard`:
  19 files, 141 tests passed.
- Skipped: `npm run build` (no imports or assets moved), e2e (no e2e selector pins the tray height), backend QA.

### Anti-vacuity

With HEAD's `BottomHandDock.module.css` and `PlanetCard.module.css` swapped in and the final tests kept, exactly 4
tests fail, then all pass once my files are restored:
- The `height: 150px` tray pin.
- "fits every tab's tiles in the 150 px tray": no `--planet-card-h`, and PlanetCard has a fixed 150.
- "fan tag keeps the game's engraved label typography": the `font: 400 1em ...` / `letter-spacing` override, and no
  weight.
- `HandCard.test.tsx` "keeps fixed portrait rows": 146 px.

### For the orchestrator

- `PlanetCard.module.css` changed only to read `--planet-card-h` with a 150 px fallback (scope extended for this).
  Long planet names get 18 px less vertical room, in the dock only.
- I started vite :5351 and backend :8151 and stopped both. The earlier :5349/:8149 servers were already gone.
- `fuzz_reports/T-0859/state.json` is not from this run (left by the previous designer run); left untouched.

Opus shot check: OK (fuzz_reports/T-0859/final-1366x768-actioncards.png, after/final planets) - dock lower, cards and tags unclipped.
Review: attempt 2 - reviewer APPROVE, ponytail-reviewer APPROVE. Designer ran on claude-agent/opus#medium (GPT-6.3 Astra hit its ChatGPT usage limit; user decision).
