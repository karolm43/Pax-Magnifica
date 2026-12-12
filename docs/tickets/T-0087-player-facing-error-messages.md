---
id: T-0087
title: Rule errors a player sees name things, not internal ids
status: done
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

## Result

Wording only; no legality changed anywhere. Every rewritten message is a full
sentence ending with a period, checked against the humanizer register (plain
words, the player as the subject where they act, no dashes).

Changed files:

- New `src/core/messages.py`: `player_name` (faction and colour, plain fallback
  for strangers), `action_card_name`, `system_name`, and the canonical
  `UNKNOWN_PLAYER_MESSAGE` ("That player is not in this game.").
- The `Unknown player` family: 69 raise/return sites in 43 `src/core` files now
  raise the canonical message with no raw id, plus the router `detail=` forms
  in boosts, flow, strategy and network (and the plural form in network).
- Listed sites: `visibility` (no `fill_hidden:` prefix and no reprs),
  `agenda_phase` vote turn and waiting player, `board_edit` (unit type and
  leader state), `space_cannon` (target and turn names), `card_draw` and
  `action_cards`/`hold_rewind` (action card names from the registry instead
  of card ids), `command_tokens` (player and system names, plain pool
  wording), `extra_dice`, `expeditions` (slice, Thunder's Edge placement,
  tie leaders named), `card_hold` (second person), `error_text` validation
  flattening. The same guard then caught the identical card-id and
  command-token-pool wordings in `objective_payment`, `retreat`,
  `hooks/reactions_misc` and `hooks/reactions_invasion`; those six lines were
  fixed too. Routers: `window` (window type), `tactical` (step), `game`
  (faction) and `relics` (relic) detail strings no longer echo the raw value.
- Tests: new `tests/test_messages.py` (helper, real triggers for the agenda,
  card, command-token, visibility, board-edit, extra-dice and window-router
  messages, and a guard that no raise/detail line in `src/core` or the
  routers carries the old wordings). Message assertions updated, not
  deleted, in test_agenda_phase neighbours: test_chat, test_command_tokens_exhaust,
  test_central_tech_cards, test_economy, test_error_text, test_reaction_window,
  test_reactions_misc, test_space_cannon, test_strategic_action,
  test_strategy_phase, test_thunders_edge, test_transaction, test_triggers,
  test_visibility, test_window_api, and rulings cannon/legendary/objectives.

Guard note: a blanket ban on `f"...{player_id}..."` in `src/core` is too
noisy (many non-listed files still interpolate known player ids, which
`error_text.humanize` rewrites at the API boundary), so the guard bans the
specific audited wordings instead.

QA:

- `uv run pytest -q tests/test_messages.py` — 13 passed.
- Targeted batch (messages, error_text, visibility, agenda, command tokens,
  thunders_edge, economy, transaction, strategy, triggers, window API,
  space cannon, chat, reaction window, reactions misc, rulings cannon/
  legendary/objectives) — passed after the wording assertions were updated.
- `uv run ruff check src tests` — all checks passed.
- `uv run mypy src tests` — success, no issues in 838 files.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` —
  10652 passed, 112 skipped, 19 xfailed, 16 failed. The 16 failures are not
  wording assertions: they are behaviour failures in the parallel builder's
  uncommitted flow work in this tree (start-of-turn reaction pause blocking
  `/promissory/play`, `/phase/next` and note playability in the hacan,
  mentak, empyrean, yssaril, xxcha, ghost and pax flow tests, missing Spy Net
  offers, the Creuss token and Ragh dock outcomes) plus
  `test_pax_literal_guard` counting literals in
  `src/core/hooks/promissory_pax.py`, which this ticket did not touch.
  Sampled failures show the pause detail or state assertions, never an old
  message text. `tests/engine` was not run, per the ticket QA command.

### Anti-vacuity

Reverted one hunk in `src/core/card_draw.py` (`discard_specific_action_cards`
back to `f"You do not have the action card {card_id}."`) by editing that file,
then ran the two affected tests:

- `test_missing_action_card_names_the_card` failed at its assertion
  (`assert 'You do not have the action card sabo1.' == 'You do not have
  Sabotage in your hand.'`, test_messages.py line 93).
- `test_no_old_error_wording_in_raise_lines` failed with offender
  `src/core/card_draw.py:351: the action card {card_id}`.

Restored the hunk; `tests/test_messages.py` green again (13 passed).

Open questions: none. The 16 full-suite failures above belong to the parallel
flow work in the same tree and need that builder's test updates, not wording
changes here.
