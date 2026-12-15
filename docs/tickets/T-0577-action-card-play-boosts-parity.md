---
id: T-0577
title: Engine and HTTP agree on combat boosts after an action-card play (fuzz parity, PAX mixed seed 16)
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

A bot's action-card play and the same play sent through the HTTP route leave the same game state. Today the PAX
replay `fuzz_reports/pax/fuzz_mixed_seed16.json` stops at step 233 with the parity error
`action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0` - one path records a combat boost the other does
not. Players could see a +1 (or a missing +1) on dice that the other path would not apply. This blocks the T-0257
night run.

## Context

- Handoff `docs/handoff/ACTIVE.md` "Do zrobienia" 2; seen in T-0557 `## Result` (the replay passes the old
  `held_release` mismatch, then fails here).
- Paths: engine `src/engine/actions.py` (action dispatch used by bots and the parity harness) vs HTTP
  `src/api/routers/action_cards.py` -> `src/core/action_cards.py`. Parity harness: `tests/engine/test_actions_parity.py`
  (T-0557 added `law_token_spend` there - copy its shape).
- `boosts` is a GameState field; grep `boosts` in `src/core/` to find every writer (combat modifiers from action cards,
  e.g. "+1 to combat rolls" cards).
- Lesson from T-0558: grep ALL callers of whatever you change (engine legal, HTTP route, actor wait reasons, API
  panels) before editing; fix the root cause in the path that skips the central function, never by special-casing the
  parity comparison.
- No rules change: the card text in `assets/` decides whether a boost exists; both paths must call the same core function.

## Steps

1. Reproduce: run the replay below; note the card id and the state at step 233 (record both in `## Result`).
2. Find which path diverges (engine vs HTTP) and fix it at the root cause: `src/engine/actions.py` if the engine
   bypasses the core play function, or `src/core/action_cards.py` / `src/api/routers/action_cards.py` if the HTTP
   path does. Touch only the file that holds the root cause.
3. `tests/engine/test_actions_parity.py` - new parity case for that card (minimal state, play via engine and via HTTP,
   `boosts` equal).

## Done when

- The new parity test is red on HEAD and green after (Anti-vacuity).
- The replay gets past step 233 (if the file is missing on this machine, say so in `## Result`).

## QA

```bash
uv run pytest -q tests/engine/test_actions_parity.py tests/test_action_cards.py
uv run ruff check src/engine/actions.py src/core/action_cards.py src/api/routers/action_cards.py tests/engine/test_actions_parity.py
uv run mypy src/engine/actions.py src/core/action_cards.py src/api/routers/action_cards.py tests/engine/test_actions_parity.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json
```

## Result

- **Reproduction:** `fuzz_reports/pax/fuzz_mixed_seed16.json`, step 233: card id **`mb3`** (Morale Boost).
  State: PAX mixed, round 2, phase `ACTION`, active `p2`; open reaction pause ("Start of combat", combat at
  position `308`, attacker `p2` / defender `p3`, round 1) and p3 played `mb3` (queued in the pause). Pre-state
  already held boost `bo18` (Viscount Unlenn, `combat.round`/`start`). Error:
  `action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0` — HTTP kept the boost, engine pruned it.
- **Root cause:** `src/engine/actions.py` settled `action_card_play` under the synthetic label
  `bot:action_card_play`, while the HTTP route commits a queued play under `reaction-pause:pass:<player>`
  (or `action-card:<card>[:held]`). `cooperative.prune` keeps boosts by those label prefixes, so the two
  paths diverged. Fix: `step_label(action, before=, after=)` mirrors the HTTP commit label for
  `ActionCardPlay` (same `queued_plays.queue_outcome` / `held_play` decision as the router).
- **Files changed:** `src/engine/actions.py`, `tests/engine/test_actions_parity.py`,
  `docs/tickets/T-0577-action-card-play-boosts-parity.md` (status/result).
- **QA:**
  - `uv run pytest -q tests/engine/test_actions_parity.py tests/test_action_cards.py` — 55 passed, 4 skipped.
  - `uv run ruff check src/engine/actions.py src/core/action_cards.py src/api/routers/action_cards.py tests/engine/test_actions_parity.py` — all checks passed.
  - `uv run mypy src/engine/actions.py src/core/action_cards.py src/api/routers/action_cards.py tests/engine/test_actions_parity.py` — success, no issues.
  - `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json` — `OK seed=16 mixed players=5 round=9 steps=1521 821.4s`, 0 failed (past step 233 to the end).
- **Anti-vacuity:** temporarily disabled the new `ActionCardPlay` branch in `step_label`; the new test
  `test_action_card_play_queued_in_pause_keeps_boost_matches_http` failed at
  `tests/engine/test_actions_parity.py:268` (`assert table.check(action) == []` →
  `['action_card_play: fields differ [\'boosts\'] :: boosts.len: 1 != 0']`). Restored the branch:
  the same test passed (and the full targeted pytest run above was green).
- **Skipped checks:** none. Backend restart: not needed (engine-only label fix; no route/state shape change).
- **Open questions:** none.

### Attempt 2

- **Scope (expanded by the orchestrator):** fix the root cause centrally — one shared settle-label
  builder in core, used by the routers and the engine — and cover the other engine kinds whose
  `bot:<kind>` label diverged from the HTTP keep label.
- **Central label module:** added `src/core/settle_labels.py` with `reaction_pause_pass`,
  `action_card_play`, `promissory_play`, `component_use`, `boost_request`, `boost_withdraw`,
  `debt_give`, `debt_return`, `transaction_table_commit`.
- **Router wiring (byte-identical labels):** `src/api/routers/{action_cards.py,hold.py,promissory.py,
  faction_components.py,reaction_pause.py,boosts.py,transactions.py}` now call the builders. The
  transaction-table state-label logic moved from `transactions._label` into
  `settle_labels.transaction_table_commit` (same conditions/labels).
- **Engine wiring:** `src/engine/actions.py` `step_label` builds labels through the shared module
  for `action_card_play`, `faction_component_play`, `promissory_play`, `reaction_pause_pass`,
  `boost_request`, `boost_withdraw`, `table_open/side/ready/close`, `debt_give`, `debt_return`;
  it raises if `ActionCardPlay` (or a table/component play needing them) is labelled without
  `before`/`after` (and registry for faction components). `apply_and_settle` passes both states
  and `ctx.registry`.
  Note: `actions_social.py` / `actions_components.py` themselves were untouched — the label
  mapping lives in `actions.step_label`.
- **Guard/test updates:** `tests/test_settle_label_classification.py` now scans
  `src/core/settle_labels.py` return expressions and `src/engine` `settle_step`/`_settled` label
  calls, and classifies `transaction:` / `transaction-table:` in `SETTLED`.
  `tests/engine/test_actions_parity.py` removed `action_card_play` from `NOT_YET_COVERED` and
  added it to `TARGETED_KINDS`.
- **New tests:** `test_action_card_play_queued_in_pause_keeps_boost_matches_http` (actions parity),
  `test_boost_request_keeps_boost_matches_http` and `test_reaction_pause_pass_keeps_boost_matches_http`
  (`tests/engine/test_parity_social.py`), each with a pending `BoostOffer`.
- **Anti-vacuity (attempt 2):** temporarily commented out the `ReactionPausePass` and `BoostRequest`
  branches in `step_label`; both new social tests failed at their `table.check(...) == []` assertion
  (`tests/engine/test_parity_social.py:148` → `boost_request: fields differ ['boosts'] :: boosts.len:
  1 != 0`; `:172` → `reaction_pause_pass: fields differ ['boosts'] :: boosts.len: 1 != 0`).
  Restored the branches: both pass. (Attempt 1's mb3 test red/green is recorded above.)
- **QA (attempt 2):**
  - `uv run pytest -q tests/engine/test_actions_parity.py tests/engine/test_parity_social.py tests/test_action_cards.py tests/test_settle_label_classification.py tests/test_reaction_pause.py tests/test_queued_plays.py tests/test_actor_guard.py` — 522 passed, 4 skipped.
  - `uv run ruff check` on all 12 changed Python files — all checks passed.
  - `uv run mypy` on all 12 changed Python files — success, no issues.
  - `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json` — `OK seed=16 mixed players=5 round=9 steps=1521 920.0s`, 0 failed.
- **Restart:** routers changed → backend restart needed before the running server picks up the new
  label builder.

## Out of scope

- The parity comparison itself (no allowlisting `boosts`), other cards, the T-0257 run.
