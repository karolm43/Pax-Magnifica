---
id: T-0497
title: Construction window leaves its planets clickable; Politics seat names are not cut
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

When Construction's primary asks the player to click a planet, the window does not cover the planets it asks for:
it moves out of the way (docks to the side away from the candidate systems, or the map pans so they are visible)
(PT-14). Politics / speaker-choice seat names show in full or wrap, instead of being ellipsized (G, strategy part).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-14 (`pax-3p/000048.png`, seqs 276-277, 526-528);
  `docs/audit/2026-12-13/WINDOWS_VERIFY.md` G (agenda_order, choose_speaker).
- Construction: `frontend/src/domains/strategy/cards/Construction.tsx:195-197,281-283` (`PromptShell` via
  `shellProps`); position from the dock `frontend/src/domains/strategy/PromptDock.tsx:37-43` and
  `frontend/src/domains/strategy/StrategyPrompt.module.css:549-564` `.topDock` (fixed, top-centre, width
  min(560px, ...)). Map-pick helpers: `frontend/src/domains/strategy/mapPick.ts` (T-0442) - check for an existing
  "pan to candidates" helper before adding one.
- Seat names: `StrategyPrompt.module.css:392-405` `.seatName` (max-width 84 px, 2-line clamp).
- Tests: `frontend/src/domains/strategy/cards/Construction.test.tsx`, `frontend/src/domains/strategy/PromptDock.test.tsx`.

## Steps

1. `PromptDock.tsx` / `StrategyPrompt.module.css` - a dock that asks for a map pick can move to a side edge
   (or collapses to a compact bar) when its rectangle covers a candidate system; or `Construction.tsx` pans the
   map to the candidates on open. Pick one and say why in `## Result`.
2. `StrategyPrompt.module.css` - `.seatName` wider / wraps on word boundaries.
3. `Construction.test.tsx` or `PromptDock.test.tsx` - the chosen behaviour is asserted (dock side class, or the pan
   call with the candidate positions).
4. Visual check at 1366 with a Construction primary in a 3p map (top seat); shot path in `## Result`.

## Done when

- Candidate planets visible and clickable with the window open; seat names readable. Tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy
npx vitest --run src/domains/strategy
```

## Out of scope

- `Politics.tsx` colour tags (T-0489), `AppModal.tsx` (T-0495), other strategy cards.
