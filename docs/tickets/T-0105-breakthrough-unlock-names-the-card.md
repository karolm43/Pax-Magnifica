---
id: T-0105
title: Breakthrough unlock names the card and its ability everywhere
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

When a player unlocks their breakthrough, everyone can read WHICH breakthrough it is and what it does:
the Activity feed says "Vuil'raith unlocked Al'raith Ix Ianovar" (name hoverable with the full card),
and the key-moment cinematic shows the right card's full ability text, not a 3-line clamp and not an
empty "Breakthrough" title when the faction lookup fails.

## Context

- UI copy / activity only, no rule change.
- `src/core/activity.py:783-784` — `breakthrough_unlocked` fact has no card id.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:1047-1048` — text
  "unlocked their breakthrough"; `Named.tsx:217-227` already renders a breakthrough by id
  (name + synergy + text on hover).
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx:362-379` — `BreakthroughScene`
  finds the card by `player.faction` (:363); `KeyMomentStage.module.css:130-141,163-166` — 14px,
  `-webkit-line-clamp: 3` on `[data-center]`; duration `breakthrough: 4000` (:69).
- Catalog text is bundled: `frontend/src/entities/lookup/breakthroughs.ts:8-10` (`getBreakthroughData`).
- Web data: `src/api/web_players.py:208-215` already exposes `breakthroughId`.
- Guard: `tests/test_activity.py` (every visible effect reaches the feed).

## Steps

1. `src/core/activity.py` — `breakthrough_unlocked` fact carries the breakthrough id in `value`
   (read it from the player's breakthrough state, the same id as `breakthroughId`).
2. `tests/test_activity.py` — assert the fact's `value` is the breakthrough id.
3. `describeActivity.tsx` — render `{prefix}unlocked <Named kind="breakthrough" id={value}/>`;
   fall back to today's text when `value` is missing (old saves). Vitest for both.
4. `KeyMomentStage.tsx` — `BreakthroughScene` takes the id from the fact (fallback: faction lookup);
   remove the line clamp for the breakthrough scene only (keep it for other scenes) and raise
   `breakthrough` duration to 7000 ms so the text can be read. Vitest: scene renders the full text of
   the card named by the fact.

## Done when

- Feed line names the breakthrough, hover shows the full card.
- Cinematic shows the correct card and its whole ability text for ~7 s.
- `tests/test_activity.py` and the touched vitest files pass.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/activity.py
uv run mypy src/core/activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/KeyMoments
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/KeyMoments
```

## Out of scope

- `src/domains/offers/**` (T-0102/T-0103 own it), strategy-card banner, new animations.

## Result

### Changed files

- `src/core/activity.py` — `breakthrough_unlocked` fact now carries the card id in `value`
  (new helper `_breakthrough_id`, read through `rules_hooks.bound_registry()` +
  `registry.breakthrough_for_faction`; `None` when no registry is bound). Fact-type docblock and
  module docstring updated.
- `tests/test_activity.py` — new `test_breakthrough_unlock_names_the_card` (p2 = Sol → `"solbt"`).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — the case renders
  `{prefix}unlocked <Named kind="breakthrough" id=… />`; generic line kept when `value` is missing or
  the id is unknown to the bundled data (old saves).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.breakthrough.test.tsx` —
  new: names the carried card, falls back to the generic line without an id.
- `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts` — the `breakthrough` moment
  carries `breakthroughId` from the fact (optional, old entries → `null`).
- `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.test.ts` — asserts the id
  travels into the moment.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx` — `BreakthroughScene`
  (now exported) looks the card up by the fact's id first, faction second; `breakthrough` scene
  duration 4000 → 7000 ms.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.module.css` — new
  `.abilityText[data-full]` lifts the 3-line clamp for the breakthrough scene only (other scenes
  keep theirs).
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.breakthrough.test.tsx` — new:
  scene shows the full text of the card named by the fact (fact differs from the player's faction),
  and falls back to the faction card for an old entry without an id.

### QA

- `uv run pytest -q tests/test_activity.py tests/test_tickets.py` — 68 passed.
- `uv run ruff check src/core/activity.py tests/test_activity.py` — no issues.
- `uv run mypy src/core/activity.py` — no issues.
- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/KeyMoments`
  — no issues.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/KeyMoments`
  — 258 passed.

Skipped: full backend suite, `tests/test_web_data.py`, e2e (not touched by this change).

### Open questions

- None. Note: the id is read from the registry bound to the game
  (`rules_hooks.bind_registry`) — the same source `src/api/web_players.py` uses for
  `breakthroughId`, so feed and web data cannot disagree. A feed entry derived without a bound
  registry (pure unit test) carries no id and the UI keeps the old text.

