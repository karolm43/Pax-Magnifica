---
id: T-0713
title: Designer - Galactic Council tallies and reaction strip, Trade chips aligned (T-0574 O11, O12, N1)
status: open
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

The small alignment defects the sweep found in the Galactic Council and the Trade primary are gone. For / Against
tallies sit on one baseline. The Council reaction strip separates names from statuses. The Trade faction chips and
their Negotiate pills form an even row.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md` (shot lists in each row):
  - **O11 (low, both)**: Trade primary. Faction chips and their Negotiate pills differ in height, giving a ragged
    row. Code is in `frontend/src/domains/strategy/`.
  - **O12 (low, both)**: Council For / Against tallies are off baseline when a rider tag sits under one of them
    (about 13 px). The run-1 "fixed" claim was rejected. Shot:
    `official/agendaPhase-COUNTED-78b9d3a4__official-agenda-seed4__2560.png`.
  - **N1 (low, both)**: the Council reaction strip runs text together, for example "Imperial RiderWaiting for
    reactions…" and "The Xxcha KingdomYou've passed.". Code is in
    `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.module.css` and its component.
- Constraints: `frontend/src/ds/STYLE.md`, 12 px floor, ARIA-role tests (accessible names may gain a separator,
  so update the tests that read them), and 2560 first.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Baseline with the narrowed sweep on the listed keys (QA).
2. Fix O11, O12 and N1.
3. Update tests and selectors.
4. Run the same narrowed sweep again and list before and after in `## Result`.

## Done when

- O11, O12 and N1 are fixed on their shots at 2560 and 1366.
- tsc, eslint, vitest and the build are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy src/domains/agenda src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/strategy src/domains/agenda src/domains/game-shell/components/BottomHandDock
npm run build
$env:AUDIT_ONLY="choose_free_players,commodities_replenished,agendaPhase,agenda.revealed,agenda.votes_cast"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- Agenda and Trade logic.
- Other surfaces (T-0710, T-0711, T-0712).
- `frontend/src/entities/lore/**`.
