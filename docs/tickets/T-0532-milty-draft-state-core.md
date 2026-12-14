---
id: T-0532
title: Milty draft state in core - faction pool, bans, snake picks, bot picks, map assembly
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

The engine runs a Milty draft for 6 seats from accepted slices and factions: it draws the draft order, runs the ban
round (optional), the 18-pick snake of slice / faction / position, makes random legal picks for bot seats, and at the
end returns each seat's faction and home position, the speaker and the assembled map string. Pure `core`, serialisable,
seedable - the lobby (T-0533) stores it in the lobby draft and calls it.

## Context

- Rules: `docs/rules/R44.md` §44.5d (T-0530) - factions (count, +6 with bans, families), start draft, bans, snake,
  position -> home, who picks, bots random legal, draft complete.
- Slices: `src/core/milty_slices.py` (T-0531) - `slice_positions(home)`, slice tuples of 5 tile ids.
- Faction pool helpers to reuse (families, mentor rule, seeded RNG): `src/core/faction_deal.py:36-42`
  (`playable_faction_ids`), `:62-105` (`validate_pool`), `:108-179` (`deal_offers`). Factions in the pool use the same
  family representation as `deal_offers`; a picked faction resolves to a concrete id the same way the draw-two pick
  does today (read T-0511's result in `docs/tickets/QUEUE.md` row T-0511).
- Homes in order: `301, 304, 307, 310, 313, 316` (`src/core/home_slots.py:18-25`); `new_game.AUTO_SLOT_ORDER`
  `src/core/new_game.py:74-76` uses the same order. Map string format: `src/core/map_string.py:1-8`; 36 tokens for
  rings 1-3, `"0"` on a home corner = empty home slot (`:104-116`); `DEFAULT_MAP_STRING` `new_game.py:66-69`.
- `create_game` already takes an explicit `home_position` per player (`src/core/new_game.py:269-273`,
  `validate_home_position:476-490`) and a `speaker_index` in seating order (`:297-309`) - the draft result feeds these.
- No `time` / global random in `core`; RNG passed in.

## Steps

1. `+src/core/milty_draft.py`:
   - `draw_factions(registry, rng, count, bans: bool, pool: list[str] | None) -> list[str]` (count + 6 with bans,
     families / mentor as `faction_deal`; too few -> `ValueError`); `reroll_factions` = the same call.
   - `MiltyDraft` frozen dataclass: `slices`, `factions`, `bans_enabled`, `phase` (`waiting` | `banning` | `picking`
     | `done`), `order` (seat indices), `banned` (seat -> faction), `picks` (seat -> {slice, faction, position}),
     `history` (ordered actions) + `to_dict` / `from_dict` (camelCase, strict).
   - `start(draft, rng) -> MiltyDraft` (only from `waiting`; random permutation of seats 0-5; phase `banning` or
     `picking`).
   - `current_turn(draft) -> (seat, "ban" | "pick") | None`; snake = order + reversed(order) + order.
   - `legal_actions(draft, seat)`; `ban(draft, seat, faction)`; `pick(draft, seat, kind, value)` - illegal (wrong seat,
     wrong phase, taken item, kind already held, banned faction) -> `ValueError`.
   - `bot_action(draft, seat, rng)` - a random legal ban / pick.
   - `result(draft) -> list[SeatResult(faction_id, home_position, slice_index, position)]` + `speaker_seat(draft)`
     (holder of position 1) - only in `done`.
   - `assemble_map_string(draft, slices) -> str` - 36 tokens, homes `"0"`, each seat's slice tiles on
     `slice_positions(home of its position)`; positions of unpicked slices stay `"0"` (used by the live map preview
     before the end too).
2. `+tests/test_milty_draft.py`:
   - full draft with bans: 6 bans in order, 18 picks in snake order, every seat ends with one slice, faction, position;
     banned factions cannot be picked; position 1 -> home `301` and speaker.
   - illegal: out of turn, same kind twice, taken slice, banned faction, start twice -> `ValueError`.
   - bots: a draft where all seats act through `bot_action` with a fixed seed finishes and is deterministic.
   - map string: 36 tokens, homes `"0"`, a seat at position 2 with slice k puts slice k tiles on
     `slice_positions("304")`; `build_grid_from_map_string` accepts it.
   - `draw_factions`: count + 6 with bans, unique families, respects a restricted pool, raises when too few.
   - `to_dict` / `from_dict` round-trip mid-draft.

## Done when

- A whole Milty draft can be driven through the functions above and yields players with faction + home position, the
  speaker seat and a valid map string.
- Tests green; ruff and mypy clean.
- Anti-vacuity: reversing the second snake round or allowing a second pick of the same kind fails a test.

## QA

```bash
uv run pytest -q tests/test_milty_draft.py tests/test_faction_deal.py
uv run ruff check src/core/milty_draft.py tests/test_milty_draft.py
uv run mypy src/core/milty_draft.py tests/test_milty_draft.py
```

## Out of scope

- HTTP, lobby draft storage, `/game/new` (T-0533); any frontend.
- `src/core/faction_deal.py` behaviour (import only; if a helper must become public, a one-line rename with its
  callers is allowed - list it in the Result).
- Undo of a pick, timers, colour draft.
