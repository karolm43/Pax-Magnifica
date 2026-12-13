---
id: T-0484
title: Reaction banner says a follower follows the card, not that they played it
status: open
owner: builder
scope: mixed
created: 2026-12-13
---

## Goal

When a player resolves the secondary ability of someone else's strategy card and a reaction pause opens, the
banner reads "<follower> follows <owner>'s <card>" instead of "<follower> played <card>". A primary ability keeps
"<owner> played <card>". Finding PT-16 of the agent playtest (`docs/audit/playtest_2026-12-13/REPORT.md`).

## Context

- Finding: PT-16, shots `fuzz_reports/playtest/pax-6p/000160.png` (pax-6p seqs 48, 156, 160, 322, 514-518, 714-718).
- Rules: wording only, no rule change. R30 (strategy cards) names the two abilities "primary" and "secondary".
- Backend, primary window: `src/core/hooks/reactions_stop.py:212-221` (`{"player": owner, "initiative": ..., "declared": True}`).
- Backend, secondary window: `src/core/strategic_action.py:939-942` - `secondary_ctx = {"player": player_id,
  "initiative": initiative, "ability": "secondary"}`; `triggers.fire(..., subject=player_id, ...)` (the follower).
  The ctx key `ability` is already set at `strategic_action.py:193`, `:239`, `:939`.
- `src/core/reaction_pause.py:228-239` `_strategy_context()` drops `ctx["ability"]` and returns
  `(card, window.subject)` as `played_by`; stored at `:558`, `:571-572`.
- Model: `src/core/game_state.py:1579-1580` `ReactionPause.strategy_card` / `played_by`.
- Payload: `src/api/web_game.py:322-323`; frontend type `frontend/src/entities/data/types.ts:1105-1106`.
- Banner: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx:87-96`
  (`<PlayerTag playerId={pause.playedBy}/> played <Named kind="strategy" .../>`).
- Tests asserting today's wording: `tests/test_reaction_pause.py:115-129`, `:152-163` (primary only);
  `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.test.tsx:116-133`.
- Guard: `tests/test_activity.py` is not affected (banner only, no new Activity fact). New `GameState` field =>
  server restart; old saves must still load (default `None`).

## Steps

1. `src/core/game_state.py` - add `ReactionPause.strategy_ability: str | None = None` (`"primary"` or
   `"secondary"`) and `ReactionPause.card_owner: str | None = None`.
2. `src/core/reaction_pause.py` - `_strategy_context()` also returns the ability (`ctx.get("ability")`, default
   `"primary"` for the declared/primary window) and the card owner (the holder of the card with that initiative;
   reuse the existing lookup the module or `strategic_action.py` already uses, do not add a second one). Store
   both on the pause.
3. `src/api/web_game.py` - project `strategyAbility` and `cardOwnerId` next to `playedBy`.
4. `frontend/src/entities/data/types.ts` - the two optional fields.
5. `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` - secondary:
   "<PlayerTag follower> follows <PlayerTag owner>'s <Named card>"; primary or missing field: today's text.
6. `tests/test_reaction_pause.py` - new test: a follower's secondary opens a pause with `played_by` = follower,
   `strategy_ability == "secondary"`, `card_owner` = owner, and the payload carries both.
7. `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.test.tsx` - secondary case
   renders "follows" and both names, never "played".

## Done when

- A secondary pause banner names the follower and the owner with "follows"; a primary one still says "played".
- Backend and banner tests of steps 6-7 green; old saves without the new fields load (field defaults).
- `### Anti-vacuity`: the step-6 test fails with step 2 reverted.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_web_data.py tests/test_actor_guard.py
uv run ruff check src/core/game_state.py src/core/reaction_pause.py src/api/web_game.py tests/test_reaction_pause.py
uv run mypy src/core/game_state.py src/core/reaction_pause.py src/api/web_game.py tests/test_reaction_pause.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/entities/data
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- The pause timing, keys and release logic (T-0485), the held-play banner, the Activity feed wording.
