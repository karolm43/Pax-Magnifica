---
id: T-0715
title: An offer for the open REACTION window's event joins its queue; responders without offers are skipped (PAX fuzz stalls)
status: open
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
