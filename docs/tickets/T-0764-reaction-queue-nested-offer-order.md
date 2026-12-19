---
id: T-0764
title: A same-event offer from a nested trigger joins the REACTION queue in turn order
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When a reaction is resolving and a nested effect gives another player a "when/after" offer for the same event,
that player is asked in the normal turn order (R54.2), not always last.

## Context

- Backlog 2026-12-18, T-0715 review NITs.
- Rules: `docs/rules/R54.md:30` R54.7(b): the owner of a same-event offer "joins the queue in 54.2 order"
  (cites `R_abilities rules-reference/16-17, notes/8.1`). Review said the citation should also include
  `R_abilities rules-reference/18` (agenda/strategy clockwise order). **Before code:** run
  `uv run python -m tests.rulings R_abilities` and read `docs/rules_tirules/R_abilities.md` for
  rules-reference 16-18; if R54.7(b) misses 18, add it (rules fix first, AGENTS.md "Rules discipline").
- Code: `src/core/triggers.py:409-417` `_join_window_queue` appends at the tail
  (`window.queue = [*window.queue, player_id]`); `_join_open_reaction_window` `:426-448`; `_settle_queue`
  `:860-863`.
- `_ANSWER_IN_FLIGHT` is a module-level `set[str]` keyed by player id (`triggers.py:77`, `_answering`
  `:80-89`); review suggested a `ContextVar`. Change it only if it is a small, safe swap; otherwise note it in
  `## Result`.
- Guard: `tests/test_ruling_coverage.py` (`tests/rulings_status.json`).

## Steps

1. `docs/rules/R54.md` - citation fix if the rulings check confirms it.
2. `src/core/triggers.py` - `_join_window_queue` inserts the player among the not-yet-asked responders at
   their 54.2 position (the order the window was built with), not at the tail; already-asked players are not
   asked again.
3. `src/core/triggers.py` - optional `ContextVar` for `_ANSWER_IN_FLIGHT` (see Context).
4. The existing triggers/reaction test module (`rg -ln "_join_open_reaction_window|join.*queue" tests`) - a
   nested fire adds an offer for a player who sits before the remaining responders in 54.2 order; they are
   asked before them.

## Done when

- Test passes; reverting step 2 makes it fail (anti-vacuity). Reaction / timing tests stay green.

## QA

```bash
uv run python -m tests.rulings R_abilities
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
uv run pytest -q -n auto -k "trigger or reaction or timing" tests --ignore=tests/engine
uv run ruff check src/core/triggers.py
uv run mypy src/core/triggers.py
```

## Out of scope

- Window types other than REACTION; frontend.

## Result

### Changed files

- `docs/rules/R54.md` â€” 54.7(b) citation now `R_abilities rules-reference/16-18, notes/8.1` (added 18 after the rulings check confirmed it is the strategy/agenda clockwise order).
- `src/core/triggers.py`:
  - `_join_window_queue` now takes `state` and inserts each new player among the not-yet-asked responders in `resolution_order` (54.2) position instead of appending at the tail; a responder already in the remaining tail keeps their place, and a player already asked (`responded` / before the cursor) is not queued again.
  - `offer_new_source` uses the same `_join_window_queue` helper instead of its own tail append.
  - `_ANSWER_IN_FLIGHT` is now a `ContextVar[frozenset[str]]` (small, safe swap); `_answering` sets/resets a token and `_settle_queue` checks `.get()`.
  - Updated the 54.7(b) citation in the touched docstrings to `rules-reference/16-18`.
- `tests/test_triggers.py` â€” added `test_nested_same_event_offer_joins_queue_in_54_2_order` and `test_same_event_offer_for_already_asked_player_does_not_requeue_them`.

### QA

- `uv run python -m tests.rulings R_abilities` â€” confirmed rules-reference/16 (once per event), /17 (action phase initiative from active player), /18 (strategy/agenda clockwise from speaker), notes/8.1; R54.7(b) was missing /18 and is now fixed.
- `uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py` â€” 16 passed.
- `uv run pytest -q -n auto -k "trigger or reaction or timing" tests --ignore=tests/engine` â€” 587 passed.
- `uv run pytest -q tests/test_triggers.py` â€” 49 passed.
- `uv run ruff check src/core/triggers.py` â€” All checks passed.
- `uv run mypy src/core/triggers.py` â€” Success: no issues found.
- Skipped: e2e / fuzz / arena / full suite (out of scope per ticket); `tests/rulings_status.json` untouched.

### Anti-vacuity

- Reverted step 2 only (restored the old tail append inside `_join_window_queue`) via edit tool:
  - `test_nested_same_event_offer_joins_queue_in_54_2_order` failed at `tests/test_triggers.py:710` â€” `assert nested_window.queue == ["p1", "p2", "p3"]` got `['p1', 'p3', 'p2']`.
  - `test_same_event_offer_for_already_asked_player_does_not_requeue_them` failed at `tests/test_triggers.py:735` â€” `assert window.queue == ["p1", "p3"]` got `['p1', 'p3', 'p1']`.
- Restored step 2: both tests pass (`2 passed`), full `tests/test_triggers.py` 49 passed.

### Open questions

None.

### Attempt 2

Rework after Ponytail review (Must 1-3, Should 3, addendum): already-asked players are re-queued at the tail (resolver-rotated order, never dropped); insertion never leapfrogs the current responder and wraps before-current ranks behind the remaining first-round segment; wrapped tails are bounded to the first-round segment; `_ANSWER_IN_FLIGHT` `ContextVar` kept per the addendum correction.

#### Changed files (Attempt 2)

- `docs/rules/R54.md` â€” 54.7(b) now also states an already-asked player who gets a new offer joins the tail in resolution order from the resolver; citation includes `notes/1, notes/8.1, notes/8.4` (plus `rules-reference/16-18`).
- `src/core/triggers.py` â€” `_join_window_queue` now: inserts new responders after the current responder (search excludes the in-flight current responder, wraps before-current ranks behind the first-round segment), stops the rank search at the first rank drop so wrapped rounds (from `_advance_window` / `_reopen_for_decliners`) are not leapfrogged, and appends already-asked players at the queue tail in resolver-rotated order (`_ANSWER_IN_FLIGHT` resolver, like `_reopen_for_decliners`) instead of dropping their live offers. Docstring cites `R_abilities notes/1`, `notes/8.4`, `notes/8.1`, `rules-reference/16-18`. `_ANSWER_IN_FLIGHT` stays `ContextVar[frozenset[str]]`.
- `tests/test_triggers.py` â€” updated docstring `tests/test_triggers.py:647` to `rules-reference/16-18`; renamed/extended already-asked test through p3's and p1's answer asserting `pending_offers == []` when the window closes; added before-current wraparound test (`queue [p2,p3]`, p2 resolving, nested offer p1 â†’ `p2â†’p3â†’p1`, p2 responded/advanced); added p4 interleave-to-back + wrapped-tail boundary test; added agenda-phase (speaker clockwise) nested join test.

#### QA (Attempt 2)

- `uv run pytest -q tests/test_triggers.py tests/test_ruling_coverage.py tests/test_tickets.py` â€” 68 passed (re-ran `tests/test_tickets.py` after this Result edit: 6 passed).
- `uv run pytest -q -n auto -k "trigger or reaction or timing" tests --ignore=tests/engine` â€” 592 passed.
- `uv run ruff check src/core/triggers.py tests/test_triggers.py` â€” All checks passed.
- `uv run mypy src/core/triggers.py tests/test_triggers.py` â€” Success: no issues found.
- Skipped: e2e / fuzz / arena / full suite (out of scope); `tests/rulings_status.json` untouched.

#### Anti-vacuity (Attempt 2)

- Must 1 (already-asked requeue): temporarily reverted the already-asked append to the old skip â€” `test_same_event_offer_for_already_asked_player_requeues_at_tail` failed at `tests/test_triggers.py:736` (`assert window.queue == ["p1", "p3", "p1"]` got `['p1', 'p3']`). Restored: green.
- Must 2 (no leapfrog of current responder): temporarily reverted insertion to the old whole-tail linear search â€” `test_nested_offer_for_before_current_responder_wraps_to_tail` failed at `tests/test_triggers.py:783` (`assert nested_window.queue == ["p2", "p3", "p1"]` got `['p1', 'p2', 'p3']`), and `test_p4_interleave_to_back_and_nested_offer_before_wrapped_tail` failed at `tests/test_triggers.py:838` (got `['p4', 'p1', 'p2', 'p4']`). Restored: green.
- Should 3 (wrapped-tail boundary): temporarily removed the first-round segment stop (`segment_len = len(rest)`) â€” `test_p4_interleave_to_back_and_nested_offer_before_wrapped_tail` failed at `tests/test_triggers.py:838` (`assert wrapped.queue == ["p4", "p2", "p1", "p4"]` got `['p4', 'p2', 'p4', 'p1']`, landing in round two). Restored: green.
- Final restored state: `tests/test_triggers.py` 52 passed; combined ticket QA 68 passed; broad `-k` suite 592 passed; ruff/mypy clean.

#### Open questions (Attempt 2)

None.
