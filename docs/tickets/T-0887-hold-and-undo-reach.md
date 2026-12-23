---
id: T-0887
title: Hold returns to a window that just closed and opens fast; Undo reaches back through bots and the end of the turn
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

A player who missed a window by a second can take it back with Hold. The Hold list opens at once, also with a very large hand. Alone against
bots, Undo works after the end of the turn and after bot moves, not only for the last click.

## Context

- Spec: `docs/plans/reaction-windows.md` section 4. User decisions 2026-12-23. After T-0885 (it changes what a closed window leaves in the history).
- Measured on copies of the user's saves: Hold candidates with 113 cards took 601 ms (median) and 3773 ms (worst). In one game Hold offered 0 steps 122 times. Undo was
  possible in 90 of 143 and 35 of 57 states; most refusals came from the end of the turn or a pass.
- **Hold** - `src/core/hold_rewind.py`:
  - `is_irreversible_step:54` stops at a change of the pause queue and inside an open pause (`:91-101`), so a window that has just closed can never be reached.
    A window that closed **without a play** may now be reached. A window in which something was played stays a stop.
  - The other stops stay: dice, draws, phase change, 8 steps, an earlier hold rewind or play.
  - `candidates:200` calls `action_cards.playability` for the whole hand once per snapshot (`_cards_at:140`). First ask which windows a snapshot has, then check only cards that can
    answer one of them. `hindsight_scope` (`reaction_cards.py:140`) must keep judging a card by what happened after the snapshot.
  - `just_passed:174` and `src/api/routers/action_cards.py:54` are the existing short way for the last step; reuse, do not add a third way.
- **Undo** - `src/core/player_undo.py` (`step_block_reason:104`, `undo_target:123`, `undo:169`; blocked prefixes `:40-49`):
  - Solo (`bot_seat.human_seat_count(state) < 2`): one Undo returns to the state before the player's own last step and takes back the bot moves and the end of the turn
    that came after it. The first dice roll, draw or phase change on the way stops it.
  - Network: own steps only, as today, but a window that opened and closed without a play no longer blocks.
  - `is_irreversible_step` is shared by both: do not loosen the anti-cheat part (a revealed card, a roll, hidden information) for either.
  - A refusal must not say anything about another player's hand; the neutral wording stays.
- Hold and Undo in the UI: `BottomHandDock/{HoldControls,UndoControls}.tsx`, `useHoldCandidates` in `frontend/src/api/useActionCard.ts:435`.
- The bot runner must not play on from a state that has just been undone: check `bot_runner.py` and the stale-seq refusal (`X-Expected-Seq`).

## Steps

1. `docs/rules/R44.md` 44.7, `docs/rules/R53.md` (Hold, around `:335-337`): the new reach, source "user decision 2026-12-23".
2. `src/core/hold_rewind.py`, `src/core/action_cards.py` if a cheaper question is needed there: closed windows, then the cost.
3. `src/core/player_undo.py`, `src/api/routers/player_undo.py`: solo reach and the network case. The answer names what will be taken back ("your Production and 3 bot moves").
4. `UndoControls.tsx`, `HoldControls.tsx`: the tip says what goes back; the list shows a closed window as "Window: <label>".
5. Tests in the files of `## QA`, and a speed test with a hand of 100+ cards built in the test, comparing the number of playability checks, not milliseconds.

## Done when

- A window that closed on its timer without a play is on the Hold list and the card can be played there; one with a play is not.
- The Hold list for a hand of 113 cards and 8 snapshots gives the same cards as before for the old cases, with a small fixed number of whole-hand evaluations. Time measured on
  a **copy** of a save stands in `## Result` (goal: under 150 ms).
- Solo: activate, move, end the turn, two bots move; Undo returns to before the end of the turn. With a roll in between it refuses and says why.
- Network: another player's step still blocks Undo; an empty closed window does not.
- After an Undo the bots play again from the restored state and no move of theirs from the old line is accepted.

## QA

```bash
uv run pytest -q tests/test_hold_rewind.py tests/test_player_undo.py tests/test_undo_move.py tests/test_card_hold.py tests/engine/test_bot_runner.py tests/engine/test_parity_components.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/BottomHandDock src/api
```

## Out of scope

- The host's history panel (`/history/goto`, `/undo`, `/redo`), God-Mode.
- Undo of dice, draws or a phase change. The user's running save is never opened, only a copy.

## Result

Implemented section 4 of `docs/plans/reaction-windows.md`. Backend restart needed (new response
fields and router logic).

Changed files:

- `docs/rules/R44.md` (44.7 solo reach + network empty window), `docs/rules/R53.md` (53.7 closed
  empty windows, `windowLabel`, candidates cost) - source "user decision 2026-12-23".
- `src/core/hold_rewind.py`: `empty_closed_pause_steps` (a protective-pause segment that closed
  without a queued/played card is transparent; a still-open or played-in segment stays opaque
  with the one neutral `PAUSE_REASON`, so pass vs queued play stay indistinguishable while the
  window is open); `reachable_snapshots` uses it, so `just_passed` (action-card router) reaches
  the same closed window with no third path. `_cards_at` asks a snapshot's open windows once and
  judges only hand cards whose timing point answers one, in hindsight scope. `candidates` adds
  `windowLabel` for snapshots that stood in a since-closed window.
- `src/core/action_cards.py`: the per-card body of `playability` extracted to
  `_playability_entry` (one implementation) plus `card_playable` (single-card form; a card in
  neither hand nor Salvage Yard is not playable, as before).
- `src/core/player_undo.py`: chain-aware `undo_target`. Solo (`human_seat_count < 2`): crosses
  ordinary bot moves (bot seats) and system/settle steps and the player's own end-of-turn step
  (active-player and other-bot changes no longer block solo), counts them in `bot_moves`, and
  stops at the first irreversible step (dice, draw, played card, phase change, `held_play`,
  still-open pause, hard-blocked labels). Network: unchanged own-steps-only, except steps of a
  closed empty window are transparent. `src/api/routers/player_undo.py` reads a longer chain
  solo (`SOLO_CHAIN_LIMIT`) and returns `bot_moves`; `src/api/schemas/cards.py` gains that one
  response field (immediate neighbour of the router).
- `src/api/routers/hold.py`: `HoldStep.windowLabel`. `frontend/src/api/useActionCard.ts`: the
  two matching types. `HoldControls.tsx`: shows "Window: <label>" for a closed window.
  `UndoControls.tsx`: the tip/aria now says e.g. "Take back your last step and 3 bot moves".
- Bot runner untouched after checking: a bot move carries `X-Expected-Seq` and the game lock
  refuses it 409 when the seq moved on; a solo Undo commits a fresh seq via `replace_state`
  (and the runner is notified on broadcast), so no old-line move is accepted and the runner
  scans the restored state - covered by the new end-to-end test below.

QA (real runs this session):

- `uv run pytest -q tests/test_hold_rewind.py tests/test_player_undo.py tests/test_undo_move.py tests/test_card_hold.py`
  — 92 passed, 1 failed. The failure is NOT this ticket's: `test_hold_play_at_current_seq_uses_the_pass_label_when_it_queues`
  expects history label `reaction-pause:pass:p1`, but committed HEAD `src/api/routers/history.py`
  already runs labels through `settle_labels.public_label`, which strips the player
  (`reaction-pause:pass`). Verified at HEAD (`git show HEAD:src/api/routers/history.py`); history
  labelling is T-0885/T-0886 territory, noted not fixed.
- `uv run pytest -q -n 4 --dist worksteal tests/engine/test_bot_runner.py tests/engine/test_parity_components.py`
  — 37 passed (222.65 s). Includes the stale-seq and runner-after-commit guards.
- `uv run ruff check src tests` — all checks passed. `uv run mypy src tests` — success, 901 files.
- Frontend `npx tsc --noEmit -p tsconfig.app.json` — errors only in T-0886's in-progress files
  (`ReactionPauseData.moment` required by `entities/data/types.ts`, used by agenda/banner tests);
  grep shows none in `HoldControls`/`UndoControls`/`useActionCard`. Noted, not fixed.
- Frontend `npx vitest --run src/domains/game-shell/components/BottomHandDock src/api` — 209 passed,
  20 failed, all in T-0886's banner / recent-activity test files (their banner now reads
  `useActivityContext`, needing a QueryClient their tests do not provide). The new
  Hold/Undo component tests pass targeted (4/4).
- Speed, measured only on a COPY of a save (`saves/game-20261221-125017.db` copied to temp,
  copy deleted after): Hold candidates for p1 with a 107-card hand, 5 runs — median 17.0 ms,
  max 23.7 ms (goal < 150 ms; was 601 ms median / 3773 ms worst at 113 cards). The newest save's
  copy (hands ≤ 6) measured ~18 ms median on the same path.

### Anti-vacuity

Each production hunk was temporarily reverted by editing only my own file (edit tool), the new
test run red, then the hunk restored and run green (re-runs above, 7 passed targeted).

- Closed empty window (Hold): `empty_closed_pause_steps` use in `reachable_snapshots` replaced
  by an empty set → `test_okno_pauzy_zamkniete_bez_zagrania_jest_osiagalne` FAILED
  (`assert {1, 2, 3} <= {4}` at tests/test_hold_rewind.py:710); restored → passed.
- Candidates cost: the timing-point shortlist filter removed (every rewindable hand card judged)
  → `test_candidates_nie_oceniaja_calej_reki_na_migawke` FAILED
  (`assert 36 <= (2 * 9)` per-card checks); restored → passed (0 whole-hand evaluations held in
  both runs; the filter is the saving).
- Solo + network-empty Undo: `solo` forced False and the transparent set emptied in
  `undo_target` → `test_solo_undo_cofa_koniec_tury_i_ruchy_botow` and
  `test_sieciowe_undo_pusty_zamkniety_window_nie_blokuje` FAILED
  (`target.seq is None, reason='Another player has acted since'`), and the end-to-end
  `test_solo_undo_api_i_boty_graja_od_przywroconego_stanu` FAILED (`mine["available"]` False,
  same reason); restored → passed (bot moves named, stale-seq bot move refused 409, bots play
  again from the restored state).
- Frontend texts: `botMoves` forced to 0 and the Window span disabled → the new
  `UndoControls` test FAILED (`aria-description` was "Take back your last step", expected
  "… and 3 bot moves") and `HoldControls` "Window:" text missing; restored → 4/4 passed.

Skipped: Playwright (no e2e in `## QA`; test budget). Full pytest suite (test budget; targeted
files + the two named engine files ran). Open questions: none.

### Attempt 2

Both reviews' points fixed. No new state fields; `game_state.py` and T-0886's files untouched.
Small allowed hunks outside the original row: `src/core/event_store.py` (`recent_step_metas`)
and `src/api/state_service.py` (metas/load delegates + the per-seq verdict cache) for point 4.

1. **Transparency lifts only the pause clause (Undo).** `undo_target` no longer skips a
   transparent step unchecked: every step inside a closed-empty segment first goes through
   `hold_rewind.is_irreversible_step` and any non-pause reason (dice, draw, round/phase, reveal,
   played card) refuses with that reason. In network play only another player's pause
   bookkeeping (`reaction-pause:pass:*`, `reaction-pause:release`, `reaction-wait`) is skipped;
   any other step of theirs inside the window refuses, and the player's own pass is the anchor
   step (refused as "not one of your moves"), never skipped over.
2. **Fail-closed "empty" (`hold_rewind.pause_segment_played`).** Segment steps (inside + closing
   commit) now count as played on: queue change, ANY deck change, any hand change (action cards
   or promissory notes), `legendary_cards` (Salvage Yard) change, skimmed cards, held-play /
   released-hold-key / queued-play-passes changes, a reveal, and any new ability note except the
   settled-close pass record (queued-resolved notes from `queued_plays._note_resolved`
   included). This catches a note, a faction component and a yard card that queue, close and
   drain in one commit. (`reaction_pause_seen` was dropped as evidence after a probe showed a
   closing commit legitimately adds the NEXT window's key there.)
3. **A reveal is a stop.** `is_irreversible_step` now refuses when hidden information was shown:
   `action_card_reveal.seq`, `card_reveal.seq`, `relic_reveal_seq` changes, plus per-player
   `revealed_secrets` and `agenda_peek`/`agenda_peek_bottom` changes ("A card was revealed") —
   in Hold and Undo, inside or outside a window. `agenda_placement` (pile positions only, no card
   identities) is deliberately not a stop.
4. **Cheap poll.** Measured on a copy of `game-20261221-125017.db` (copy deleted after):
   before, `recent_steps(64)` median 51.23 ms (max 92.99) under the store lock on every 2.5 s
   poll. After: `recent_step_metas(65)` median 1.12 ms (max 2.09); the router walks a lazy
   chain (`_LazySteps`: labels/authors first, states loaded only as far as the walk reaches,
   current state seeded) and caches the verdict per (seq, player) on the service, so repeat
   polls at an unchanged seq parse nothing (measured GET /undo/mine repeat median 8.53 ms
   including the whole TestClient stack).
5. **64-step reason.** The router reads limit+1 metas to know truncation exactly; running out
   of chain now says "Your last step is too far back to undo" (vs "Nothing of yours to undo").
6. **Prefixes derived.** `_BLOCKED_PREFIXES = (*_HARD_BLOCKED_PREFIXES, "reaction-pause", "clock:")`
   with the deliberate decisions written in the code and R44: `clock:` crossable solo (never your
   own step), `reaction-settings:` own step stays undoable and crossable solo (legacy presence
   skipped separately), `reaction-wait` own step undoable.
7. **Stale test fixed** (`test_hold_rewind.py:513`): `/history` labels are the anonymous
   `reaction-pause:pass` by design (`settle_labels.public_label`); the test now expects that and
   still asserts the played card (`lead_rider`) is named in no label. All of
   `test_hold_rewind.py` is green.
8. **Real-commit-shape tests** (API / service commits, not hand-made states): Trade Agreement
   note, Quash faction component and Salvage Yard rider each queue-close-drain in one solo
   commit and the window is not re-enterable; dice/draw/round commits inside a window block
   Hold and network Undo; a reveal inside a window blocks Hold; network Undo after an empty
   close works end-to-end (announcement taken back); a passed player cannot undo their pass;
   several solo Undos in a row reach the game's first step and then refuse; the 64-step boundary
   (63 bot steps available, 70 too far back); Hold play at a snapshot inside the closed window
   queues there and branches the release away. Reveal counters also pinned by a unit test.
9. **Docs/tests alignment.** R44 44.7 and R53 53.7 rewritten to match the code (bookkeeping-only
   network skip, anti-cheat on every crossed step, fail-closed evidence list, reveal stop,
   64-step wording, poll cost). `HoldControls.test` queries by role (`listitem`, labelled
   buttons); `UndoControls.test` checks the full status sentence and that a double click sends
   exactly one request (busy guard).

QA attempt 2 (real runs): `tests/test_hold_rewind.py tests/test_player_undo.py tests/test_undo_move.py tests/test_card_hold.py`
— 116 passed (all of test_hold_rewind green, point 7 fixed). `ruff check src tests` clean;
mypy clean on all touched files. Frontend: Hold/Undo component tests 5/5 by role;
`tsc` shows no errors in my files (remaining errors are T-0886's in-progress types/tests);
eslint clean on my files. Bot stale-seq/lock tests: 2 passed. Engine full files were run in
attempt 1 (37 passed) and this attempt does not touch the runner. No Playwright, no full suite.

#### Anti-vacuity (attempt 2, points 1, 2, 3, 5)

Each production hunk temporarily reverted by editing only my own file, new test run red, hunk
restored and run green (final green run above: 116 passed):

- Point 1 (player_undo): the anti-cheat return inside the transparent-segment branch disabled
  → network Undo tests for dice and round FAILED (`assert 'Another player has acted since' ==
  'The game phase changed'`, tests/test_player_undo.py:594 — the dice/round reason no longer
  surfaces); restored → passed.
- Point 2 (hold_rewind): `_step_shows_a_play` reverted to the old signals (queue change or
  action-discard change only) → all three real-commit tests FAILED (TA and yard candidates
  reached the inside-window snapshot, `assert False` at the `seq > seq_in` line; Quash segment
  classified empty, `assert 0 not in {0, 1, 2}` at the `empty_closed_pause_steps` line);
  restored → passed.
- Point 3 (hold_rewind): the reveal branch of `is_irreversible_step` disabled → reveal unit
  test FAILED (`assert None == 'A card was revealed'`, tests/test_hold_rewind.py:796);
  restored → passed.
- Point 5 (player_undo): the truncated-branch reason replaced by "Nothing of yours to undo" →
  boundary test FAILED (`assert 'Nothing of yours to undo' == 'Your last step is too far back
  to undo'`, tests/test_player_undo.py:682); restored → passed.

### Attempt 3

1. **Newest kept, pairing impossible to break.** `recent_step_metas(limit + 1)` is ascending;
   the router now keeps `metas[-limit:]` (attempt 2 kept `[:limit]`, dropping the newest step
   and pairing the current state with the previous step's label/author — one Undo took back
   two steps, and in network play could delete another player's newest step). The lazy chain
   is built from one consistent read whose last meta is the current seq by construction, and
   `_LazySteps` raises `_SnapshotGoneError` if that ever disagrees. Tests through the API with
   real labels/authors asserting label, `undone_seq` AND the restored state: network own
   newest step at 23/24/25/40 authored moves; solo activation after 62 bot steps (available,
   restores exactly the activation) vs 63/64/65/90 (too far back — at 63 the activation's own
   predecessor falls out of the newest-64 window); p2's step newest after 30 steps refused for
   p1 with the state untouched. `test_solo_granica_64_krokow` rewritten accordingly (its old
   authorless steps passed only through the shift).
2. **Cache removed.** `undo_verdicts` and the `_target` cache are gone (also removing the
   `swap_store` staleness and unlocked cross-thread mutation). Measured on a COPY of
   `game-20261221-125017.db` (copy deleted): GET /undo/mine median 27.41 ms; solo walk over
   60 authored bot steps median 24.48 ms. First-call spikes (220 ms / 165 ms) are process
   warm-up seen on the first request of a cold TestClient, not the walk. Steady-state worst
   case is under 60 ms; the cache is not coming back.
3. **Consistent reads.** One store-lock method `EventStore.undo_snapshot(limit)` returns
   (current seq, newest metas, current state) from a single lock hold
   (`StateService.undo_snapshot` delegate). A snapshot that vanishes to a concurrent branch
   between that read and a lazy load raises `_SnapshotGoneError`; the poll retries once from a
   fresh consistent read and otherwise answers "The game state changed; try again" — never a
   500. Tests inject both a branch commit (snapshot vanishes mid-walk → 200 with the new
   chain's verdict) and a commit between the state read and the metas read (label/seq/state
   all from the new chain).
4. **Own pass/wait skipped.** Own `reaction-pause:pass:<self>` and own `reaction-wait` inside
   a window that closed empty are now skipped like everyone else's (solo and network), with
   the anti-cheat check of the crossed step kept, and a guard refuses any target whose state
   has an open pause (Undo never resurrects a live window). The old passed-player test is
   rewritten: core walk (own step opens the window, own pass, other's pass) available in both
   modes with the restored state pause-free; the solo real-commit agenda case now stops at
   the reveal's deck draw instead of the pass; plus the open-pause guard unit test.
5. **Public hold labels.** `/hold/candidates` runs `label`/`nextLabel` through
   `settle_labels.public_label` like `/history`; the test asserts no step or nextLabel names
   the passer (`:p3` suffix gone, anonymous `reaction-pause:pass` present).
6. **Component costs are play evidence.** `_step_shows_a_play` also compares per-player
   `strategic_cc`/`tactical_cc`/`fleet_cc`/`trade_goods`, `leader_states`,
   `leader_trade_goods`, `breakthrough_exhausted`, `exhausted_technologies` and
   `exhausted_relics`; a `lapsed` ability note is explicitly not a play.
7. **Returned queued plays stay empty — on purpose, now written down.** Queue changes alone
   are no longer play evidence in `_step_shows_a_play` (docstring + R53 say why: the card is
   back in hand and refusing would reveal a queue, 54.17); a landed queued play is caught by
   its drain traces, and one still pending at the close makes the segment not empty
   (`pause_segment_played` closing-snapshot check). Tests: synthetic queue→return segment
   classified empty (still-queued classified not empty), and a real-commit veto+rider game
   (rider queues, comes back unplayed) where p3's Hold candidates and Undo verdict are
   byte-identical to the same game with a pass.
8. **Empty relic deck is no stop.** `relic_reveal_seq` rises with `relicId=None` when nothing
   is shown; `_revealed_between` now stops only when a relic was actually shown (unit cases
   both ways).
9. **Docs and frontend test.** R44/R53 updated (newest-64 window, no cache, own pass skipped,
   returned play empty, relic edge). `UndoControls.test` no longer asserts the same aria text
   twice: it focuses the button and asserts the actual tooltip sentence
   ("Your last step and 3 bot moves can be undone.").

QA attempt 3 (real runs): `uv run pytest -q tests/test_hold_rewind.py tests/test_player_undo.py tests/test_undo_move.py tests/test_card_hold.py`
— 134 passed. `ruff check src tests` clean; mypy clean on all touched files. Frontend:
Hold/Undo component tests 5/5 (tooltip text by focus), eslint clean on touched files. No
Playwright, no full suite, no commits to the index.

#### Anti-vacuity (attempt 3, points 1, 3, 4, 5)

Each hunk reverted by editing only my own file, targeted test run red, restored and green
(final run above, 134 passed):

- Point 1 (router): `metas[-limit:]` back to `metas[:limit]` → network pairing tests at 24
  and 25 moves FAILED (the pairing guard answers "The game state changed; try again" instead
  of the newest step's label/seq); restored → passed.
- Point 3 (router): the retry loop in `_target` cut to one attempt → branch-injection test
  FAILED (`available` False with "The game state changed; try again" instead of the branched
  chain's verdict); restored → passed.
- Point 4 (core): own pass/wait skip reverted (own step in a segment is the anchor again) →
  passed-player core tests FAILED in both modes (`seq=None`,
  reason "The last change was not one of your moves" for the pass step); restored → passed.
- Point 5 (hold router): `public_label` mapping removed (raw labels) → candidates test
  FAILED (a label still ends with `:p3`); restored → passed.

### Attempt 4 (Opus)

1. **Own release skipped.** `player_undo.undo_target` uses `_is_pause_bookkeeping` for the player's own
   steps too, so the player whose browser polled `/reaction-pause/release` keeps Undo. The anti-cheat
   check of each crossed step and the open-pause guard are unchanged. API tests: an empty window released
   by p1 and by p2 (Undo restores the state before the announcement); a window with a queued Coup,
   released by p1 and by p2, still blocks.
2. **One read.** `_chain` reads `SOLO_CHAIN_LIMIT + 1` steps once and takes `solo` and the limit from the
   returned state. The policy check (`undo_allowed`) had its own `current_state()` in GET and POST; it now
   uses the same read.
3. **Loader bound to its store.** `StateService.undo_snapshot` also returns the loader of the store it read
   (`load_snapshot` removed). Load game closes the old file, so a load from it counts as "gone" and the
   poll retries for the new game. The retry around the POST is removed: every commit and game swap holds
   the game lock that POST runs under. The GET keeps its retry.
4. **R44 44.7 / R53 53.7** say what the code does: pause bookkeeping is skipped whoever wrote it,
   `reaction-wait` is never the undone step, a queue change alone is no play, no fixed cap on card checks,
   and a change of tokens, trade goods or leaders in the closing step counts as a play on purpose.

Poll time (GET `/undo/mine` through TestClient, 30 calls per seat, on copies, deleted after):

- `game-20261221-111931.db` (25 MB, 694 steps, bot seats only): median 13.6-21.9 ms per seat, max 111.7 ms.
- `game-20261221-125017.db` (the save of attempt 3): p1 median 28.9 ms, max 123.8 ms. Attempt 3 measured
  27.4 ms, so there is no visible gain: one state parse is only 0.7-1.4 ms.

QA (real runs): `uv run pytest -q tests/test_hold_rewind.py tests/test_player_undo.py tests/test_undo_move.py tests/test_card_hold.py`
- 142 passed. ruff and mypy clean on the four touched Python files. Skipped: full suite, `tests/engine`,
frontend (not touched). Backend restart needed.
Review gap closed: a game swapped and closed right before the poll's FIRST read counts as gone too, so the poll retries on the new game; a closed store that is still the current one keeps raising. R44 says which case is retried.
Proof: `test_poll_podmiana_partii_tuz_przed_pierwszym_odczytem` FAILED without the guard (`sqlite3.ProgrammingError: Cannot operate on a closed database`); restored, `tests/test_player_undo.py` 51 passed, ruff and mypy clean.

### Anti-vacuity

Both hunks reverted by editing only my own files, the new tests run (3 failed), restored, 142 passed.

- Point 1 (own-step test back to pass / wait only): `test_sieciowe_undo_po_pustym_oknie_realne_commity[p1]`
  FAILED (`assert mine["available"]`: False, "The last change was not one of your moves", label
  `reaction-pause:release`). The `[p2]` case and the two window-with-a-play cases pass either way: they
  guard behaviour that did not change.
- Point 3 (loader back to `self._store.load`): `test_poll_podmiana_partii_miedzy_odczytem_a_ladowaniem`
  FAILED in both cases (`'test:gameA:2' != 'test:gameB:2'` with the old file closed; `False != True` with it
  open: game A's label judged on game B's dice).

### Verification (orchestrator, 2026-12-24)

- Both reviews APPROVE after three rework rounds (two by the builder, the last one by Opus, night rule of `QUEUE.md`).
- Own probe: histories of 23, 24, 25 and 40 moves (network) and 63, 64, 65 and 90 moves (solo), one Undo takes back exactly one move; another player's
  newest step is refused; dice, phase change and drawn cards still stop Undo.
- QA: pytest 293 passed, 3 failed; ruff and mypy clean on `src tests`; tsc clean; vitest 244 passed. The three failures are in `test_queued_plays.py`, are
  older than this ticket (T-0885 took the passer out of the public history label) and are corrected in T-0886.
