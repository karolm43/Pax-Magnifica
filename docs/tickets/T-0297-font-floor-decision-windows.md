---
id: T-0297
title: No text under 12 px in production, technology, offers, strategy, setup and shared UI parts
status: open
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
