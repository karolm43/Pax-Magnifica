---
id: T-0297
title: No text under 12 px in production, technology, offers, strategy, setup and shared UI parts
status: done
owner: designer
scope: frontend
created: 2026-12-09
---

## Goal

The production and research windows, every offer / decision frame, strategy-card prompts, game setup, the
capacity and fleet-pool windows and the shared UI parts they are built from show no text under 12 px, and
nothing overflows or gets clipped because the text grew.

## Context

- User decision 2026-12-09: minimum 12 px for UI text everywhere. Tokens are raised by T-0295 (this ticket starts
  after it); this ticket fixes the hard-coded sizes.
- Exempt (same rule in T-0295..T-0299): text in the zoomable map world, `pages/Dev*`, text baked into an image.
  A kept literal carries `/* font-floor-exempt: <reason> */` on the same line - T-0299's guard reads that marker.
- Hard-coded sizes under 12 px (`file:line`, 2026-12-09):
  - `frontend/src/domains/production/ProductionOverlay.module.css:215,287,368,454,467,477,550,586,658,714,724,767,840,1009,1124,1147,1152,1238`
  - `frontend/src/domains/technology/TechnologyOverlay.module.css:200,296,422,445,464,561,594,626,669,821,841,883`
  - `frontend/src/domains/offers/DecisionFields.module.css:37,51,67,102,255,282,336,365,547,572,632,673`;
    `AbilityPrompts.module.css:107,137,184`; `HyperlaneConsent.module.css:78`
  - `frontend/src/domains/strategy/StrategyPrompt.module.css:55,82,133,317,324,348,410,436,509,622`
  - `frontend/src/domains/setup/steps/Step_Players.module.css:228,363,542,634,833`; `Step_Faction.module.css:140,481,501`;
    `SeatBoard.module.css:65`; `Step_SeatColor.module.css:217`
  - `frontend/src/domains/map/components/CapacityModal.module.css:20,127`; `FleetPoolWarning.module.css:95,116`;
    `SystemDossier/SystemDossier.module.css:297,329`; `UnitDragGhost.module.css:41` and `UnitStack.module.css:448`
    (on-map: exempt if they scale with the zoom, otherwise fix)
  - `frontend/src/domains/objectives/components/PublicObjectives/ObjectiveTable.module.css:252,280`;
    `thunders-edge/ThundersEdge.module.css:68,77`; `relics/RelicReveal.module.css:412`;
    `victory/AchievementCard.module.css:107`; `victory/VictoryScreen.module.css:802`;
    `cards/components/SystemDetailsCard/SystemForces.module.css:4,6,10`
  - `frontend/src/shared/ui/DecisionFrame/DecisionFrame.module.css:28,56,66,156,314`; `Caption/Caption.module.css:24,29`;
    `PlanetCard/PlanetCardCore.module.css:251,305`; `PlayerColor/PlayerColor.module.css:23,38`;
    `primitives/Module/Module.module.css:146,166`; `PaxDlcTile.module.css:111,125`; `PaxBadge.module.css:13`;
    `ActiveTechs/ActiveTechs.module.css:10`; `CommandPools/CommandPools.module.css:19`; `map/MapUI.module.css:108`;
    `Stepper/Stepper.module.css:86`
  - `frontend/src/shared/ui/ExtraDicePicker/ExtraDicePicker.module.css` - bare `<small>` in a 12 px row renders at
    the browser default `font-size: smaller` (~10 px, "Plasma Scoring: 1 unit may roll ..." in combat). Found by
    T-0296's sidecars; T-0296 did not own `shared/ui`.
  - `ActiveTechs.module.css:10` (faction name / "Attacker" / "Defender" in combat and invasion) and
    `PlanetCardCore.module.css:251,305` ("x res · y inf" in invasion) show up in the combat/invasion sidecars too -
    re-run `activeCombat|activeInvasion` after fixing them.
  - Also look for `em`/`rem` sizes that compute under 12 px (the sweep measured 11.52 px setup progress
    "Secrets", 11.67 px "picking..." in the strategy picker, 9 px card-cost badges) and inline `fontSize` in `.tsx`.
- Pattern T-0296 used for a bare `<small>` or a `... small` rule without a size:
  `font-size: max(var(--text-data), 0.8333em);` (12 px floor, larger contexts keep their size). Reuse it here so
  the T-0299 guard sees one shape.
- Known clipping in the morning shots (`fuzz_reports/windows/shots_2026-12-09_0857/`, sheets 11-15, 18, 20-22, 25,
  26): technology names cut in their chips (`AI Development Algorithm` 156 px in 151 px), strategy-primary rule
  text cut at 35 px, hand-card names "Coup...", seat names in the Politics speaker picker. Bigger text must not
  make these worse; let names wrap rather than cut where the layout allows.
- One-window check: `cd frontend && npx playwright test -c e2e/audit/playwright.audit.config.ts --grep "<key>"`
  (test titles contain the window key). It writes `fuzz_reports/windows/shots/` + a JSON sidecar with
  `no-tiny-font` and `no-clipped-text`.

## Steps

1. Each file in `## Context` - every size under 12 px becomes a type-role variable from
   `frontend/src/styles/typography.css` (`--text-data` or larger) or a literal of at least 12 px; keep hierarchy
   with weight / tracking / case / colour. Exempt text gets the marker.
2. Fix the layout where the bigger text no longer fits (padding, min-width, wrapping, card-cost badge size).
3. Run the one-window check for `tacticalStep=PRODUCTION`, `productionGrant`, `pendingStrategy`, `pendingOffers`,
   `pendingWindow=CAPACITY`, `pendingWindow=FLEET_POOL`, `setup=`, `thundersEdge`, plus `activeCombat` and
   `activeInvasion` for the shared parts above; `no-tiny-font` must pass in
   these windows (an offender in a file another ticket owns is listed, not fixed) and `no-clipped-text` must not
   get worse than the morning sidecars.

## Done when

- No size under 12 px left in the files listed, except marked exemptions.
- The one-window check shows `no-tiny-font` green for the listed keys at 1366 and 1920 (or the remaining
  offenders are in files owned by T-0296/T-0298).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production src/domains/technology src/domains/offers src/domains/strategy src/domains/setup src/domains/map src/domains/objectives src/domains/thunders-edge src/domains/relics src/domains/victory src/domains/cards src/shared/ui
npx vitest --run src/domains/production src/domains/technology src/domains/offers src/domains/strategy src/domains/setup src/domains/map src/shared/ui
npm run build
npx playwright test -c e2e/audit/playwright.audit.config.ts --grep "PRODUCTION|productionGrant|pendingStrategy|pendingOffers|CAPACITY|FLEET_POOL|setup=|thundersEdge|activeCombat|activeInvasion"
```

## Out of scope

- Files of T-0296 / T-0298, `frontend/src/ds/**`, `frontend/src/styles/**`.
- Window overlap / stacking (separate fix tickets after T-0294).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Progress

- Started: scan (T-0296 regex) over the in-scope folders -> 131 lines (incl. non-font clamps). Next: scripted
  literal swap preserving BOM/EOL, then rem < 0.75, sub-12 em and bare `small` rules by hand.
- Done: 113 scripted swaps (34 files), Podium 0.7rem, UnitStack:448 exempt (map world), 5 clamp mins -> 0.75rem,
  6 em sizes -> `max(var(--text-data), Nem)`, FactionBackdrop.tsx lore fit min 10.5 -> 12, 12 `small` floors.
  Next: QA (tsc, eslint, vitest, build), then Result.
- Done: QA green; Result written. Playwright left to orchestrator.
- Attempt 2 (review CHANGES_REQUESTED): deleted `frontend/src/shared/ui/fontFloor.test.ts` (T-0299 owns the guard),
  recounted, QA re-run green.

## Result

Files (CSS in the listed folders, plus one `.tsx` size):
- Scripted, BOM/EOL kept byte-wise (34 files, 113 sizes): every `font-size: 11px|11.5px` -> `var(--text-data)`;
  `var(--text-micro|label, 10px|11px)` fallbacks -> `12px` (`Stepper`, `ContextMenu`, `hudChrome`);
  `SystemForces.module.css:6` `font: 500 11px/1` -> `font: 500 var(--text-data)/1`; rem under 0.75 -> `var(--text-data)`
  (`AchievementCard` 0.68/0.72/0.74rem, `VictoryScreen:676` 0.72rem, `GameSetupOverlay:89,139` 0.72rem - the 11.52 px
  setup progress). By hand: `Podium.module.css:223` 0.7rem -> `var(--text-data)`.
- `clamp()` minimums 0.62-0.72rem -> 0.75rem: `VictoryScreen:70`, `GameIntro:382,419`, `GameSetupOverlay:341`,
  `FactionBackdrop:347`.
- `em` sizes that compute under 12 px -> `max(var(--text-data), Nem)`: `VictoryScreen`/`GameIntro` `.chronicleLabel`
  (0.7em of a 16 px crawl), `GameIntro .cardAuthor`, `FactionBackdrop .sizeSmall`/`.translateBtn`,
  `ProductionOverlay .oldCost`.
- `FactionBackdrop.tsx:426` lore fit minimum 10.5 -> 12 px. A longer lore now scrolls in `.loreSlot`
  (`overflow-y: auto`) instead of shrinking further.
- Bare `<small>` (UA `smaller`): 12 rules -> `font-size: max(var(--text-data), 0.8333em)` (T-0296 shape):
  `ExtraDicePicker` `.source > small`, `.option small` ("Plasma Scoring..."); `StrategyCardPicker .pickSeatNow`
  ("picking...", 11.67 px); `StrategyPrompt .chip small` (new); `TechnologyOverlay .placeholder small` (new);
  `ThundersEdge .rollText small`; `VictoryScreen .voterName small`, `.cellName small`; `RelicForgePanel .label small`;
  `AbilityPrompts .chip ul[data-windows] li small`; `CapacityModal .holdHead small`; `ProductionOverlay .boardSources small`.
  Every other `<small>` in the scoped `.tsx` was traced to a rule that already sets a size of 12 px or more.
- `ActiveTechs:10`, `PlanetCardCore:251,305`, `UnitDragGhost:41` (portal, not zoomed) are fixed like the others.
- Exemption: `UnitStack.module.css:448` `.selectedBadge` (inside the zoomed map tree) keeps 11 px with
  `/* font-floor-exempt: map world, ... */`.
- No layout changes: I could not verify fit without Playwright (see below).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `npx eslint src/domains/{production,technology,offers,strategy,setup,map,objectives,thunders-edge,relics,victory,cards} src/shared/ui`
  -> No issues.
- `npx vitest --run` same folders + `src/ds src/styles` -> 106 files, 664 tests passed (this run was before the
  now-deleted test existed; see Attempt 2 for current counts).
- `npm run build` -> built in 2m 40s (only the existing chunk-size warning).
- BOM/EOL: BOM state matches HEAD for all 42 changed files. Line endings: in the 12 files that are CRLF in the working
  tree, the CRLF comes from the `core.autocrlf=true` checkout, and the diffs stay line-local.

### Anti-vacuity

`rg -n "font-size:\s*([0-9]|1[01])(\.\d+)?px|font-size:\s*0\.[0-6]\d*rem|font-size:\s*(smaller|x-small|xx-small)|fontSize:\s*([0-9]|1[01])\b|var\(--text-[a-z]+,\s*([0-9]|1[01])px\)|clamp\(([0-9]|1[01])px" <12 folders>`
- Before: 131 lines; 109 are font sizes and 22 are `gap`/`padding`/`--cut`/`top` clamps.
- After: the same 22 non-font clamps and the exempt `UnitStack.module.css:448`. That leaves 0 unmarked sub-12
  font sizes.
- `git diff` adds 18 `max(var(--text-data), ...)` lines (12 `small` rules at `0.8333em`, 6 `em` sizes); none existed
  in these folders at HEAD.

Skipped: Playwright one-window check (as instructed, another agent's batch holds the CPU), backend QA (frontend only).
For the orchestrator:
1. Run the audit for `PRODUCTION|productionGrant|pendingStrategy|pendingOffers|CAPACITY|FLEET_POOL|setup=|thundersEdge|activeCombat|activeInvasion`.
   Watch `no-clipped-text` on technology chips, StrategyPrompt rule text and the setup lore, which may now scroll.
2. I did not find the "9 px card-cost badges" in these folders. They are probably in a T-0298/T-0296 file or baked
   into an image.
3. T-0299's guard should accept `max(var(--text-data), <x>em)` as floored. The fixtures are listed under Attempt 2.

### Attempt 2

Review CHANGES_REQUESTED, fixed:
- Deleted `frontend/src/shared/ui/fontFloor.test.ts` (third font guard; T-0299 extends
  `frontend/src/styles/minFontSize.test.ts`, which I did not touch).
- Corrected the counts: 12 `small` floors + 6 `em` floors = 18 `max(var(--text-data), ...)` lines (`git diff` count).
  The earlier "19" counted a line in the deleted test, and the Progress "7 em" / "13 small" were miscounts.

Fixture cases worth folding into T-0299's `minFontSize.test.ts` (one line each):
- `font-size: 11px` -> flag.
- `font-size: var(--text-micro, 10px)` -> flag (a fallback under 12 px).
- `font-size: clamp(0.62rem, 0.78vw, 0.8rem)` -> flag (the minimum is under 12 px).
- `font-size: 0.68rem` -> flag (rem with a 16 px root).
- `font: 500 11px/1 var(--ds-font-data)` -> flag (shorthand size before `/`).
- `font-size: max(var(--text-data), 0.8333em)` -> pass (floored).
- `font-size: max(var(--text-data), 0.5rem)` -> pass (`max` with a 12 px role floors any second term).
- `font-size: clamp(0.75rem, 1.1vw, 0.95rem)` -> pass.
- `font-size: 11px; /* font-floor-exempt: map world ... */` -> pass (marker on the same line).
- `gap: clamp(8px, 1.6vh, 18px)` -> pass (not a font property).

QA re-run (in `frontend/`, after the deletion):
- `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `npx eslint` on the 12 changed folders -> No issues.
- `npx vitest --run` with the ticket's exact ## QA folder list (production, technology, offers, strategy, setup, map,
  shared/ui) -> 84 files, 592 tests passed.
- `npx vitest --run` on all 12 changed folders + `src/ds src/styles` -> 106 files, 664 tests passed.
  These counts do not match the reviewer's 95 / 633. My two runs cover different folder lists, so the reviewer's
  count probably came from a third list.
- `npm run build` -> built in 2m 59s (only the existing chunk-size warning).
- Skipped: Playwright (orchestrator runs it), backend QA.

### Attempt 3

Orchestrator audit: 12 shots WORSE in `no-clipped-text`, all with this detail:
`Decision: Circlet of the Void :: height: "Your units do not roll for gravi..." (434x88 in 434x35)`.

Finding: this is the intentional collapse, not a regression from T-0297, so I changed no code.
- The 35 px box is `DecisionFrame.module.css:93-106`: `.textBox:not([data-open]) .text` uses `-webkit-line-clamp: 2`.
  The text is `font-size: 12.5px; line-height: 1.4`, so 2 × 17.5 = 35 px is exactly 2 lines. The "Show full text"
  toggle (`DecisionFrame.tsx:282`) and the ⓘ card hold the rest, and `DecisionFrame.test.tsx:109` covers the clamp.
  T-0297 did not change these rules: `.text` was already 12.5 px. The box is already sized in lines.
- The screenshot `fuzz_reports/windows/shots/official/pendingWindow-REACTION-setup-CUSTODIANS-43b49ccc__official-mixed-seed2__1366.png`
  shows two whole lines ending in "...", then "Show full text", then Confirm. That is a clean 2-line clamp.
- Why it shows as "worse": no morning sidecar contains Circlet of the Void (`rg -l Circlet` over
  `shots_2026-12-09_0857` -> 0 files). These seeds now offer a different relic decision; in the morning the same seeds
  showed short-text decisions (Iconoclast TE, Book of Latvinia). The same clamp was already flagged in the morning
  for other long cards: `heldPlay ... economy.commodities_replenished` "After another player replenishes"
  (434x70 in 434x35) and `combat.won.after` "Cost 1, Combat 7, ..." (344x70 in 344x35).
- The detector (`e2e/audit/windows.audit.ts:398-401`) flags any `overflow: hidden` element that has its own text and
  `scrollHeight > clientHeight`, which includes every deliberate line clamp. Suggestion for the audit owner (outside
  T-0297's folders): skip elements whose computed `-webkit-line-clamp` is not `none` when the window has a
  "Show full text" button.

Fresh `setup=` run (in `frontend/`): `npx playwright test -c e2e/audit/playwright.audit.config.ts --grep "setup="`
-> 26 passed (3.8 min). Sidecars rewritten at 21:20. The Circlet detail is unchanged in all 12 shots
(official + pax; CUSTODIANS / OBJECTIVES / SECRETS; 1366 + 1920):
`height: "Your units do not roll for gravi" (434x88 in 434x35)`.

tsc / eslint / vitest / build: not re-run. No source file changed since Attempt 2, whose results stand
(tsc clean, eslint clean, vitest 84/592 and 106/664, build OK).

For the orchestrator: accept the Circlet clip as the documented 2-line collapse, or file an audit-detector ticket
for line clamps. If the decision should show more lines, change `-webkit-line-clamp` in `DecisionFrame.module.css:103`
(a design call, not a font-floor fix).
