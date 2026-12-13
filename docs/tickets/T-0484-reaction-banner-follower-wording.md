---
id: T-0484
title: Reaction banner says a follower follows the card, not that they played it
status: done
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

## Result

- `src/core/game_state.py` — `ReactionPause.strategy_ability` / `card_owner`, both `None`-defaulted (old saves load; covered by `test_stary_zapis_pauzy_bez_nowych_pol_dostaje_none`).
- `src/core/reaction_pause.py` — `_strategy_context(state, window)` now also returns the ability (`ctx["ability"]`, default `"primary"` for the declared window) and the card owner via the existing `exhaust.strategy_card_owner` lookup; `sync` stores both on the pause.
- `src/api/web_game.py` — payload projects `strategyAbility` and `cardOwnerId` next to `playedBy`.
- `frontend/src/entities/data/types.ts` — the two optional fields on `ReactionPauseData`.
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` — a `secondary` pause with an owner different from the follower renders "<follower> follows <owner>'s <card>"; primary or missing fields keep today's "<owner> played <card>".
- `tests/test_reaction_pause.py` — new `test_secondary_pauza_nosi_followera_wlasciciela_i_zdolnosc` (real flow under the PAX registry, whose secondary window provider is the one that opens these pauses: p1's Leadership primary resolved, follower p2 pending, `sync` opens the pause; asserts `played_by == "p2"`, `strategy_ability == "secondary"`, `card_owner == "p1"` and both payload fields), plus primary assertions in `test_ogloszona_akcja_strategiczna_pauza_dla_innych`, `None` fields in `test_web_contract_nazywa_karte_i_gracza`, and the old-save default test.
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.test.tsx` — new secondary case: renders "follows", both names and the card, never "played".

QA (all run this session, final tree):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_web_data.py tests/test_actor_guard.py` — 469 passed.
- `uv run ruff check <changed backend files>` — no issues.
- `uv run mypy <changed backend files>` — success, no issues in 4 files.
- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/entities/data` — exit 0.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock` — 14 files, 81 tests passed.

Skipped: full suite and `tests/engine` per ticket QA scope. No commit (orchestrator owns it); parallel uncommitted work (T-0487 etc.) untouched.

### Anti-vacuity

- Backend, step 2 reverted by edit (return `None` ability/owner from `_strategy_context`): `test_secondary_pauza_nosi_followera_wlasciciela_i_zdolnosc` FAILED at `tests\test_reaction_pause.py:199: assert pause.strategy_ability == "secondary"` (`assert None == 'secondary'`). Restored: green (re-run with the whole trio above, 469 passed).
- Frontend, banner branch disabled by edit (`strategyAbility === "never-anti-vacuity"`): the new secondary test FAILED at `ReactionPauseBanner.test.tsx:148: expect(banner).toHaveTextContent("follows")` — received banner text was "p2 played Leadership…". Restored: green (1 passed with `-t follower`; full folder 81 passed).
