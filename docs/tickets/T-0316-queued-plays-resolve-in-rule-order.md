---
id: T-0316
title: Plays made during a protective pause are queued and resolved after it in the rules' order
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

When two players want to play a card in the same protective pause, the rules decide who goes first, not click speed.
During a pause each play (action card, promissory note, faction component / leader used in the window) is queued
privately. When the pause ends the engine resolves the queue in the order of `R_abilities.md`: one play per player per
pass, the active player first in the action phase. After each resolution a new pause gives everyone a chance to answer.
Example: the defender's Skilled Retreat and the attacker's Morale Boost queued in the same start-of-round pause ->
Morale Boost (active player) resolves first, then Skilled Retreat. User decision 2026-12-10.

## Context

- Rules: `docs/rules/R54.md` 54.17 (T-0315), ruling `docs/rules_tirules/R_abilities.md:36-37, 69-74`.
- BLOCKING rulings fix first (director rulings check 2026-12-11): sort the queue by moment
  priority — all WHEN plays before all AFTER plays (`R_abilities.md:14`, `:62`) — then by
  `resolution_order`. The merged agenda pause (`reaction_pause.py:52-54`) makes pure phase order
  wrong (a queued rider would close the WHEN window before a queued Veto resolves). T-0335 fixes
  the §54.17 text; do not code this ticket against the old text. Own plays (A6, user decision
  2026-12-11): at most one pending queued play per player — a second card is submitted only in a
  later pause, after the player's first card resolved and the other players reacted; nothing is
  pre-committed blind, so there is no click-order semantics for a player's own plays.
- Order: `src/core/triggers.py:117-141` `resolution_order` (ACTION = initiative from the active player, STATUS =
  initiative, otherwise speaker clockwise). Interleaving precedent: `triggers._advance_window` `:760`, declined offers
  coming back `:982-998`, `R54.md:30`, `:99-101`.
- Today's play paths (all resolve at once, even inside a pause):
  - action card: `POST /action-card/play` `src/api/routers/action_cards.py:117-144` -> `action_cards.play_action_card`
    `src/core/action_cards.py:276-348` -> `_play_reaction_card` `:176-213` (Sabotage hold via `card_hold.begin`
    `:207-211` when someone could answer, else `run_reaction` `:212`; `run_reaction` `:216-236`); playability
    `:99-173` (reaction branch `:142-159`).
  - promissory note: `src/core/promissory_play.py:512-566` (effect `:558-559`, `_dispose` `:569-596`).
  - faction component in a window: `src/core/faction_components.py:769-800` (`_use_in_window`), `:803-842`.
  - Sabotage hold: `src/core/card_hold.py:117-159` (`begin`), `:366-405` (`release`, `resolve`); while `held_play`
    is set only Sabotage / `_HOLD_RESPONSES` may act (`action_cards.py:305-306`, `faction_components.py:780-785`,
    middleware `src/api/app.py:286-315`).
- Pause lifecycle: `ReactionPause` `src/core/game_state.py:1550-1582`; `state.reaction_pause` /
  `reaction_pause_seen` `:1872-1873`; `reaction_pause.sync` `src/core/reaction_pause.py:174-230` adds the window key to
  `reaction_pause_seen` before anything else (`:188-190`), so a second pause for the same window never opens today -
  the re-pause after a resolution needs that key removed (or a fresh key). `release` `:287-302` is a committed,
  settled step (`src/api/state_service.py:128-133`, `:261-270`); quick close / bluff `src/core/reaction_window.py:256-321`.
- Privacy: queued plays must not reach other players (no count either; `R43.md:127-131`). Redaction precedent:
  `src/core/visibility.py:159-186` (pause `passed`, `QueuedSecondary.hidden` at `:174-182`,
  `game_state.py:1595-1608`). Web contract `src/api/web_game.py:304-330` (`_reaction_pause`), add the viewer's own
  queue only.
- Reserved cards: a queued action card / note stays in the hand but is excluded from `playability`, discards, hand
  limit choices, transactions and the Hold candidates until it resolves or returns.
- Bots: `src/engine/legal.py:131-141`, `:181-191`; `src/engine/legal_social.py:65-93`;
  `src/engine/legal_tactical.py:348-374`; apply `src/engine/actions_tactical.py:399-403`,
  `src/engine/actions_components.py:216,224`; middleware twin `src/engine/actions.py:568-599`. A bot play during a pause
  becomes queued; the reserved card must disappear from the bot's legal plays; bots then pass.
- Activity: nothing about a queued play reaches the feed until it resolves; the resolution keeps today's feed entries
  (`core/activity.py`, `tests/test_activity.py`). A play returned to hand gives a private notice only (reuse
  `ReactionPrefs.notices`, `R54.md:76`, if it fits).
- Ordering in the queue: T-0312 and T-0313 must be committed first (`reaction_pause.py`, the new pause points).

## Steps

1. `src/core/game_state.py` - a `QueuedPlay` record (player, kind `action_card` / `promissory` / `component`, id,
   params, window key, sequence) and a list on `GameState` that survives a pause ending (not inside `ReactionPause`).
2. Play paths (`action_cards.py`, `promissory_play.py`, `faction_components.py`): while a protective pause is open and
   the play targets one of its windows, validate exactly as today, then queue instead of resolving. Outside a pause:
   no change. At most one pending queued play per player (user decision 2026-12-11): a second play by a player whose
   queued play is still pending is not queued — the card stays in hand with a private notice, and can be queued in a
   later pause after the first play resolved.
3. `+src/core/queued_plays.py` - `resolve_next(state, registry, now)`: when no pause / hold is open and the queue is
   non-empty, pick the next play by `resolution_order` with the interleaving of `R_abilities.md:69-71`, re-check its
   legality (illegal -> back to hand + private notice), resolve it through the normal path (action cards still go
   through `card_hold.begin` for Sabotage), then make the window pausable again (drop its key from
   `reaction_pause_seen`) so `sync` opens a fresh pause. When the window is gone, return the whole queue to hand.
   Call it from `step_settle._apply_rules` before `reaction_pause.sync`.
4. `src/core/visibility.py` + `src/api/web_game.py` - the queue is private to its owner; web-data shows the viewer's
   own queued plays (`queuedPlays: [{kind, id, name}]`) and nothing for others.
5. Reserved cards excluded from `action_cards.playability`, hand-limit discards, transactions, Hold candidates.
6. Bots: queued cards leave their legal plays; a bot with a queued play passes the pause.
7. Tests (`tests/test_reaction_pause.py`, `+tests/test_queued_plays.py`): attacker Morale Boost + defender Skilled
   Retreat queued in one pause -> Morale Boost first, then a new pause, then Skilled Retreat; three players, Alice
   tries to queue 2 plays in the first pause (second refused, stays in hand), Bob 1 / Cheng 1 queued -> Alice #1,
   Bob #1, Cheng #1, then Alice queues #2 in a later pause and it resolves last; agenda phase starts with the speaker; status phase
   uses initiative; a queued play made illegal by an earlier one returns to hand with a notice; the window closing
   returns the rest; other players' web-data never shows the queue; a play outside a pause resolves at once as today;
   Sabotage still answers each resolved action card.
8. API flow in `tests/factions/test_flows_action_cards.py`: two seats queue in one pause and the order is applied.

## Done when

- Two plays in one protective pause resolve in the rules' order with a pause between them, regardless of click order.
- No player ever has two pending queued plays; a second card is queued only after the first resolved.
- Nobody else sees a queued play before it resolves.
- Bot / fuzz smoke tests do not stall; every listed test green.

## QA

```bash
uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_triggers.py tests/test_reaction_prefs.py tests/test_activity.py tests/factions/test_flows_action_cards.py
uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run ruff check src/core/queued_plays.py src/core/action_cards.py src/core/promissory_play.py src/core/faction_components.py src/core/visibility.py src/core/step_settle.py src/api/web_game.py src/engine tests/test_queued_plays.py
uv run mypy src/core/queued_plays.py src/core/action_cards.py src/core/promissory_play.py src/core/faction_components.py src/core/visibility.py src/core/step_settle.py src/api/web_game.py src/engine tests/test_queued_plays.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run python -m src.audit
```

## Out of scope

- Frontend (T-0317). Withdrawing a queued play before the pause ends (not decided; a queued play is a play).
- Windows that are not protective pauses (offers queues, rewind windows): unchanged.
- Trailer files.

## Result

### Queue design

- `QueuedPlay` record (`game_state.py`: player, kind `action_card`/`promissory`/`component`, item id,
  params, pause window key, event, moment, seq) + `GameState.queued_plays`/`queued_play_seq` - on the
  state, NOT inside `ReactionPause`, so entries survive the pause ending.
- New `src/core/queued_plays.py`: `target_pause_key` (a play targets the open pause when its
  (event, moment) is in the pause's `PAUSE_POINTS` group - merged agenda WHEN+AFTER, grouped combat
  round-start its three points), `enqueue_or_notice` (one pending per player, A6), `ordered`,
  `resolve_next`, reserved-id helpers, private notices via `ReactionPrefs.notices`.
- Play paths queue instead of resolving while a protective pause targets their window, after
  validating EXACTLY as today (the full play runs on a clone and is discarded; the real state only
  gains the queue entry): action cards in `action_cards._play_reaction_card` (wrapper around the
  unchanged `_play_reaction_card_resolved`), promissory reaction notes in `promissory_play.play`
  (wrapper around `_play_now`), faction-component window uses in `faction_components.play`
  (non-standing window uses only; the window-use condition passing is the targeting check that layer
  knows, and the entry carries the pause's own event/moment). Outside a pause: unchanged. Queuing
  marks the pause-player (`note_pause_played`, T-0333) but emits no Activity entry and no
  `note_change` - nothing public happens until resolution.
- `resolve_next(state, registry, now)` is called from `step_settle._apply_rules` immediately before
  the main `reaction_pause.sync`. It acts only when no pause and no Sabotage hold is open: picks ONE
  entry, removes it, drops its window key from `reaction_pause_seen` (so `sync` opens a fresh pause
  for the same window, and `window_live`-gated providers such as Trade Agreement emit again),
  re-checks legality by resolving through the NORMAL path (action cards still go through
  `card_hold.begin`), and returns. Illegal play -> back to hand + private notice. If the play's
  window is gone (providers no longer emit its key), the rest of that window's queue returns the
  same way. `reaction_window.py` untouched - the integration needed no change there.

### Ordering (current §54.17: WHEN before AFTER, then resolution_order within a moment; A6)

- Sort key: moment rank (`when`=0, `before`/`start`=1, `after`/`end`=2) -> `triggers.resolution_order`
  index (action: initiative from the active player; status: initiative; strategy/agenda: speaker
  clockwise) -> FIFO seq. One resolution per settle cycle, with a fresh pause in between, so the
  interleave (Alice #1, Bob #1, Cheng #1, Alice #2...) emerges across pauses; A6 guarantees nobody
  pre-commits a second play blind.
- Second play while one is pending: NOT queued and NOT an error - the returned state differs only by
  a private notice ("was not queued ... It stays in your hand"); the card/component is untouched and
  the play can be submitted in a later pause.

### Privacy / reserved handling

- `visibility.redact_reaction_windows` keeps only the viewer's own `queued_plays` (none for the
  all-redacted projection - not even a count). `web_game._queued_plays` exposes the viewer's own
  entries as `queuedPlays: [{kind, id, name}]` in `gameState`; nothing for anyone else.
- Reserved items (still in hand) are excluded from: `action_cards.playability` and
  `promissory_play.playability` / `faction_components.playability` ("Queued - it resolves after the
  current pause"), hand-limit discards (`hand_limit.discard_excess`), transactions
  (`transaction._validate_extras` action cards + `validate_own_side` notes - checked before the
  Arbiters gate), and Sabotage Hold candidates (`card_hold.eligible_players` needs a non-reserved
  card). Bot discard candidates filtered likewise.

### Bot handling

- Bots play through the same core paths (`now=c.now` for action cards), so bot plays in a pause
  queue; the queued card leaves legal plays via the playability exclusions above.
- `legal_social.reaction_plays` returns [] while the seat has a pending queued play, so an
  autonomous bot's only pause candidate is the pass (`reaction_actions`); it cannot stall trying a
  second play core would only refuse.

### Files changed

- `src/core/game_state.py`, `+src/core/queued_plays.py`, `src/core/action_cards.py`,
  `src/core/promissory_play.py`, `src/core/faction_components.py`, `src/core/step_settle.py`,
  `src/core/visibility.py`, `src/api/web_game.py`, `src/engine/legal_social.py`, `src/engine/legal.py`.
- Immediate neighbours for ticket step 5 (reserved exclusions), beyond the listed scope:
  `src/core/transaction.py`, `src/core/hand_limit.py`, `src/core/card_hold.py`.
- Tests: `+tests/test_queued_plays.py` (10 tests), `tests/factions/test_flows_action_cards.py`
  (new two-seat queue-order API scenario; the four in-pause scenarios - Morale Boost, Parley x2,
  Scramble, abs, Political Stability - updated to queue-then-resolve semantics),
  `tests/test_activity.py` (T-0333 test rewritten: queueing marks `played`, the grouped pass record
  still excludes the player, resolution lands in the release commit's settle).

### QA (targeted, per CPU constraint 2026-12-11)

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_triggers.py tests/test_reaction_prefs.py tests/test_activity.py tests/factions/test_flows_action_cards.py`
  -> **340 passed, 4 skipped**.
- `uv run ruff check src/core/queued_plays.py src/core/action_cards.py src/core/promissory_play.py src/core/faction_components.py src/core/visibility.py src/core/step_settle.py src/api/web_game.py src/engine tests/test_queued_plays.py`
  -> **All checks passed**.
- `uv run mypy src/core/queued_plays.py src/core/action_cards.py src/core/promissory_play.py src/core/faction_components.py src/core/visibility.py src/core/step_settle.py src/api/web_game.py src/engine tests/test_queued_plays.py`
  -> **Success: no issues found in 27 source files**.
- `uv run python -m src.audit` -> **Wynik: OK** (same pre-existing warnings only).
- **DEFERRED per orchestrator CPU instruction (not run in this attempt):**
  `uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py` and
  `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`. Orchestrator to run both when
  CPU is free.

### Anti-vacuity

- Disabled queueing (`target_pause_key` early-return in `queued_plays.py`), ran
  `uv run pytest -q tests/test_queued_plays.py`: **7 failed, 3 passed** - e.g.
  `test_combat_pause_resolves_active_player_first...` failed on the discard-order assertion
  (`Right contains one more item: 'mb1'` - both cards had resolved at once in click order), and
  `test_agenda_when_play_resolves_before_an_afterspeaker_rider`,
  `test_second_play_in_the_same_pause_is_refused_with_a_notice`,
  `test_sabotage_still_answers_a_resolved_queued_card`,
  `test_reserved_card_is_excluded_everywhere`, `test_queue_is_private_in_projection_and_web_data`,
  `test_bot_with_a_queued_play_passes_and_offers_nothing_else` all failed. Restored; green again
  (340 passed above).
- Disabled the component branch (`if False:` in `faction_components.play`), ran
  `test_faction_component_use_in_the_pause_is_queued`: **failed** -
  `assert [] == [('component', 'ability:quash')]`. Restored; green again.

### Open questions / follow-ups for the orchestrator

- Known to need the same in-pause test updates outside this ticket's file scope (will surface in the
  deferred full suite): `tests/test_action_card_windows.py`
  (`test_agenda_start_card_waits_for_the_start_pause`,
  `test_status_return_card_waits_for_the_return_pause` assert immediate effects inside a pause).
- Component targeting approximation: window-use conditions carry no (event, moment), so a
  non-standing window use during ANY open protective pause queues against that pause and is
  legality-rechecked at resolution (illegal -> unused + notice). No test scenario contradicted it.
- `docs/handoff/ACTIVE.md` and other untracked tickets in the tree belong to parallel sessions -
  untouched.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (all three SHOULD_FIX + the cheap nits).

#### 1. Stranded queue -> draining settle (`queued_plays.drain`)

`step_settle._apply_rules` now calls `queued_plays.drain(...)` instead of one
`resolve_next` + `sync`. Drain loop: resolve ONE play (existing `resolve_next`), then
`reaction_pause.sync`; repeat while the queue is non-empty AND no pause stands open AND no
Sabotage hold stands open. Criteria:

- (a) No bypass: when `sync` quick-closes (all auto-passed, jitter 0) or opens nothing (no
  eligible), draining continues in the SAME settle, so the protected step (e.g. `resolve_afb`)
  cannot run ahead of a pending queued play.
- (b) A resolution that opens a Sabotage hold (`held_play`) stops draining; the rest of the
  queue waits for the hold to close (next settle resumes).
- (c) When `sync` opens a pause that STAYS open, draining stops there - others respond to the
  new state before the next resolution (§54.17 re-pause semantics preserved).
- (d) Termination: every iteration removes its entry from the queue BEFORE resolving it
  (resolved / returned illegal / returned with its window), resolutions never add entries
  (no pause is open while they run), so the queue strictly shrinks; a no-progress guard breaks
  defensively. A final unconditional `sync` preserves the old settle behaviour when there is
  nothing to drain.
- Regression test `test_quick_close_cannot_strand_the_rest_of_the_queue`: quick windows,
  jitter 0, Morale Boost + Skilled Retreat queued in the round-start pause; after ONE
  `settle_step` of the release commit both have resolved in rule order (discard
  `[mb1, s_retreat1]`, combat drawn) and `battle.resolve_afb` can no longer run.

#### 2. Real interleave (one play per player per pass)

State (all on `GameState`, persisted across pauses): `QueuedPlay.ordinal`,
`GameState.queued_play_chain` (window key of the chain being drained) and
`GameState.queued_play_passes` (per-player count of RESOLVED queued plays in this chain);
managed by `queued_plays._advance_chain`.

- Enqueue: ordinal = the player's resolved-count in the current chain (0 for their first
  queued play of the chain, 1 for a play queued in a later pause after theirs resolved, ...).
  Entries for a NEWER window than the chain start at ordinal 0 of their own future chain.
- Resolution: a successful resolution increments the player's pass count (illegal returns do
  not count - nothing resolved).
- Reset rules: when the chain window's entries have all left, the next-oldest window becomes
  the chain and pass counts reset; when the queue empties, counts and chain clear. `_advance_chain`
  runs at enqueue and around every resolution/return so the state can never go stale.
- `ordered()` sort: **window age** (oldest pending `window_key` first - a newer window never
  interleaves with an older one; the older window drains or returns before the newer is
  touched), then moment group (WHEN before AFTER), then `ordinal`, then
  `resolution_order`, then FIFO seq.
- Test `test_interleave_one_play_per_player_per_pass` (ticket step 7): agenda, speaker Alice
  tries 2 plays in the first pause (2nd refused + notice), Bob 1 / Cheng 1 queued ->
  Alice#1, Bob#1, Cheng#1; Alice queues #2 in a later pause (ordinal 1 asserted) -> resolves
  LAST. (A fourth non-acting voter keeps the agenda window open - riders block their voter,
  and three blocked riders would legitimately close voting.) Existing ordering tests unchanged
  and green (their fabricated entries all carry ordinal 0).

#### 3. `tests/test_action_card_windows.py` in-pause asserts

`test_agenda_start_card_waits_for_the_start_pause` and
`test_status_return_card_waits_for_the_return_pause` updated to queued-then-release semantics
(mirroring the flows updates): after `_play` the card is queued (effect absent, card in hand);
one `release_pause()` resolves it (into its Sabotage hold), `finish_hold()` lands the effect,
asserts follow. `test_provider_attribution_follows_the_card_module` is **untouched and still
fails** - the known pre-existing line drift (`reactions_invasion.py:160` vs current 161),
unrelated to this ticket, per reviewer instruction.

#### Cheap nits

- (a) card_draw: `discard_random_action_cards` and `take_random_action_card` now exclude
  reserved queued cards from their pools (neighbour scope extension, `src/core/card_draw.py`).
  Test `test_random_discard_and_steal_skip_reserved_cards`. The "returned to your hand"
  notice therefore stays truthful.
- (b) Faction-component moment: the entry now stores the COMPONENT's own moment from its
  catalog timing spec (`faction_components.component_moment`: TriggerKind WHEN/AFTER/BEFORE/
  AT_START/AT_END mapped to the queue moment labels; abilities and leaders carry specs built
  from their printed window text). No spec (breakthroughs/tech/units) or an unmapped trigger
  (DURING/INSTEAD/ACTION) falls back to the pause's moment - that fallback is the remaining
  approximation. **⚠️ ASSUMPTION:** for components whose printed window is DURING/INSTEAD (or
  with no catalog spec at all), sorting uses the open pause's moment instead of their own;
  flagged for a user decision rather than guessed.
- (c) `_NOTICES_KEPT` duplication noted, accepted as-is.

#### QA (attempt 2, targeted only per CPU constraint)

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_triggers.py tests/test_reaction_prefs.py tests/test_activity.py tests/factions/test_flows_action_cards.py tests/test_action_card_windows.py`
  -> **364 passed, 4 skipped, 1 failed** - the failure is only the known pre-existing
  `test_provider_attribution_follows_the_card_module` (reactions_invasion line drift,
  untouched per reviewer instruction). **Fuzz smoke + full non-engine suite remain DEFERRED**
  (not run in this attempt, per orchestrator CPU instruction).
- `uv run ruff check ...` (exact attempt-2 line) -> **All checks passed** (also
  `tests/test_action_card_windows.py` clean after wrapping one comment line).
- `uv run mypy ...` (exact attempt-2 line) -> **Success: no issues found in 29 source files**.
- `uv run python -m src.audit` -> **Wynik: OK** (same pre-existing warnings only).

#### Anti-vacuity (attempt 2)

- Drain: temporary `break` after the first resolution in `drain` (attempt-1 behaviour) ->
  `test_quick_close_cannot_strand_the_rest_of_the_queue` **failed**
  (`assert [QueuedPlay(... s_retreat1 ...)] == []` - the retreat stranded). Restored; green.
- Interleave: temporary `0` in place of `q.ordinal` in `ordered()` ->
  `test_interleave_one_play_per_player_per_pass` **failed**
  (`['lead_rider', 'lead_rider'] != ['lead_rider', 'imp_rider']` - Alice#2 resolved second).
  Restored; green (13/13 in `test_queued_plays.py`).

### Attempt 3

Reviewer SHOULD_FIX: queue bookkeeping (`queued_play_seq` / `queued_play_chain` /
`queued_play_passes`) leaked in projected states - another player's `project_strict` showed
`queued_play_seq: 1` and the chain window key while `queued_plays == []` (a count/identity
leak, against "no count either").

#### Redaction design (per projection route)

- Single fix point: `visibility.redact_reaction_windows` (used by both `project_for_viewer`
  and `project_all_redacted`, hence also by `project_strict` for a network/spectator viewer)
  now clears the three fields to defaults via `_clear_queue_bookkeeping` - for EVERY projected
  viewer, owner included: the fields are global chain bookkeeping, not per-player data, and no
  consumer reads them from a projection (grep: only `core/queued_plays.py` writes/reads them
  on unprojected state; `frontend/src` has no reference at all; the `queuedPlays` web contract
  reads only the owner's entries).
- Routes verified: `StateEnvelope` network player -> `project_strict` -> redacted; web-data
  strict -> `project_strict` -> redacted; web-data local -> `project_for_viewer` /
  `project_all_redacted` -> redacted. Empty-players states (returned unprojected by the two
  projectors) also clear the fields now. The host/local `sees_everything` route bypasses
  projection entirely (`state_service.envelope`) - intentional, unchanged.
- Assertions in `test_queue_is_private_in_projection_and_web_data` (in
  `tests/test_queued_plays.py`; `tests/test_visibility.py` untouched): owner, other player,
  non-strict viewer and spectator projections all show
  `(queued_play_seq, queued_play_chain, queued_play_passes) == (0, "", {})` alongside the
  filtered `queued_plays`.

#### card_draw decisions (per discard path)

- `discard_action_cards` (first-N, candidates engine-chosen): reserved queued cards are
  EXCLUDED from the pool; the discard takes the first N of what remains.
- `discard_chosen_action_cards` (explicit list: player-chosen costs, objective payments,
  hand-limit choice - already guarded there - and elimination's whole-hand discard): NOT
  filtered centrally - silently dropping an explicitly chosen cost would break the paying
  effect, and elimination must be able to discard everything. Instead the return notice is
  now truthful: `queued_plays._return_entry` says "returned to your hand" only when the item
  actually is in hand (action card / promissory note checked; components always), else
  "did not resolve - <reason>".
- Test `test_first_n_discard_skips_reserved_and_notice_stays_truthful` covers both paths.
  (Random discard/steal exclusion from attempt 2 stands.)

#### Web-name coverage

- `test_queued_plays_web_names_for_promissory_and_component`: fabricated queued entries prove
  the `queuedPlays` name path for a promissory note ("Acquiescence") and a component
  ("Quash"), and that another viewer sees `[]` - the action-card path was already covered.

#### QA (attempt 3, targeted only per CPU constraint)

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_triggers.py tests/test_reaction_prefs.py tests/test_activity.py tests/factions/test_flows_action_cards.py tests/test_action_card_windows.py`
  -> **366 passed, 4 skipped, 1 failed** - the failure remains only the known pre-existing
  `test_provider_attribution_follows_the_card_module` (reactions_invasion line drift), not
  touched per instruction. **Fuzz smoke + full non-engine suite remain DEFERRED.**
- `uv run ruff check ...` (exact attempt-3 line) -> **All checks passed**.
- `uv run mypy ...` (exact attempt-3 line) -> **Success: no issues found in 29 source files**.
- `uv run python -m src.audit` -> **Wynik: OK** (same pre-existing warnings only).

#### Anti-vacuity (attempt 3)

- Redaction: temporary early-return in `_clear_queue_bookkeeping` ->
  `test_queue_is_private_in_projection_and_web_data` **failed** with the exact reviewer leak
  visible: `assert (2, '1|combat...round": 1}', {}) == (0, '', {})`. Restored; green.
- card_draw: temporary reserved-inclusive pool in `discard_action_cards` ->
  `test_first_n_discard_skips_reserved_and_notice_stays_truthful` **failed**
  (`['mb1', 'salvage'] != ['salvage', 'imp_rider']`). Restored; green.

Faction-component moment fallback (DURING/INSTEAD/no-spec -> pause moment) unchanged, still
the recorded ⚠️ ASSUMPTION pending the user's decision.

### Attempt 4

Reviewer SHOULD_FIX: a kept owner's `QueuedPlay.seq` IS the global enqueue counter - the
second queuer learned a play preceded them, violating "not even a count" through the entry.

#### Entry-level redaction (`src/core/visibility.py`)

- `redact_reaction_windows` now zeroes `seq` on every KEPT (owner's own) projected entry, after
  filtering to the viewer. Projections are deep clones (`GameState.clone()` =
  serialize+validate), so mutating the copies never touches the real state (test asserts the
  unprojected seqs stay `[1, 2]`). Verified by grep: no consumer reads `QueuedPlay.seq` from a
  projection - resolution/`ordered()` run on unprojected state in core; the `queuedPlays` web
  contract uses kind/id/name only; `frontend/src` has no reference.
- Empty-state branches (`project_for_viewer` / `project_all_redacted` with no players) now
  clear the `queued_plays` list itself as well as the bookkeeping fields (fabricated-entry
  case). Test `test_empty_state_projections_clear_the_queue_itself` covers all four routes
  (viewer, all-redacted, strict spectator, strict unknown) and input immutability. Assertions
  live in `tests/test_queued_plays.py` (`test_queue_is_private_in_projection_and_web_data`
  gained per-route `seq == 0` checks for owner/other/non-strict viewer);
  `tests/test_visibility.py` and `tests/test_reaction_window.py` needed no changes.

#### Component return notice (`src/core/queued_plays.py`, wording only)

- `_return_entry` for `COMPONENT` entries no longer says "returned to your hand" (a faction
  component is never in a hand): the notice is "…did not resolve - <reason>. The component is
  available again." Action-card/promissory notices keep "returned to your hand" only when the
  item actually is in hand (attempt-3 logic unchanged). Test
  `test_component_return_notice_never_claims_a_hand`: Quash queued in the agenda pause, then
  made illegal (strategy pool emptied) before resolution.

#### QA (attempt 4, targeted only per CPU constraint)

- `uv run pytest -q tests/test_queued_plays.py tests/test_visibility.py tests/test_reaction_window.py tests/test_activity.py tests/test_reaction_pause.py tests/test_tickets.py`
  -> **206 passed** (re-run after the status flip to `blocked`; `test_tickets.py` green with
  the question section present).
- `uv run ruff check src/core/visibility.py src/core/queued_plays.py src/core/game_state.py`
  -> **All checks passed**.
- `uv run mypy src/core/visibility.py src/core/queued_plays.py src/core/game_state.py`
  -> **Success: no issues found in 3 source files**.
- `uv run python -m src.audit` -> **Wynik: OK** (same pre-existing warnings only).
- **Fuzz smoke + full non-engine suite remain DEFERRED** (not run, per CPU constraint).

#### Anti-vacuity (attempt 4)

- Seq zeroing: temporary no-op in the entry loop ->
  `test_queue_is_private_in_projection_and_web_data` **failed** (`assert [2] == [0]` - the
  second queuer's entry exposed the global counter). Restored; green.
- Component wording: temporary `if False:` on the COMPONENT branch ->
  `test_component_return_notice_never_claims_a_hand` **failed** (notice lacked
  "did not resolve ... available again"). Restored; green.

#### End state of this attempt

The faction-component moment fallback (attempt 2, nit b) was the one open decision (answered by
the user 2026-12-11, see the director review below). Attempt-4 code (seq redaction, empty-state
clearing, component notice) stays.

### Director review 2026-12-11 (Opus) - fixes moved to T-0353

The code was committed as `2e02ccdf` by a parallel orchestrator session during this review. The
findings below are executed by **T-0353** (do not reopen this ticket); kept here for history.

User decision 2026-12-11 on the old question: **option A + INSTEAD as WHEN** - every window use
during a protective pause is queued (as 54.17 says: "every player plays as today ... queued
privately"); `TriggerKind.INSTEAD` maps to the `when` moment (`R_abilities.md:31`: replacing an
event is typical of "when"); components with no spec or a DURING trigger keep the open pause's
moment (54.12(d): the engine does not know their moment). Record this in `docs/rules/R54.md`
54.17 as a user decision (one bullet) in the same attempt.

Opus review findings to fix in attempt 5 (all are required; numbers are the reviewer's):

1. BLOCKER - queued promissory notes and component uses are announced at queue time: routers
   commit under the play label (`src/api/routers/promissory.py:105` `promissory:<pid>:<note>`,
   `src/api/routers/faction_components.py:166` `component-use:...`), and `derive_activity`
   (`src/core/activity.py:395-402`) builds "Alice played X" from the label alone; action cards leak
   through `GET /history` labels (`src/api/routers/action_cards.py:141`, `src/api/routers/history.py:46`).
   Fix: when the core result is a queued play (not a resolution), the router commits under a
   quiet label (e.g. `reaction-pause:queue`, add it to the quiet-label list in `activity.py`); the
   resolving commit (inside the drain of the `reaction-pause:release` settle) must produce the
   named play entry (fact) for each resolved play. Tests through the API for all three kinds:
   another player's Activity and `/history` show nothing at queue time and the named entry at
   resolution.
2. BLOCKER - Salvage Yard: `play_action_card` borrows (`src/core/action_cards.py:373`,
   `card_draw.borrow_salvage_yard_card` `src/core/card_draw.py:306-317`) before queueing, so the
   public yard/hand count change at queue time and an illegal return leaves the card in hand.
   Fix: enqueue from the un-borrowed state with a `from_yard` flag on the entry; borrow only at
   resolution; a returned yard play stays in the yard. Test.
3. Sabotage eligibility depends on hidden info: `card_hold.eligible_players`
   (`src/core/card_hold.py:117-127`) drops a player whose only cards are reserved. Revert that
   exclusion - eligibility from the public hand count as before; the reserved card is already
   unplayable via `playability`.
4. Returned play visible: (a) `resolve_next` drops the window key from `reaction_pause_seen`
   before trying (`src/core/queued_plays.py:279`); on `ValueError` (`:282-288`) put it back so no
   second pause opens for nothing; (b) queueing marks `played` (`action_cards.py:209`) so the
   grouped pass record omits the player even when the play later returns. Mark `played` only on
   actual resolution (coordinate with T-0346, which makes the record = eligible minus played).
   Also do not call `note_pause_played` on the refused-second-play path (nit 10).
5. New pause opens during the Sabotage hold: `drain` calls `reaction_pause.sync` right after
   `resolve_next` (`queued_plays.py:326-327`) and `sync` ignores `held_play`. Skip `sync` while
   `held_play` is set; when the hold releases, drop the window key again so the post-resolution
   pause opens after the effect lands. Rewrite `test_sabotage_still_answers_a_resolved_queued_card`
   to prove the order: hold -> effect -> new pause.
6. Random steal/discard: revert the reserved-card exclusions in `take_random_action_card` and
   `discard_random_action_cards` (`card_draw.py:375-379`, `:395-396`) - they leak the
   reservation; the queued play then fails its re-check and gets the existing truthful notice.
   (Same reasoning applies to the first-N discard of attempt 3 - revert it too unless a ruling
   says otherwise; keep player-chosen discards/hand limit excluding reserved cards, since that is
   the owner's own choice.)
7. Component queueing scope: `faction_components.py:872` queues any non-standing window use during
   any pause. Queue only when the use's window is one of the open pause's `PAUSE_POINTS` group;
   otherwise resolve as today.
8. Performance: `drain` clones the state on every settle even with an empty queue
   (`queued_plays.py:323`); early-return to the plain `sync` when `queued_plays` is empty.
9. Tests: core tests use `_end_pause` (`tests/test_queued_plays.py:79-85`), not `drain` /
   `step_settle`. Move them onto the real settle path and add: promissory + component plays via
   the API (finding 1), a returned play seen from another player's Activity and pause list
   (finding 4), the pause/hold order (finding 5), Salvage Yard (finding 2), a bot seat in a real
   drain cycle.
10. Run the deferred QA this time: fuzz smoke (`tests/engine/test_legal_windows.py`,
    `tests/engine/test_fuzz_games.py`) and the full non-engine suite, alone on the CPU.

11. Known red at HEAD since T-0313 (line drift), fix here because this ticket already edits the file:
    `tests/test_action_card_windows.py:210-211` hard-code `reactions_invasion.py:160`; derive the
    expected line from the provider function itself (`inspect.getsourcelines` of the
    `invasion_windows` helper / its decorator) instead of a literal.

Extra files owned by attempt 5 (beyond the list in `## Context`): `src/api/routers/promissory.py`,
`src/api/routers/faction_components.py`, `src/api/routers/action_cards.py`, `src/core/activity.py`,
`src/core/reaction_pause.py`, `docs/rules/R54.md` (one decision bullet),
`tests/test_action_card_windows.py`.
