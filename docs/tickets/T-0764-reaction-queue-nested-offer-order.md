---
id: T-0764
title: A same-event offer from a nested trigger joins the REACTION queue in turn order
status: open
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
