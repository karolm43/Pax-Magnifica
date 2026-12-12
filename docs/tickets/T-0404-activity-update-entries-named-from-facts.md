---
id: T-0404
title: Activity entries never say State updated when they carry facts: the headline comes from the main fact
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

Every entry in the Activity feed tells the player what happened in words: an entry that today falls back to
"State updated" or "Result of X's action" is headed by its main fact instead.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave5_ui.md` section 4 (`:95-139`). Literal fallback
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:767-771`; 26 quiet labels
  (`src/core/activity.py:248-275`) reach `_unlabelled_entry` (`:2029-2056`) with facts below.
- Keep names through the existing `name()` / `PlayerTag` helpers; no raw ids. Tests by role/text in
  `describeActivity.*.test.tsx`. Builder with strict style (designer unavailable).
- Never parallel with T-0353 (same `describeActivity.tsx`).

## Steps

1. `describeActivity.tsx` - for actorless / generic entries pick the headline from the first meaningful fact
   (priority order documented in a comment); keep "State updated" only when there is no fact at all.
2. `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.headline.test.tsx` - one case per
   fact family; no "State updated" when a fact exists.

## Done when

- No "State updated" headline for an entry with facts; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Backend label parsing (optional follow-up).

## Result

Changed files:

- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — the
  `update` headline is now named from its facts (`updateHeadline` + `explicitFactHeadline`,
  replacing `UPDATE_VERB`): priority tiers documented in `factTier` (0 impersonal table
  events; 1 named components/objectives; 2 board control/positions; 3 resource deltas;
  4 the fact's own line). The subject is the fact's player, else the entry actor, always
  through `name()`/`PlayerTag`; objects are resolved names, never raw ids. Families
  without explicit phrasing reuse their `describeFact` line verbatim (fact lines are now
  passed into `headlineFor` for this). "State updated" survives only for an entry with
  no fact at all; with facts but no describable line, the prettified first fact type
  heads the entry. Built on current HEAD (incl. T-0353's `queued_played` case, mirrored
  in the headline phrasing).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.headline.test.tsx`
  (new, 22 tests) — one case per fact family (tg/vp/commodities/cc/hand, tech, planet,
  units/moved/landed, action card, objective, strategy card, relic, breakthrough,
  system token, phase start, Speaker, planet exhaust, tier priority, tier-4 reuse via
  `attached`), each asserting no "State updated" / "Result of" while facts exist, plus
  the fact-less guard. The relic case asserts the base name: copy suffixes come from
  `/variant-data`, which this unit context does not load (same resolver as the fact line).

QA (inside `frontend/`, real output):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `npx eslint src/domains/game-shell/components/ActivityPanel` — exit 0, no output.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` — 30 files, 119 tests passed.
- Skipped: backend QA (frontend-only ticket; backend label parsing is explicitly out of
  scope); `npm run build` (no imports/assets/Vite change).

### Anti-vacuity

- Tests written first against untouched HEAD code: `describeActivity.headline.test.tsx`
  19 failed / 1 passed (the fact-less "State updated" guard). Example failures:
  `expect(headline).toHaveTextContent("Green")` received `"State updated"`;
  attached-card case received `"Result of Red's action"`.
- After the fix, green (22/22 after splitting the resources test into three).
- Revert cycle: the `update` case was temporarily edited back to the old
  actor/"State updated" fallback (edit tool only, no git tricks) — 21 failed / 1 passed;
  the change was then restored — 22 passed.
- No backend fact gap found; no backend file touched.
