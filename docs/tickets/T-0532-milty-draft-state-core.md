---
id: T-0532
title: Milty draft state in core - faction pool, bans, snake picks, bot picks, map assembly
status: done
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

## Result

Changed files:

- `+src/core/milty_draft.py` - `draw_factions` / `reroll_factions` (count, +6 with bans, via
  `faction_deal.deal_offers` so families/mentor/equal family weight match the draw-two deal;
  `faction_deal.py` itself untouched - `playable_faction_ids`, `validate_pool`, `deal_offers`
  were already public, no rename needed), frozen `MiltyDraft` (`slices`, `factions`,
  `bans_enabled`, `phase`, `order`, `banned` as `(seat, faction)` pairs in ban order,
  `picks` as one `SeatPicks` per seat, `history` of `DraftAction`) with strict camelCase
  `to_dict` / `from_dict` (unknown/missing keys refused by name; JSON round-trips exactly),
  `create_draft` / `new_draft` (rejects any seat count other than 6), `start`,
  `current_turn`, `legal_actions` (-> `LegalActions`), `ban`, `pick`, `bot_action`
  (random legal via injected RNG), `remaining_factions`, `result` -> `SeatResult`
  (`seat`, `faction_id`, `home_position`, `slice_index`, `position`), `speaker_seat`
  (position 1), and `assemble_map_string(draft, slices=None)` (36 tokens, homes `"0"`,
  slice tiles on `slice_positions(home)`, usable mid-draft as the live preview).
  All transitions return a new draft; illegal actions raise `ValueError`. Core takes the
  acting seat explicitly, so the API can let the host pick for any seat; picks are keyed
  by seat, so a changing occupant keeps them.
- `+tests/test_milty_draft.py` - 20 tests: faction draw (count/+6, unique families,
  mentor rule, restricted pool, too few), full ban+snake draft (6 bans in order, exactly
  `faction count` remain, 18 snake picks, position 1 -> `301` + speaker), illegal actions
  (wrong seat, taken slice/faction/position, second pick of a kind, banned/non-pool
  faction, start twice, result before done, non-6 seats), deterministic bot draft,
  map string (36 tokens, homes `"0"`, position-2 slice on `slice_positions("304")`,
  `build_grid_from_map_string` accepts it), JSON/`to_dict` round-trips (waiting, mid-draft,
  done) and strict rejection of partial/corrupt dicts.
- This ticket file (status + Result). No other files touched; no `faction_deal.py` change.

QA (targeted only, as instructed):

- `uv run pytest -q tests/test_milty_draft.py tests/test_faction_deal.py` -> 49 passed.
- `uv run ruff check src/core/milty_draft.py tests/test_milty_draft.py` -> all checks passed.
- `uv run mypy src/core/milty_draft.py tests/test_milty_draft.py` -> no issues found.
- Skipped: full suite (parallel builders; orchestrator runs it), frontend QA (no frontend touched).

### Anti-vacuity

- Snake sabotage: `_snake_order` temporarily changed to `order + order + order` (second
  round not reversed). `test_full_draft_with_bans_snake_order_and_result` and
  `test_bot_draft_finishes_and_is_deterministic` failed:
  `At index 12 diff: (2, 'pick') != (3, 'pick')` (bot test) - 2 failed. Restored; green.
- Same-kind sabotage: the `seat_picks.has(kind)` guard in `pick` temporarily disabled.
  `test_pick_illegal_out_of_turn_taken_same_kind_twice_and_banned` failed with
  `Failed: DID NOT RAISE ValueError` at the "already has a slice" assertion. Restored;
  the full targeted run above passes (49 passed).

Open questions: none. Note for T-0534: `MiltyDraft.from_dict` refuses partial/old dicts
with a named `ValueError` (no silent half-loading), and drafts should be built via
`create_draft` / `start` / `from_dict` rather than hand-assembled `picks` dicts.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (same files, still uncommitted):

- **History replay validation (`__post_init__`)**: `_validate_history_prefix` replays the
  recorded history from a fresh start and requires the stored `phase`, `banned` and
  `picks` to equal the replay exactly - bans in draft order, then picks following the
  snake with one new kind per pick (taken/banned/duplicate values refused step by step).
  Empty history is only legal for a fresh `waiting` draft. Corrupt dicts now raise a
  named `ValueError` on load/direct construction instead of soft-locking later.
  `bot_action` also raises `ValueError` (not `IndexError`) if no legal option exists.
- **Version key**: `to_dict` writes `"version": 1` (`DRAFT_SCHEMA_VERSION`, also a
  `MiltyDraft.version` field validated in `__post_init__`). Choice documented in code:
  a **missing** version is accepted as version 1 (drafts from before the key existed);
  any other version is refused. A future bump must migrate old dicts or reset the
  pre-game lobby draft (noted for T-0534).
- **Nits**: `_normalised_history` range-checks `seat` (0..5) for direct construction;
  `create_draft(None, ...)` / `create_draft(..., None, ...)` raise `ValueError` via the
  normalisers instead of `TypeError`; map-string tests are non-circular - the output is
  parsed with `parse_map_string` and every position 1..6 asserts its slice tiles on
  `slice_positions(home)`.
- New tests (+3): `test_from_dict_rejects_history_that_is_not_a_legal_prefix` (the three
  corrupt cases: first two snake seats complete with only a start entry; all picks
  complete with `phase="picking"`; bans out of order - stored order reversed and history
  seats swapped), `test_version_key_round_trip_missing_version_and_future_version`
  (round-trip incl. key, missing -> 1, version 2 / `"1"` refused),
  `test_direct_history_seat_range_and_create_draft_none_inputs`.

QA (targeted only):

- `uv run pytest -q tests/test_milty_draft.py tests/test_faction_deal.py` -> 52 passed.
- `uv run ruff check src/core/milty_draft.py tests/test_milty_draft.py` -> all checks passed.
- `uv run mypy src/core/milty_draft.py tests/test_milty_draft.py` -> no issues found.
- Skipped: full suite (parallel builders), frontend QA (no frontend touched).

Anti-vacuity (attempt 2):

- Replay sabotage: `_validate_history_prefix` temporarily short-circuited with an early
  `return`. `test_from_dict_rejects_history_that_is_not_a_legal_prefix` failed with
  `Failed: DID NOT RAISE ValueError` (case 1). Restored; green.
- Version sabotage: both version equality checks (`__post_init__`, `from_dict`)
  temporarily disabled. `test_version_key_round_trip_missing_version_and_future_version`
  failed with `Failed: DID NOT RAISE ValueError` at the version-2 assertion. Restored;
  the targeted run above passes again (52 passed).
