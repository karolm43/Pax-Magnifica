---
id: T-0245
title: PAX each drawn Shard of the Throne copy keeps its own name and lore in the game
status: done
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

In a PAX game, a player who holds Shard of the Throne copies sees each copy as its own card - "Shard of the Throne
(1)", "(2)", "(3)" with that copy's lore - in their relics, the detail card, the reveal scene and the Activity feed.
When a copy moves to another player (planet taken), that exact copy moves. Rules do not change: every copy is still
the same `shard` relic for victory points, votes and transfer.

## Context

- User decision 2026-12-08 (after T-0243): yes, drawn copies keep their own lore.
- State keeps ONE relic id `shard` repeated (T-0121, `docs/tickets/T-0121-pax-relics-b.md:86-93`) so every hook
  works (`src/core/hooks/relics_passive.py:128-179`, `src/core/relics.py:41-57, 175-207, 280-311, 357-387`). Do NOT
  change that.
- Design: an extra display-only identity for repeated relics - e.g. `PlayerState.relic_copies: dict[str, list[int]]`
  (copy numbers held per repeated relic id) plus the deck's copy order, maintained only inside the central relic
  functions (gain / draw / transfer / lose / purge in `src/core/relics.py`), never by card code. Draw takes the next
  copy number; transfer moves one copy (the lowest number unless an effect names one); losing/purging removes one.
  Web-data exposes the copy numbers; the frontend maps `shard` + copy n to the lore id `absol_shardofthethrone<n>`
  (data from `assets/config/pax.json` `repeat_relic` and the three asset entries `assets/data/relics/absol.json:84-108`,
  lore `frontend/src/entities/lore/cardLore.ts:848-850`). Official games: no copy numbers, unchanged.
- Saves: add a `save_migrations` step (old saves: copies numbered 1..N in hand order).
- Requires T-0243 `review` or `done` (shares the per-copy id mapping); otherwise stop.

## Steps

1. `game_state.py` field + `relics.py` central maintenance + save migration.
2. Web-data: copy numbers per player; Activity facts for gain/transfer carry the copy number.
3. Frontend: relic chip, detail card, reveal scene, Activity line resolve name suffix and lore per copy.
4. Tests: draw two copies → (1) and (2); transfer moves one copy, the other stays; VP/votes unchanged; save
   migration; vitest for the chip/detail lore per copy.

## Done when

- Two held copies show two different names and lores; the moved copy is the one shown at the new owner.

## QA

```bash
uv run pytest -q tests/test_relics.py tests/test_pax_relic_immunity.py tests/test_save_migrations.py tests/test_activity.py tests/test_web_data.py tests/test_tickets.py
uv run ruff check src/core/relics.py src/core/game_state.py src/api
uv run mypy src/core/relics.py src/core/game_state.py src/api
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains src/entities src/shared
npx vitest --run src/domains/cards src/domains/ActivityPanel src/entities
```

If a named test file or folder does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- Any rules change; visual redesign.

## Result

### Changed files

Backend:
- `src/core/game_state.py` — new display-only fields: `PlayerState.relic_copies`
  (`{relic id: [copy number, ...]}` in hand order) and `DecksState.relic_copy_queue`
  (copy numbers of a repeated relic still in the deck, in draw order). The relic id in
  `relics` / `relic_deck` is unchanged.
- `src/core/relics.py` — one place maintains the numbers: `ensure_relic_deck` numbers every
  physical copy 1..N (hands first, players by id, then the deck; existing numbers are kept)
  and seeds the shuffled queue; `draw_relic` takes the next number and writes it into the
  reveal (`state.relic_reveal["copy"]`); `_remove` returns/pops the number (lowest, no effect
  names a copy) and `transfer` hands exactly that number to the receiver; purge/detach/place
  drop it. A deck changed outside the central draw (God-Mode, deck browser) falls back to the
  next free number while the manifest still says the relic repeats.
- `src/core/save_migrations.py` — `CURRENT_SAVE_VERSION` 2, step `number_relic_copies`
  (1→2): repeated ids numbered by the one shared rule, hands first, then the deck, the discard
  and the out-of-play cards; official saves untouched.
- `src/core/board_edit.py` — a God-Mode hand edit resyncs copy numbers through the same rule
  (stale numbers dropped, stolen cards' numbers freed, new copies numbered).
- `src/core/activity.py` — `ActivityFact.copy_number`; relic gained/lost facts are now
  multiset diffs (the second copy of a repeated relic is visible) and carry the copy number,
  so a transfer shows the same number at both ends.
- `src/core/visibility.py` — `project_strict` clears `relic_copy_queue` (last-row-ending
  neighbour: it would reveal how many copies remain in the hidden deck).
- `src/api/web_players.py` — `playerData[].relicCopies` (only non-empty entries).

Frontend:
- `frontend/src/entities/lookup/relics.ts` — `getRelicCopyData(relicId, copyNumber)` maps
  the number to the display-only copy id in `/variant-data.relic_copies` and returns that
  copy's name, text and lore; falls back to the base card (official game, no number, unknown
  number).
- `.../player/components/Relic/Relic.tsx`, `RelicCard.tsx` — optional `copyNumber`; the
  detail card keeps the game id for the PAX mark.
- `.../player/components/PlayerCardShared/ObjectivesRack.tsx` (+ `PlayerCardDeck`,
  `PlayerCardSidebar`, `PlayerDeckRow`, `TablePanels`) — optional `relicCopies`; the n-th
  occurrence of a relic in `relics` gets the n-th number.
- `frontend/src/domains/relics/RelicRevealScene.tsx` — `reveal.copy`.
- `.../ActivityPanel/describeActivity.tsx` — `fact.copy_number` names the physical copy.
- `frontend/src/api/boardQueries.ts`, `frontend/src/entities/data/types.ts` — `copy_number`,
  `PlayerData.relicCopies`, `RelicReveal.copy`.

Tests:
- `tests/test_relics.py` — 5 new (draw two numbered copies + reveal, transfer moves the same
  number and VP/votes stay per copy, purge removes one number, official game has none,
  God-Mode resync).
- `tests/test_save_migrations.py` — 3 new (v1 PAX save numbered hand-then-deck; discard and
  out-of-play copies counted; official save untouched).
- `tests/test_web_data.py` — 2 new (`relicCopies` serialised, empty without copies).
- `tests/test_activity.py` — 2 new (second copy's gain fact, transfer names one copy).
- New frontend: `frontend/src/entities/lookup/relics.test.ts`,
  `.../player/components/Relic/Relic.test.tsx`,
  `frontend/src/domains/relics/RelicRevealScene.test.tsx`,
  `.../PlayerCardShared/ObjectivesRack.test.tsx`; extended
  `.../ActivityPanel/describeActivity.relics.test.tsx`.

### QA (run in this session)

- `uv run pytest -q tests/test_relics.py tests/test_pax_relic_immunity.py
  tests/test_save_migrations.py tests/test_activity.py tests/test_web_data.py
  tests/test_tickets.py` — 289 passed.
- `uv run ruff check src/core/relics.py src/core/game_state.py src/api` — clean (also with
  `--no-cache` on activity/visibility/save_migrations and the four test files).
- `uv run mypy src/core/relics.py src/core/game_state.py src/api` — clean; mypy on the four
  test files — clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains src/entities src/shared` — clean.
- `npx vitest --run src/domains/cards src/domains/game-shell/components/ActivityPanel
  src/entities` — 238 passed, 51 files. (There is no `src/domains/ActivityPanel`; the panel
  lives in `src/domains/game-shell/components/ActivityPanel`.)
- Extra: `npx vitest --run src/domains/player/components/Relic src/domains/relics` — 246
  passed over 54 files together with the folders above.

Skipped: the full suite and `tests/engine/` (slow, unrelated — the copy numbers are not a
card place, so simulation accounting is untouched); `npm run build` (no imports or assets
changed).

### Anti-vacuity

1. Backend: `_take_copy_number` forced to `None`, the receiver's number dropped from
   `transfer`, `copy_number=None` in the facts, `relicCopies` renamed, the 1→2 step made an
   identity:
   - `test_pax_shard_draws_number_the_physical_copies` — `KeyError: 'shard'`
     (`tests/test_relics.py:675`).
   - `test_pax_shard_transfer_moves_exactly_one_numbered_copy` — assert {} == {'shard': [1]}
     (`tests/test_relics.py:698`).
   - `test_second_shard_copy_is_its_own_gain_fact_with_a_copy_number` — [('shard', None)]
     vs [('shard', 3)] (`tests/test_activity.py:1050`).
   - `test_shard_transfer_names_the_same_copy_at_both_ends` — ('p1','shard','lost',None)
     vs (...,2) (`tests/test_activity.py:1069`).
   - `test_web_data_serialises_relic_copy_numbers` /
     `..._has_no_relic_copy_numbers_without_copies` — `KeyError: 'relicCopies'`.
   - `test_migration_numbers_shard_copies_in_hand_then_deck_order` —
     `KeyError: 'relic_copies'` (`tests/test_save_migrations.py:107`).
   Restored, reran: 289 passed.
2. Frontend: `getRelicCopyData` returned the base card for every number:
   - `relics.test.ts` — expected ['Shard of the Throne', …] to deeply equal
     ['Shard of the Throne (1)', …].
   - `Relic.test.tsx` — 2 failed (chip name, detail lore); `RelicRevealScene.test.tsx` — 1
     failed; `describeActivity.relics.test.tsx` — 1 failed.
   Restored, reran: 13 passed.

### Follow-up after review

- Reflowed this ticket's `src/core/activity.py` hunks to ≤88 characters (the `copy_number`
  field comment, the multiset comments, and the two long copy-difference expressions, now a
  small `_copy_counter()` helper). Only my lines were touched; the file already used ≤100 and
  the reflow keeps it clean under a stricter reading too.
- `uv run ruff check src/core/activity.py` — clean; `uv run ruff check src/core` — clean.
- `uv run pytest -q tests/test_activity.py` — 111 passed. The full ticket list is now
  291 passed plus one unrelated failure in `test_tickets.py` (a new `T-0247` ticket from a
  parallel session names a file its `## Steps` does not mark as created; not this ticket).
- Pure formatting refactor: no behaviour change, so no new anti-vacuity run; the same tests
  stayed green.

### Review findings (second pass)

1. **God-Mode `board_edit._set_player_relics`** — the edited hand (and any player a card was
   taken from) is resynced with the same numbering rule: held numbers that still fit stay,
   stale numbers go, a newly taken copy gets the lowest free number. `totals` is counted
   before the edit moves cards (hands, deck, discard, purged, out of play) and a relic the
   game already numbers stays repeated. Test: `test_god_mode_relic_edit_resyncs_copy_numbers`
   (`tests/test_relics.py`).
2+3. **Save migration** — counts `relic_discard` and each player's `placed_relics` too, and
   the ordering now lives in ONE place, `relics.number_copy_places()` (hands by player id,
   then deck, discard, out of play), called by `ensure_relic_deck`, the migration and the
   God-Mode resync - no duplicated rule. Tests:
   `test_migration_numbers_shard_copies_in_hand_then_deck_order`,
   `test_migration_counts_a_discard_and_an_out_of_play_copy`.
4. **`visibility.fill_hidden`** — documented why the empty `relic_copy_queue` is safe (the
   queue is draw order, not a card place; a projection is never drawn from, and the central
   draw falls back to the lowest free number). Simpler than inventing an order.
5. **1-copy PAX showing "(1)"** — kept, per the review (T-0243 now shows it too).
6. **ObjectivesRack pairing** — copy numbers are kept ascending on every write
   (`_add_copy_number`), so the n-th occurrence in `PlayerState.relics` is the n-th number and
   `_pop_copy_number` (lowest) removes the same occurrence `_remove` takes (first). Tests: the
   transfer test now receives a lower number into a higher-numbered hand and asserts
   `[1, 3]`; new `ObjectivesRack.test.tsx` (n-th occurrence ↔ n-th number, plain card without
   numbers).
7. **`relicCopies`** — omitted from `playerData` when the player holds no numbered copy, as
   the type comment says; `test_web_data_has_no_relic_copy_numbers_without_copies` asserts
   the key is absent.

QA for this pass:
- `uv run pytest -q tests/test_relics.py tests/test_pax_relic_immunity.py
  tests/test_save_migrations.py tests/test_activity.py tests/test_web_data.py
  tests/test_tickets.py` — 300 passed.
- `uv run ruff check src/core` and the touched test files — clean; `uv run mypy
  src/core/relics.py src/core/game_state.py src/core/board_edit.py
  src/core/save_migrations.py src/core/visibility.py src/api` — clean; mypy on the three
  touched test files — clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors; `npx eslint` on every
  changed frontend file (Relic, ObjectivesRack + test, the four rack call sites, relics lookup,
  describeActivity, types, boardQueries) — clean.
- `npx vitest --run src/domains/cards src/domains/game-shell/components/ActivityPanel
  src/entities src/domains/player/components/Relic
  src/domains/player/components/PlayerCardShared src/domains/relics` — 250 passed, 56 files.

Anti-vacuity for this pass (each new test failed with the change disabled, then passed
restored):
- God-Mode resync removed (`return` before it) — `test_god_mode_relic_edit_resyncs_copy_numbers`
  failed: `{'shard': [1, 3]} != {'shard': [1]}`.
- Migration made to ignore the discard and out-of-play pile —
  `test_migration_counts_a_discard_and_an_out_of_play_copy` failed: `KeyError: 'relic_copies'`.
- `copyNumber` no longer passed to the chip — `ObjectivesRack.test.tsx` failed (the two
  numbered chips were not found).
- `relicCopies` always emitted — `test_web_data_has_no_relic_copy_numbers_without_copies`
  failed: the key was present.

### Open questions

- A PAX game created with ONE Shard copy keeps showing "(1)" - the review kept it because
  T-0243 now numbers that tile too.
- The deck browser (`core/deck_piles.move_card`, a hosting tool) can move relic cards between
  piles without touching the copy queue; a later draw then uses the free-number fallback. Not
  reachable in normal play — flagged, not fixed.
- Live collision: a parallel session was rewriting `tests/test_relics.py`,
  `src/core/activity.py` and `tests/test_activity.py` during this block. The final QA above
  was run after its last write and is green, but the merge must keep this ticket's tests and
  `copy_number` field. Those three working files are LF-only now while their siblings are
  CRLF; git normalises, so the diff stays small.
