---
id: T-0907
title: Activity names the component that was really used and explains every component on hover
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

Every card, agent, relic, ability or unit named in Activity shows what it does when you point at it. Yssaril using Ssruu as a copy of Captain Mendosa reads
"used Ssruu (as Captain Mendosa)", not "used Captain Mendosa".

## Context

- Spec: `docs/plans/notices-and-decisions.md` section 4. The notice of T-0908 uses the same sentences, so this goes first.
- Paths: `AP/` = `frontend/src/domains/game-shell/components/ActivityPanel/`. Line numbers of 2026-12-24.
- A name with a description is `<Named kind id>` (`AP/Named.tsx`, kinds at 22-38; without a hint it falls back to plain text, 320). `relic` and `ability` exist there and are never used.
- Names without a description in `AP/describeActivity.tsx`:
  - `componentName` (180-215): relic 187 and 208, ability 200, breakthrough 207.
  - `effect`, `ability_used`, `offer_lapsed`, `laws_blanked`, `commodities_as_tg`: 774, 778, 797, 801, 1579, 1599, 2245, 2256, 2448 (`resolveEffectName` in plain bold). This is where
    most leaders and breakthroughs go.
  - relic facts 737-740, 2084-2087; strategy cards 689, 756, 758, 1009-1019, 1506, 1642, 1653, 1724; agenda headline 1317 and outcomes 1324, 1334; predictions 511, 539, 786-788, 1481;
    units 1671, 2005, 2026, 2044, 2859, 2870, 2885.
  - Empty wording: 214 "a component", 894, 1078, 1392 "State updated".
- **Ssruu**: `src/core/hooks/factions/yssaril.py` `ssruu` (447) and `ssruu_relics` map a borrowed agent to `yssarilagent`; read it through `rules_hooks.leader_proxy`. The decision window
  names it in `src/core/offers.py` `_proxy_name`. The feed gets the borrowed id on two paths: ability notes (`src/core/activity.py` ~2130, for example `saar.py:486-488`) and the
  component label (`src/core/settle_labels.py:40`, `src/api/routers/faction_components.py:179`, parsed in `activity.py:703-707`).
- The user of the ability decides: on a requested deal (54.15) the owner uses their own agent, and Yssaril is only the one who asked. That line must not say Ssruu.
- Contract: `ActivityFact` in `src/core/activity.py`, generated `frontend/src/entities/data/activity.gen.ts`, guards `tests/test_activity_contract.py`,
  `tests/test_frontend_contracts_sync.py`. The backend sends ids, the frontend makes names.
- Face-down cards stay face down: a private id is never sent to get a hover.

## Steps

1. `src/core/activity.py`: one public field for the component that was really used when it borrows another one's text, filled centrally for both paths, not per faction.
2. `frontend/src/entities/data/activity.gen.ts`: regenerate.
3. `AP/describeActivity.tsx`: one function turns any component reference (also `leaders:<id>` and similar) into `Named`; the places above use it. A borrowed agent shows both
   descriptions. Planet outcomes and predicted planets get their planet description.
4. `AP/Named.tsx`: the missing hints; no second tooltip component.
5. Empty lines: every action the current code can produce names its component. The fallback stays for old saves only.
6. `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.named.test.tsx`: the guard. It walks every fact type and action of the generated vocabulary that carries
   a component and fails when the name has no description; exceptions are listed with a reason (face-down note, unknown id).
7. `tests/test_activity.py`, `tests/factions/test_yssaril.py`: Ssruu on both paths, a borrowed relic agent, and the requested deal.

## Done when

- Ssruu as Captain Mendosa reads so in the headline and in the fact line, with both descriptions; the same for a component action.
- A relic, a faction ability, an agent, a commander, a hero, a breakthrough, a strategy card and an agenda each show a description wherever the feed names them.
- The guard fails when a new fact names a component in plain bold.
- Export and search of the log still contain the plain names.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_frontend_contracts_sync.py tests/factions/test_yssaril.py tests/factions/test_flows_yssaril.py tests/test_visibility.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Which events are recorded; grouping and folding of the feed.
- The look of the lines and of the tooltip (T-0909).
