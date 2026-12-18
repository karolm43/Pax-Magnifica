---
id: T-0715
title: An offer for the open REACTION window's event joins its queue; responders without offers are skipped (PAX fuzz stalls)
status: done
owner: builder
scope: backend
created: 2026-12-18
---

## Goal

A game never freezes with a REACTION window waiting on a player who has nothing to answer while another player
holds an offer for the same moment. Today 3 PAX fuzz games stall this way (T-0574 regeneration). Seeds 2 and 84:
after a combat roll, a relic adjusts a die and Antimass Deflectors becomes available to the other player. Seed 44:
the "Pax Magnifica: use PRODUCTION" mandatory offer.

## Context

- Reports (state, `wait_reasons`, `last_actions`): `fuzz_reports/pax/fuzz_mixed_seed2.json` (window
  `combat.roll/after` queue `[p1]`, offer `of72` p2 Antimass Deflectors, optional), `fuzz_reports/pax/fuzz_late_seed84.json`
  (queue `[p4]`, offer `of487` p2, same card), `fuzz_reports/pax/fuzz_mixed_seed44.json` (AGENDA phase, window
  `faction.ability_used/after` queue `[p3]`, offer `of286` p5 "Pax Magnifica: use PRODUCTION", **mandatory**). In all
  three, the responder has no offer and the offer holder is not in the queue.
- Cause (explore 2026-12-18, confirm it):
  - `src/core/triggers.py:373-380` (`_publish_offers`) parks an offer in `pending_offers` when any window is open
    and never adds its owner to the open window's queue (compare `offer_new_source` `:443-444`, which does).
  - `_settle_queue` (`:753-769`) skips responders with no offers, but it runs only from `_advance_window` (`:799`)
    and `drop_player_windows` (`:743`), not on open or publish. `_open_reaction_window` is at `:383-386`.
  - `_take_offer` (`:838-853`) refuses the offer holder because the window is on someone else (`:846-851`).
  - The bot mirrors this: `src/engine/legal.py:282-306` gives nobody a legal action. No engine change should be
    needed once the core is fixed.
- Rules: `docs/rules/R54.md` 54.2 (order: action phase = initiative order from the active player; strategy/agenda
  = clockwise from speaker), 54.7 (a) interleave and (b) "one window at a time; remaining offers wait in
  `pending_offers`". Offers of **another** event/moment keep waiting (54.7 b). Offers of the **same** event and
  moment as the open window belong to that window. Add this as one sentence to R54.7 (b) with
  `docs/rules_tirules/R_abilities.md` as the source, citing the lines 54.2 already cites.
- Guards: `tests/test_ruling_coverage.py` (cite the R_abilities ruling ids you rely on), `tests/test_activity.py`
  (no new visible effect expected).

## Steps

1. `docs/rules/R54.md` - add the 54.7 (b) sentence above.
2. `src/core/triggers.py` - when an offer is published while a REACTION window for the same event and moment is
   open, its owner joins the queue in 54.2 order (if not already in it). Settle the queue (skip responders with no
   offers) on open and after publishing, closing the window when it completes.
3. `tests/test_triggers.py` - cases: (a) a same-event offer for a second player joins the queue, and the first
   responder with no offer is skipped; (b) a different-event offer stays parked; (c) a mandatory same-event offer
   is answered before the window closes; (d) 54.2 order is kept.
4. Replay seeds 2, 84 and 44 (QA). Each must run past the old stall step. Paste the step counts in `## Result`.

## Done when

- The 3 seeds no longer stall at the recorded step.
- New tests fail with the fix reverted.
- `tests/test_triggers.py`, `tests/rulings_general`, `tests/test_timing.py` and the faction flows are green.

## QA

```bash
uv run pytest -q tests/test_triggers.py tests/test_timing.py tests/test_ruling_coverage.py
uv run pytest -q -n auto tests/rulings_general tests/factions
uv run ruff check src/core/triggers.py tests/test_triggers.py
uv run mypy src/core/triggers.py tests/test_triggers.py
uv run python -m tests.engine.fuzz --content pax --scenario mixed --replay 2 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715
uv run python -m tests.engine.fuzz --content pax --scenario mixed --replay 44 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715
uv run python -m tests.engine.fuzz --content pax --scenario late --replay 84 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715
```

If the flags differ, check `uv run python -m tests.engine.fuzz --help` and record the command used. Never write
into `fuzz_reports/pax/`.

## Out of scope

- Bot strategy (`src/engine/**`), unless the replay shows a separate engine bug. In that case record it and stop.
- Frontend (T-0707 owns the decision surface).

## Result

### Scope extension (orchestrator, 2026-12-18)

Seeds 2/84 exposed a separate cause outside `triggers.py`: `battle_rerolls._refresh_after_dice_change` overwrote an open after-roll REACTION window's queue while `CombatStep.TRIGGERS` (`_RESUME_ASSIGN`). Scope was extended to `src/core/battle_rerolls.py` plus its regression test in `tests/test_relics.py`. Seed 44 additionally exposed that a lapsed offer inside a REACTION window suspended behind a `FLEET_POOL` limit window never advanced the suspended queue; fixed in `triggers.py` (`_reaction_window_for_queue` / `_close_reaction_window`) with a regression test in `tests/test_triggers.py`. No further out-of-scope cause remained.

### Changed files

- `docs/rules/R54.md` — 54.7 (b): one sentence (same-event offer belongs to the open REACTION window, owner joins in 54.2 order, responders without offers are skipped; source `R_abilities` rules-reference/16-17, notes/8.1).
- `src/core/triggers.py`:
  - `_publish_offers` / `open_offers_window` / `restore_offers` / `add_offer`: an offer published while a REACTION window for the same event, moment and occurrence context is open joins its queue (appended in fire order; one fire's offers are already in 54.2 order); the queue is settled on open and after publishing; a stale/complete window closes and a new window opens for the just-published offers if nothing else is open; offers of another event/moment/occurrence stay parked in `pending_offers` (54.7 b).
  - `_reaction_window_for_queue` / `_close_reaction_window`: `_settle_queue` / `_advance_window` now also advance/close a REACTION window suspended behind a `FLEET_POOL`/`CAPACITY` limit window (seed 44) without disturbing the limit window.
  - `_ANSWER_IN_FLIGHT` (module-level mutable `set[str]`, same process-wide pattern as `_RESOLVING`): marks players whose accepted-offer hook is running so `_settle_queue` does not skip them before `repeat_offer` can renew their offer (Sardakk Exotrireme II). It is never stored in `GameState`/saves; `_answering(player_id)` always clears it in a `finally` block and is nested-safe (`nested = player_id in _ANSWER_IN_FLIGHT`, only non-nested exit discards). Separate pytest/fuzz workers are separate processes.
- `src/core/battle_rerolls.py` — `_refresh_after_dice_change` returns after updating dice hits/log/`pending_hits` when `combat.step is CombatStep.TRIGGERS and combat.resume == _RESUME_ASSIGN`, keeping the open after-roll REACTION window and its offers; hit assignment opens with the recomputed hits once the offers resolve (`resume_after_triggers` -> `_open_assign`).
- `tests/test_triggers.py` — new tests: same-event offer joins and skips a responder without offers; different-event offer stays parked; mandatory same-event offer answered before close; 54.2 order in action and agenda phases; open-window settling; suspended REACTION behind a limit window advances/closes on lapse.
- `tests/test_relics.py` — new regression test `test_die_change_keeps_after_roll_reaction_window` (Heart of Ixth die change during `CombatStep.TRIGGERS` keeps the open REACTION window/offer; hit assignment opens after the offer is declined).

### QA

- `uv run pytest -q tests/test_triggers.py tests/test_timing.py tests/test_ruling_coverage.py` — 76 passed.
- `uv run pytest -q tests/test_triggers.py tests/test_timing.py tests/test_ruling_coverage.py tests/test_relics.py tests/test_pax_relics_a.py tests/rulings_general/test_rulings_relics.py` — 326 passed.
- `uv run pytest -q -n auto tests/rulings_general tests/factions` — 3718 passed.
- `uv run ruff check src/core/triggers.py src/core/battle_rerolls.py tests/test_triggers.py tests/test_relics.py` — clean.
- `uv run mypy src/core/triggers.py src/core/battle_rerolls.py tests/test_triggers.py tests/test_relics.py` — clean.
- Fuzz replays (all on final code; ticket commands were extended with the reports' params/rounds because default `mixed` rounds=4 stopped before the recorded stall steps; outputs under `C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715`, never `fuzz_reports/pax/`):
  - `uv run python -m tests.engine.fuzz --content pax --scenario mixed --replay 2 --rounds 8 --until-vp 10 --faction argent --illegal 0.1 --deal-rotation --components --web-data-every 5 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715` — `OK seed=2 mixed players=3 round=8 steps=655` (old stall: round 7, step 584).
  - `uv run python -m tests.engine.fuzz --content pax --scenario mixed --replay 44 --rounds 6 --until-vp 10 --faction keleresa --illegal 0.1 --deal-rotation --components --web-data-every 5 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715` — `OK seed=44 mixed players=6 round=6 steps=909` (old stall: round 5, step 906).
  - `uv run python -m tests.engine.fuzz --content pax --scenario late --replay 84 --rounds 9 --until-vp 10 --faction naalu --illegal 0.1 --deal-rotation --components --web-data-every 5 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0715` — `1 games, 1807 steps, 0 failed` (old stall: round 8, step 1629).
- Skipped: full repo `tests/` run and frontend checks (untouched); no engine changes needed.
- `uv run pytest -q tests/test_tickets.py` — T-0715 itself follows the contract; the suite currently fails only on another worker's untouched `docs/tickets/T-0710-battle-and-invasion-scenes-fit.md` (`status 'in_progress'` with underscore).

### Anti-vacuity

- Triggers join/settle tests — with the fix temporarily reverted (`_join_open_reaction_window` parked without joining/settling; `_open_reaction_window` without `_settle_queue`): `test_same_event_offer_joins_open_window_and_skips_responder_without_offers` failed at `assert window.queue == ["p2", "p3"]` (`['p2']`); `test_mandatory_same_event_offer_is_answered_before_window_closes` failed at `assert window is not None and window.current_responder == "p2"` (`'p1'`); `test_same_event_offers_keep_54_2_order_in_action_and_agenda` failed at `assert window.queue == ["p2", "p3", "p1"]` (`['p2']`); `test_open_window_skips_responders_without_offers_and_closes_empty` failed at `assert state.pending_window.responded == ["p1"]` (`[]`). After restore: all green (76 passed). `test_other_event_offer_stays_parked_behind_open_reaction_window` stayed green throughout (guard, expected).
- Suspended-window test — with the suspended branch removed from `_reaction_window_for_queue`: `test_lapsed_offer_advances_reaction_window_suspended_behind_limit` failed at `assert state.suspended_window is None` (still REACTION `queue=['p1']`). After restore: green (326 passed combined).
- Battle reroll test — with the `CombatStep.TRIGGERS` guard removed: `test_die_change_keeps_after_roll_reaction_window` failed at `assert adjusted.pending_window.queue == ["p2"]` (`['p1']`, exact seed-2/84 corruption). After restore: green (326 passed combined).

### Open questions

None.
