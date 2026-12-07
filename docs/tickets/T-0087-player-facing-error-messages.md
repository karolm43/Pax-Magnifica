---
id: T-0087
title: Rule errors a player sees name things, not internal ids
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

When the engine refuses an action (HTTP 422), the message the player reads uses faction/player names, card names and
system names, never raw ids (`p2`, `card_id`, `asyncId`, `target_id`), function names or Python reprs, and every
message ends the same way.

## Context

- **Style gate (user decision 2026-12-07):** every rewritten message is checked with the `humanizer` skill
  (`.agents/skills/humanizer/SKILL.md`, neutral technical register): plain words, active voice with the player as
  the subject, no dashes, no stock AI words, no staged run-ups. The message says what is wrong and, when the
  player can fix it, what to do.
- Audit 2026-12-05: ~120 `raise ValueError` sites sampled in `src/core/`, routers pass `detail=str(exc)`
  (e.g. `src/api/routers/board.py:36`). ~100 are fine. Worst: `visibility.py:343` ("fill_hidden: unknown player
  'p1'."), `agenda_phase.py:288` ("It is not p2's turn to vote (now: p1)."), `board_edit.py:47` ("Unknown asyncId"),
  `space_cannon.py:801`, `card_draw.py:152` (card id instead of name), `command_tokens.py:134` (player id + system
  position), `extra_dice.py:81`, `expeditions.py:130,192,195,300` ("slice", list repr), `card_hold.py:293,344`,
  `routers/window.py:56`. `Unknown player: {id}` appears in ~30 files with and without a final period.
- Messages must stay English. Names come from the registry/state (no hardcoded card or faction names).
- Do not change which actions are legal; only the text. Tests that assert on message text may need updating.

## Steps

1. A small helper in `src/core/` (e.g. `core/messages.py`) that turns a player id, card id or system position into a
   display name from state/registry; reuse an existing name helper if one exists (check `core/activity.py`).
2. Rewrite the listed messages and the `Unknown player` family; one style: full sentence, final period.
3. `+tests/test_messages.py` (new): the helper; a handful of rewritten messages contain no `p1`-style id; a guard that
   greps `src/core` for `f"...{player_id}..."`-style ids in `ValueError` messages is optional — report if too noisy.

## Done when

- The listed sites read as plain sentences with names; `Unknown player` has one form.
- Full non-engine suite green (message-text assertions updated, not deleted).

## QA

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Frontend, card texts (T-0088), legality changes, `src/core/variants.py` while T-0076/T-0077 run.
