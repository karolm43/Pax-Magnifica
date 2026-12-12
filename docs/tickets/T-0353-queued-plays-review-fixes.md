---
id: T-0353
title: Queued plays (T-0316) review fixes - nothing about a queued play leaks before it resolves
status: review
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

A card, note or component queued during a protective pause stays truly private until it resolves: no Activity or
history entry, no public hand/yard change, no Sabotage-window or random-discard difference that lets the table
infer it. After it resolves, the feed shows the normal "X played Y" entry, and the next pause opens only after the
effect has landed.

## Context

- T-0316 was committed (`2e02ccdf`) by a parallel orchestrator session while the director's Opus review
  (2026-12-11) rated it NOT MERGEABLE. This ticket carries the review fixes on top of `main`. Reviewer verified as
  correct: ordering (window age, WHEN before AFTER, per-player ordinal, `resolution_order`, seq) per `R54.md:108`
  and `R_abilities.md:62,69-74`; drain termination; probes on deep clones (no RNG/state leak); save defaults.
- User decision 2026-12-11 (director question): **option A + INSTEAD as WHEN** - every window use during a
  protective pause is queued (54.17: "every player plays as today ... queued privately"); `TriggerKind.INSTEAD`
  maps to the `when` moment (`docs/rules_tirules/R_abilities.md:31`: replacing an event is typical of "when");
  no spec / DURING keep the open pause's moment (54.12(d)). Today `faction_components.component_moment` maps
  INSTEAD to the fallback - change it and record the decision as one bullet in `docs/rules/R54.md` 54.17.
- No-leak rule: `docs/tickets/QUEUE.md:118-123`; `docs/rules/R54.md:107` ("not even a count").
- T-0346 (grouped pass record = eligible minus played) runs AFTER this ticket and relies on `played` meaning
  "actually resolved a play" (finding 4b).
- Known red at HEAD since T-0313: `tests/test_action_card_windows.py:210-211` hard-code
  `reactions_invasion.py:160` (line drift) - fixed here (step 11).

## Steps

1. BLOCKER - queue time is announced: routers commit a queued play under the play label
   (`src/api/routers/promissory.py:105` `promissory:<pid>:<note>`, `src/api/routers/faction_components.py:166`
   `component-use:...`, `src/api/routers/action_cards.py:141` `action-card:<id>`); `derive_activity`
   (`src/core/activity.py:395-402`) builds "Alice played X" from the label alone, and `GET /history`
   (`src/api/routers/history.py:46`, no guard) lists labels. Fix: when the core result is a queued play, the
   router commits under a quiet label (e.g. `reaction-pause:queue`, added to the quiet-label list in
   `activity.py`); the resolving settle (drain inside the `reaction-pause:release` commit) must produce the named
   play entry (fact) for each resolved play.
2. BLOCKER - Salvage Yard: `play_action_card` borrows (`src/core/action_cards.py:373`,
   `card_draw.borrow_salvage_yard_card` `src/core/card_draw.py:306-317`) before queueing, so the public yard and
   hand count change at queue time and an illegal return leaves the card in hand. Enqueue from the un-borrowed
   state with a `from_yard` flag on the entry; borrow only at resolution; a returned yard play stays in the yard.
3. Sabotage eligibility from hidden info: `card_hold.eligible_players` (`src/core/card_hold.py:117-127`) drops a
   player whose only cards are reserved. Revert - eligibility from the public hand count as before (the reserved
   card is already unplayable via `playability`).
4. Returned play visible: (a) `resolve_next` drops the window key from `reaction_pause_seen` before trying
   (`src/core/queued_plays.py:279`); on `ValueError` (`:282-288`) put it back; (b) queueing marks `played`
   (`action_cards.py:209`) so the pass record omits a player whose play later returns - mark `played` only on an
   actual resolution; never on the refused-second-play path.
5. New pause opens during the Sabotage hold: `drain` calls `reaction_pause.sync` right after `resolve_next`
   (`queued_plays.py:326-327`) and `sync` ignores `held_play`. Skip `sync` while `held_play` is set; when the hold
   releases, drop the window key again so the post-resolution pause opens after the effect lands.
6. Random steal/discard: revert the reserved-card exclusions in `take_random_action_card` and
   `discard_random_action_cards` (`card_draw.py:375-379`, `:395-396`) and the first-N engine discard (T-0316
   attempt 3) - they leak the reservation; the queued play then fails its re-check and gets the existing truthful
   notice. Player-chosen discards / hand-limit choices keep excluding reserved cards (the owner's own choice).
7. Component queue scope: `faction_components.py:872` queues any non-standing window use during any pause. Queue
   only when the use's window is in the open pause's `PAUSE_POINTS` group; else resolve as today.
8. Performance: `drain` clones the state on every settle even with an empty queue (`queued_plays.py:323`);
   early-return to the plain `sync` when `queued_plays` is empty.
9. `faction_components.component_moment`: INSTEAD -> `when` (decision above); `docs/rules/R54.md` 54.17 bullet.
10. Tests: core tests use `_end_pause` (`tests/test_queued_plays.py:79-85`), not `drain` / `step_settle`. Move them
    onto the real settle path and add: promissory + component plays via the API with another player's Activity
    and `/history` empty at queue time and named at resolution (1); Salvage Yard queue + illegal return (2);
    Sabotage window opens identically with/without a reserved card (3); a returned play seen from another
    player's Activity and pause list, no second pause (4); order hold -> effect -> new pause, rewriting
    `test_sabotage_still_answers_a_resolved_queued_card` (5); random discard can hit a reserved card and the
    owner gets the notice (6); a bot seat in a real drain cycle.
11. `tests/test_action_card_windows.py:210-211` - derive the expected line from the provider function
    (`inspect.getsourcelines`) instead of the literal `reactions_invasion.py:160`.

## Done when

- Every step-10 test green; another player's projection, Activity and `/history` are byte-identical with and
  without a queued play until it resolves.
- The deferred QA finally runs: fuzz smoke and the full non-engine suite, alone on the CPU.

## QA

```bash
uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_activity.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src/core/queued_plays.py src/core/action_cards.py src/core/card_draw.py src/core/card_hold.py src/core/faction_components.py src/core/activity.py src/api/routers/promissory.py src/api/routers/faction_components.py src/api/routers/action_cards.py tests/test_queued_plays.py
uv run python -m src.audit
```

## Out of scope

- Frontend (T-0317); the grouped pass record membership (T-0346); combat pause keys (T-0348).

## Result

Per-step changes (all in the ticket's file list; `src/core/reaction_pause.py` needed no edit):

1. **Quiet queue commits + named resolution.** Routers (`promissory`, `faction_components`,
   `action_cards`) detect a queued/refused outcome via `queued_plays.queue_outcome` and commit
   under `reaction-pause:queue` (added to `_QUIET_PREFIXES` in `activity.py`), so neither the
   Activity feed nor `/history` labels name the play. `queued_plays.resolve_next` records an
   actual resolution (`_note_resolved` ability-note) which `activity.py` renders as a
   `queued_played` fact - the resolving settle names every resolved play for all three kinds.
2. **Salvage Yard.** `play_action_card` no longer borrows before queueing: the entry carries a
   `__from_yard` marker in its params (the flag lives on the entry; `game_state.py` is out of
   scope, so no new `QueuedPlay` field), only the validation probe borrows on its clone, and
   resolution borrows for real. A returned yard play stays on the yard (truthful notice).
3. **Sabotage eligibility.** `card_hold.eligible_players` reverted to the public hand count;
   reserved-card filtering removed (plus the now-unused imports in `card_hold`/`card_draw`).
4. **Returned play visible.** (a) `resolve_next` restores the window key on `ValueError`
   (`_remember_window`), so no second pause opens. (b) Queueing no longer calls
   `note_pause_played` in `action_cards`/`faction_components` (only actual resolution marks):
   a returned player stays in the grouped pass record, a resolver is excluded via the
   resolution facts. (Note: `promissory_play.py` still marks at queue time - that file is
   outside this ticket's scope; T-0346 owns the pass-record membership.)
5. **Hold ordering.** `drain` never syncs while `held_play` stands, and `resolve_next`
   re-remembers the window key while the card waits in the hold; the key rides in the held
   window (`__queued_pause_key`, moved out of effect params in `action_cards`) and
   `card_hold.resolve` drops it when the effect lands, so the next pause opens after the
   effect - before the next queued resolution when the queue is non-empty.
6. **Random pools.** Reserved exclusions reverted in `take_random_action_card`,
   `discard_random_action_cards` and the first-N `discard_action_cards`; player-chosen and
   hand-limit choices unchanged (still exclude via their own paths).
7. **Component scope.** `faction_components.play` queues only when the component's own
   classified window point `(event, moment)` is in the open pause's `PAUSE_POINTS` group
   (`_component_point` via `classify_window` on the catalog phrase; no-spec/DURING falls back
   to the pause moment and queues); otherwise it resolves as today.
8. **Perf.** `drain` early-returns to the plain `sync` (no clone) when the queue is empty.
   Behaviour unchanged - no anti-vacuity run (pure optimisation).
9. **INSTEAD -> WHEN** in `_TRIGGER_MOMENT`, plus the one 54.17 bullet in `docs/rules/R54.md`
   (user decision 2026-12-11).
10. **Tests on the real settle path.** `_end_pause` now releases + `step_settle.settle_step`
    (the server's drain). New/rewritten: `test_promissory_play_via_api_is_silent_until_it_resolves`,
    `test_component_play_via_api_is_silent_until_it_resolves` (quiet label, no Activity/history
    mention at queue; `queued_played` fact + effect at resolution),
    `test_salvage_yard_card_queues_unborrowed_and_returns_to_the_yard`,
    `test_salvage_yard_card_borrows_only_at_resolution`,
    `test_sabotage_eligibility_identical_with_and_without_a_reserved_card`,
    `test_returned_play_stays_visible_and_opens_no_second_pause` (pass record + key restored +
    no second pause), `test_component_use_outside_the_pause_group_resolves_at_once`,
    `test_instead_trigger_maps_to_the_when_moment`,
    `test_bot_seat_queued_play_resolves_in_a_real_drain_cycle`; rewritten for the new
    semantics: `test_combat_pause_resolves_active_player_first_with_a_pause_between`
    (hold -> effect -> new pause -> retreat), `test_sabotage_still_answers_a_resolved_queued_card`,
    `test_random_discard_and_steal_can_hit_reserved_cards`,
    `test_first_n_discard_can_hit_reserved_and_notice_stays_truthful`,
    `test_reserved_card_is_excluded_everywhere` (Sabotage part flipped), the T-0333 test in
    `test_activity.py`, and two scenarios in `test_flows_action_cards.py`
    (`test_two_plays_in_one_pause_resolve_in_rule_order`,
    `test_ancient_burial_sites_plays_in_the_agenda_start_pause` - hold-aware sequences).
11. Provider line derived via `inspect.getsourcelines(reactions_invasion.invasion_windows)`.

### Anti-vacuity

Each production change was temporarily reverted by editing only my own files, the named test
run red, then restored and run green (final green run: 29 passed for the AV-affected subset;
full targeted list below):

- Step 1 (router label forced to the play label): `test_promissory_play_via_api_is_silent_until_it_resolves`
  FAILED - `'reaction-pause:queue' in ['initial', 'promissory:p2:favor']`.
- Step 2 (enqueue from the borrowed state): both Salvage tests FAILED - yard emptied at queue
  time (`legendary_cards.get("garbozia")` None != `["mb1"]`).
- Step 3 (reserved filter restored): `test_sabotage_eligibility_identical_...` FAILED -
  `eligible_players == []` vs `["p2"]`.
- Step 4a (key not restored): `test_returned_play_stays_visible_...` initially stayed GREEN -
  the settle's `sync` re-adds the key, masking the bug; the test now also asserts on
  `resolve_next` directly, and with the fix disabled FAILED on
  `pause_key in returned.reaction_pause_seen` (`[]`).
- Step 4b (queue-time `note_pause_played` restored): `test_returned_play_stays_visible_...`
  and `test_reactions_passed_excludes_a_player_who_played_a_card` FAILED
  (`pause.played == ['p1']` vs `[]`).
- Step 5 (sync during hold + no put-back): `test_combat_pause_resolves_...` FAILED -
  `reaction_pause` opened during the hold. Step 5b (marker drop disabled in
  `card_hold.resolve`): same test FAILED - the retreat resolved before the post-effect pause
  (Morale Boost effect already expired with the combat).
- Step 6 (reserved filter restored in random discard): `test_random_discard_and_steal_can_hit_reserved_cards`
  FAILED - `chosen == []` vs `["mb1"]`.
- Step 7 (queue any window use): `test_component_use_outside_the_pause_group_resolves_at_once`
  FAILED - Quash queued (`queued_plays == [ability:quash]`).
- Step 9 (INSTEAD unmapped): `test_instead_trigger_maps_to_the_when_moment` FAILED -
  `'after' == 'when'`.
- Step 8: behaviour-identical optimisation, no red/green run (see above).
- Step 11: the hard-coded `:160` assertion was the known red at HEAD; the derived line is
  green now (and follows T-0318's docstring shift automatically).

### Yin Direct Hit test (orchestrator note)

`tests/factions/test_rulings_yin.py::test_devotion_sustain_potem_direct_hit` still fails
(`assert 2 == 1` at :719) with my changes, exactly as at clean HEAD. Reproduced by hand:
after the opponent's Sustain Damage a protective pause stands open
(`unit.sustain_damage/after`, eligible `["p1"]`); playing `dh1` QUEUES it there
(`queued_plays=[p1 dh1]`, card still in hand, no hold) - correct 54.17 behaviour since
T-0316. The test then calls only `flow.finish_hold()` (a no-op: nothing is held) and never
releases the pause, so the effect never lands. Cause is in the test's cadence, not in this
ticket's production changes (queueing in the sustain pause is unchanged by T-0353); the fix
is `flow.pass_reactions()` before `flow.finish_hold()` in that test - outside this ticket's
file list, so not applied here. Left as a known-red for a follow-up ticket touching
`tests/factions/test_rulings_yin.py`.

### QA

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_activity.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py`
  -> **315 passed, 4 skipped**.
- `uv run pytest -q tests/factions/test_rulings_yin.py::test_devotion_sustain_potem_direct_hit`
  -> 1 failed (pre-existing, see above; not caused by this ticket).
- `uv run ruff check src tests` -> **All checks passed**.
- `uv run mypy src/core/queued_plays.py src/core/action_cards.py src/core/card_draw.py src/core/card_hold.py src/core/faction_components.py src/core/activity.py src/api/routers/promissory.py src/api/routers/faction_components.py src/api/routers/action_cards.py tests/test_queued_plays.py`
  -> **Success: no issues found in 10 source files**.
- Skipped per orchestrator instruction (runs alone on the CPU): fuzz/full non-engine suite,
  `uv run python -m src.audit`. No frontend QA (out of scope).

Open questions: none blocking. Two scope notes for the orchestrator: (1) the `__from_yard` /
`__queued_pause_key` markers ride in entry params / held window dicts because
`game_state.py` was out of scope - a `QueuedPlay.from_yard` field would be cleaner if a
follow-up ticket may touch `game_state.py`; (2) `promissory_play.py` queue-time
`note_pause_played` (step 4b for notes) awaits T-0346.

### Attempt 2

Orchestrator decision 2026-12-12, for director review: a queued play must be externally
indistinguishable from that player's pass. The queue commit uses exactly the same
label/shape as that player's pass commit (`reaction-pause:pass:<player>`), the player
counts as having answered the window (quick close applies), and no second answer/commit
from that player follows in the same window. One commit per queue, exactly like a pass -
seq/broadcast/state-version pattern identical (asserted byte-for-byte, see below).

Changes (scope widened by the orchestrator: `promissory_play.py`, `game_state.py` fields,
frontend `describeActivity` + test, `test_rulings_yin.py`):

- **Blocker 1.** All three routers commit a queued play under `reaction-pause:pass:<player>`
  (the `reaction-pause:queue` quiet label is gone; `/history` needs no edit). Successful
  queueing now calls `queued_plays.mark_answered`: the player joins `pause.passed` and
  `reaction_window.settle_quick` runs, so a last answer quick-closes exactly like a pass.
  A later pass raises "already passed"; a second play is refused with the private notice.
- **Blocker 2.** `promissory_play.play` no longer calls `note_pause_played` at queue time
  (nor on the refused path - marking now happens only on a successful enqueue via
  `mark_answered`, and `played` only via `_play_now`'s actual resolution).
- **Should-fix 3.** `queue_outcome` for components is gated by the new
  `faction_components.would_queue` in the router: a standing/out-of-group use that resolves
  today keeps its named `component-use:` label even with a play pending.
- **Should-fix 4.** Internal markers are real fields now: `QueuedPlay.from_yard` and
  `HeldPlay.queued_pause_key` (defaults False/None for old saves), passed as typed kwargs
  (`queued_from_yard`/`queued_pause_key`) by `queued_plays._resolve_entry` only. Client
  `__*` params are stripped at the three core entry points (`play_action_card`,
  `promissory_play.play`, `faction_components.play`).
- **Should-fix 5.** `queued_played` case in `describeActivity.tsx` (promissory note played /
  component used via `componentName` / action card played, suppressed when the discard fact
  already says it) + `describeActivity.queuedPlays.test.tsx` (4 cases). Backend coverage:
  `test_activity.py` queued-play facts (attempt 1) still green.
- **Should-fix 6 / Done-when.** `test_queue_is_byte_identical_to_a_pass_for_other_players`:
  two API games (pass vs queue) - `/history` (labels + seqs), `/history/activity`, and
  `project_strict` JSON for two other players are byte-identical until resolution.
- **Should-fix 7 (Yin).** `test_devotion_sustain_potem_direct_hit` now calls
  `flow.pass_reactions()` before `flow.finish_hold()` - **green** (whole file in QA below).
- **NITs.** Drain reuses `_window_live` (copy + noqa gone); one shared
  `queued_plays.pause_points` lookup used by `target_pause_key` and
  `faction_components._in_pause_group`; one `_append_ability_note` helper in
  `queued_plays`; `test_flows_action_cards.py` ABS scenario pins
  hold -> effect -> new pause explicitly. Two further flow scenarios adapted to the
  queue-as-answer quick-close cadence (morale boost sole-answer, parley).
- Tests updated for the new semantics: bot seat already answered (no pass candidate),
  quick-close test (pause already closed by the answers), play-then-pass in
  `test_activity.py` (second pass now raises), API label assertions
  (`reaction-pause:pass:<player>`), `test_injected_internal_markers_are_ignored` (new).

#### Attempt 2 anti-vacuity

Each fix temporarily reverted (edit-tool only), named test red, restored green:

- Blocker 1a (queue label back to `reaction-pause:queue`): equality test FAILED -
  `reaction-pause:queue` vs `reaction-pause:pass:p1` in `/history`.
- Blocker 1b (`mark_answered` no-op): bot test + promissory API test FAILED -
  `'p2' in passed` (`['p3']`).
- Blocker 2 (queue-time `note_pause_played` restored in promissory): promissory API test
  FAILED - `pause.played == ['p2']` vs `[]`.
- Should-fix 3 (`would_queue` gate removed): component-label test FAILED -
  `reaction-pause:pass:p1` instead of `component-use:ability:quash:p1`.
- Should-fix 4 (param strip removed): injected-markers test FAILED - injected `__*` keys
  present in the stored entry params.
- Should-fix 5 (frontend case renamed away): vitest FAILED - 3 of 4 queuedPlays cases
  (facts render nothing).
- Yin: was red at HEAD and in attempt 1 (`assert 2 == 1`); the `pass_reactions()` fix is
  the proven difference - green now.

#### Attempt 2 QA

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_activity.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_rulings_yin.py tests/test_network_game.py`
  -> **390 passed, 4 skipped** (Yin test green).
- `uv run ruff check src tests` -> **All checks passed**.
- `uv run mypy <ticket list> src/core/promissory_play.py` -> **Success: no issues found in 11 source files**.
- Frontend (`frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean;
  `npx eslint src/domains/game-shell/components/ActivityPanel` clean;
  `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> **29 files, 97 tests passed**.
- Skipped per instruction: full suite / `tests/engine`.

#### Open for director

- Cancelled held play: when Sabotage cancels a held card via `cancel_in_place`
  (`card_hold.py`), its `queued_pause_key` is NOT dropped from `reaction_pause_seen`
  (left as-is per reviewer instruction) - so no post-cancellation pause opens for that
  window; queued plays behind it still resolve via the drain's own key drop. Whether a
  cancellation should re-open the window's pause is a rules call for the director.
- A refused second play still produces one commit (the private notice must persist);
  its label is pass-shaped and it carries no public facts, but it is a second commit
  in the window if a client force-submits it via the API (the UI cannot: the card is
  unplayable and the player has already answered).
  **Superseded by attempt 3** (director fix 6): refusals raise `ValueError` (422, no commit).

### Attempt 3

Orchestrator decision 2026-12-12, for director review: pass-then-play and second queued
plays in the same protective pause are refused with `ValueError` (HTTP 422, NO commit),
citing `docs/rules_tirules/R_abilities.md:73` (a player who declined may come back only
after someone else resolved) - and nothing resolves inside a protective pause, so there
is no legal come-back within the same window.

Changes:

- **Blocker 1.** `queued_plays.enqueue_or_notice` raises `ValueError("<player> has already
  passed.")` (mirroring `pass_pause`) when the seat is already in `pause.passed` for the
  pause's window - for action cards, notes and components alike, before any commit.
  `tests/test_activity.py`'s pass-then-play scenario rewritten to the new rule (refused;
  player stays a plain passer in the record).
- **Blocker 2.** The one-per-player refusal is now the same `ValueError` raise carrying the
  former notice text (422, no commit, no state change - the clone is discarded). While a
  play is pending, `playability` marks every other card/note/component unplayable with
  `queued_plays.PENDING_REASON` (action cards, promissory notes, faction components), so
  the UI cannot drag a second one.
- **Should-fix 3.** A queue from a seat outside `pause.eligible` raises
  `ValueError("<player> is not asked to react in this window.")` (mirrors `pass_pause`).
- **Should-fix 4.** Byte-identity test extended: pass-then-play (422, history unchanged vs
  a plain pass), refused second play (422, unchanged vs queue-once), promissory route and
  component route as first answers vs plain passes - each comparing `/history` labels+seqs,
  Activity, and other players' projections (`_assert_same_public_view`, actor excluded).
- **Mypy (5).** `tests/test_activity.py:2993` union-attr fixed (`assert ... is not None`).
- **NITs.** Chose redaction over the comment fix: `visibility.redact_reaction_windows`
  now clears `HeldPlay.queued_pause_key` in every projection (asserted in the
  injected-markers test). `faction_components.play` calls the shared `would_queue`
  instead of repeating standing/group checks.
- Adaptations forced by the new refusals: the returned-play test now queues first (pass-
  then-play is illegal) and asserts the queue-as-answer; the two Political Stability flow
  scenarios deal the card BEFORE the return pause opens (a holder dealt it afterwards was
  engine-auto-passed and may no longer queue - the sole-eligible answer now quick-closes,
  so the effect lands in the play commit); Salvage Yard tests clear the holder's auto-pass
  (the engine ignores yard cards there) and use a hand card so the seat is eligible.

#### Attempt 3 anti-vacuity

Temporarily reverted (edit-tool on my own files), named test red, restored green:

- Blocker 1 (passed check disabled): `test_queue_is_byte_identical_...` and
  `test_reactions_passed_excludes_a_player_who_played_a_card` FAILED ("DID NOT RAISE").
- Blocker 2 (notice-return restored): `test_second_play_in_the_same_pause_is_refused_without_a_commit`
  and the byte-identity test FAILED (second play returned 200 instead of 422).
- Should-fix 3 (eligible check disabled): `test_play_from_a_seat_not_asked_to_react_is_refused`
  FAILED ("DID NOT RAISE").
- Blocker 2 playability (pending check disabled in `action_cards.playability`):
  `test_reserved_card_is_excluded_everywhere` FAILED (other card playable with the window
  reason instead of the pending reason).
- Visibility nit (redaction disabled): `test_injected_internal_markers_are_ignored` FAILED
  (projected `queued_pause_key` leaked the pause key).

#### Attempt 3 QA

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_activity.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_rulings_yin.py tests/test_network_game.py`
  -> **391 passed, 4 skipped**.
- `uv run ruff check src tests` -> **All checks passed**.
- `uv run mypy <every touched src/tests file: 3 routers, action_cards, activity, card_draw,
  card_hold, faction_components, game_state, promissory_play, queued_plays, visibility,
  test_flows_action_cards, test_rulings_yin, test_action_card_windows, test_activity,
  test_queued_plays>` -> **Success: no issues found in 17 source files**.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean;
  `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock`
  -> **41 files, 146 tests passed** (playability reason text is backend-only; no frontend
  change was needed for it to reach the hand - BottomHandDock renders the reason).
- Skipped per instruction: full suite / `tests/engine`.

### Attempt 4

Per `### Director review 2026-12-12` fixes 1-6 plus the orchestrator's re-review items 7-11:

1. **Cancel reopens the window** (`card_hold.cancel_in_place` now calls
   `_drop_queued_pause_key`): a Sabotage or Instinct Training cancellation of a held queued
   play drops the key, so the next settle opens a fresh pause for that window before newer
   queued plays resolve. Tests: `test_sabotage_still_answers_a_resolved_queued_card`
   (adapted tail) and `test_instinct_training_cancel_of_a_held_queued_card_reopens_the_pause`.
2. **`queue_outcome` simplified**: true only when a NEW queue entry appeared (dead
   pending-branch removed; refusals raise in core, so nothing else needs detecting).
   Test: `test_queue_outcome_true_only_for_a_new_entry`; the attempt-2 named-label test for
   a resolving-today component with a pending play stays green via `would_queue`.
3. **`mark_answered` shares `pass_pause`'s close logic**: new
   `reaction_pause.answer_pause` helper used by both `pass_pause` and `mark_answered`;
   it no longer calls `reaction_window.settle_quick` (which also settled an open hold).
   No behavioural test distinguishes them at queue time (no hold can stand while a pause
   is open) - treated as a by-construction refactor, like attempt 1 step 8.
4. **Post-effect sync from the released hold's key**: `_drop_queued_pause_key` records
   `GameState.released_hold_window_key` (new field, default `""`, redacted in projections);
   `drain` consumes it and decides the pre-resolution sync from that key, not
   `ordered(work)[0]`. Test: `test_drain_waits_for_the_released_holds_post_effect_pause`.
5. **Frontend names asserted**: `describeActivity.queuedPlays.test.tsx` now asserts
   "Political Favor" and "Quash" by name (both resolve in the test data).
6. "Open for director" item 2 marked superseded (director fix 6).
7. **Hold-rewind bypasses closed**: (a) the `/action-card/playable` override skips
   reserved/pending reasons; (b) `hold_rewind.is_irreversible_step` blocks steps changing
   `queued_plays` and steps taken inside an open pause (a pause merely opening in `nxt`
   does not block - that regressed the assignment window's `hold_seq`, fixed by checking
   `prev` only); (c) `/hold/play` at the current seq uses `queue_outcome` + the pass label.
   API repro tests in `tests/test_hold_rewind.py`: own rewind, other player's wipe attempt,
   playable-override, current-seq label - all with `/history` checked.
8. **`PENDING_REASON` scoped**: applied only when the new play would itself queue
   (`target_pause_key(...) is not None` for cards/notes, `would_queue` for components), so
   Sabotage during a hold stays playable and its owner is not auto-passed. Test:
   `test_pending_play_does_not_block_sabotage_during_the_hold` (through `playability`).
9. **Yard eligibility**: `reaction_pause.eligible_players` counts public Salvage Yard cards
   like hand cards. Test: `test_salvage_yard_card_counts_for_pause_eligibility`.
10. **R54 bullets**: refusals are 422 with no commit (R_abilities:72-73); ⚠️ ASSUMPTION
    bullet for auto-passed-at-open counting as declined (behaviour unchanged).
11. **`queue_outcome` docstring** rewritten for the new shape (fix 2).

#### Attempt 4 anti-vacuity

Temporarily reverted (edit-tool on my own files), named test red, restored green:

- Fix 1 (drop removed from `cancel_in_place`): sabotage-cancel and Instinct tests FAILED
  (`reaction_pause is None` where a fresh pause was asserted).
- Fix 2 (pending branch restored): `test_queue_outcome_true_only_for_a_new_entry` FAILED
  (True for an unchanged pending entry).
- Fix 4 (drain back to `ordered(work)[0]`): `test_drain_waits_for_...` FAILED (no pause;
  newer entry resolved instead of waiting).
- Fix 7a+7b together (clauses + playable skip removed): `test_hold_rewind_cannot_drop_a_queued_play`
  FAILED (override re-enabled the pending player's imp_rider: `playable True`).
- Fix 7c (current-seq queue check disabled): `test_hold_play_at_current_seq_...` FAILED
  (label `action-card:lead_rider` instead of the pass label).
- Fix 8 (pending reason unconditional): `test_pending_play_does_not_block_sabotage_...`
  FAILED (sabo1 `playable False` with the pending reason).
- Fix 9 (yard clause disabled): `test_salvage_yard_card_counts_for_pause_eligibility`
  FAILED (`eligible == ['p2']`).
- Fix 3: by-construction refactor (see above) - no red/green run. Fix 5: attempt 2's
  case-removal red run still stands; attempt 4 strengthened the assertions to the names.

#### Attempt 4 QA

- `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_action_cards.py tests/test_promissory_play.py tests/test_faction_components.py tests/test_visibility.py tests/test_activity.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_rulings_yin.py tests/test_network_game.py tests/engine/test_legal_windows.py tests/test_hold_rewind.py`
  -> **473 passed, 4 skipped**.
- `uv run ruff check src tests` -> **All checks passed**.
- `uv run mypy <every touched file: 4 routers, action_cards, activity, card_draw, card_hold,
  faction_components, game_state, hold_rewind, promissory_play, queued_plays,
  reaction_pause, visibility + 5 test files>` -> **Success: no issues found in 21 source files**.
- Frontend: `tsc --noEmit` clean; vitest ActivityPanel + BottomHandDock ->
  **41 files, 146 tests passed**.
- Skipped per instruction: full suite / fuzz (orchestrator runs them alone afterwards).

### Attempt 5

1. **Hold-rewind wording leak.** `hold_rewind.is_irreversible_step` now returns ONE neutral
   reason ("Inside a protective reaction pause") for both the queue-change and in-pause
   cases, so `limitReason`/422 texts no longer reveal that a play queued. API test
   `test_hold_rewind_responses_identical_pass_vs_queue`: p3's `/hold/candidates` and
   `/hold/play` responses are byte-identical after p1 passes vs after p1 queues.
2. **Engine legal enumeration.** `legal.py` drops the `auto and` condition: any seat in
   `pause.passed` - and any seat not in `pause.eligible` - gets no reaction plays with
   `reactions=True`. Test `test_passive_auto_passed_bot_is_offered_no_reaction_play`
   (control offered / passed not offered / not-eligible not offered; the not-eligible leg
   is the one only this gate blocks).
3. **`QUEUED_REASON` constant** next to `PENDING_REASON`, used in the three playability
   paths and the playable router override (pure refactor; string unchanged).
4. **`drain` empty-queue path** now also clears `released_hold_window_key`. Test:
   `test_drain_empty_queue_consumes_the_released_hold_key`.
5. **Answered playability reason.** After answering (manual pass, auto-pass, or queue),
   cards/notes/components that would queue in this pause show the private
   `ANSWERED_REASON` ("You already answered this window.") instead of offering a drag that
   422s. Test: `test_playability_after_answering_shows_the_answered_reason`.

Flow-scenario adaptations (tests encoding the old immediate-resolution behaviour; each now
elapses the pause after the play, per `test_flows_keleres.py` note from the orchestrator):
`test_keleres_rider_przez_api` (x3 variants), `test_cavalry_w_walce_dwoch_innych_graczy`,
`test_pax_antivirus_in_a_space_combat_round`,
`test_pax_political_favor_predicts_an_agenda_outcome`,
`test_pax_tekklar_at_a_ground_combat_start`,
`test_pax_promise_of_protection_against_a_third_player`,
`test_pax_promise_of_protection_takes_the_holders_ship_from_the_board` (additionally stops
advancing past the round-start window: at combat start the defender has no retreat, so
`_advance_to_round_start` overshoots to ROLL where the window depends on the
`announce_opened` trace; the window is open at ANNOUNCE), `test_pax_war_funding_rerolls_only_your_dice`,
`test_political_favor_u_rywala`. No core behaviour changed for these - the notes queue in
their pauses (54.17) and resolve when the pause elapses, which is what the tests now do.

#### Attempt 5 anti-vacuity

Temporarily reverted (edit-tool on my own files), named test red, restored green:

- Item 1 (revealing wording restored): `test_hold_rewind_responses_identical_pass_vs_queue`
  FAILED - candidates `limitReason` differed
  ("A play was queued in a protective pause" vs "Inside a protective reaction pause").
- Item 2 (`auto and` condition restored): `test_passive_auto_passed_bot_is_offered_no_reaction_play`
  FAILED on the not-eligible leg (rider offered to a seat not asked).
- Item 4 (clear removed on empty drain): `test_drain_empty_queue_consumes_the_released_hold_key`
  FAILED (key lingered).
- Item 5 (answered block disabled): `test_playability_after_answering_shows_the_answered_reason`
  FAILED.
- Item 3: string-identical refactor, verified by the full suite staying green.

#### Attempt 5 QA

- `uv run pytest -q <attempt-4 targeted list> tests/engine/test_legal_windows.py tests/test_hold_rewind.py`
  -> **479 passed, 4 skipped**.
- `uv run pytest -q tests/factions -k "rider or flows" -n auto` -> **416 passed**;
  `tests/factions/test_flows_keleres.py` -> **15 passed**.
- `uv run ruff check src tests` -> clean on every file this ticket touches; the only errors
  are in `tests/test_pax_agendas_0.py` / `tests/test_pax_leaders_a.py` (parallel builder's
  uncommitted work, not mine - left alone).
- `uv run mypy <touched files incl. engine/legal.py>` -> **Success: no issues found in 13
  source files**; the four edited flow-test files separately -> **Success: 4 files**.
- Frontend: `describeActivity.queuedPlays.test.tsx` **4 passed**;
  `tsc --noEmit` and the full ActivityPanel+BottomHandDock vitest are currently blocked by a
  parallel builder's uncommitted `frontend/src/entities/data/planets.ts` rewrite
  (5x TS2322 `"LIGHTNING"` not assignable to `PlanetType`; 4 unrelated vitest failures in
  relics/exploration/reveal tests that read planet data). My frontend file is unaffected;
  rerun those two commands once that tree change lands.
- Skipped per instruction: full suite / fuzz.

### Attempt 5b

User decision (2026-12-12, via orchestrator): a player auto-passed at pause open
(preference / AFK / passive bot) counts as having declined and cannot play in that pause
- current behaviour confirmed. The 54.17 ⚠️ ASSUMPTION bullet in `docs/rules/R54.md` is
now recorded as a user decision with the `R_abilities.md:72-73` basis. Docs-only change.

### Attempt 6

Reviewer nit: `drain`'s empty-queue early return now applies the same
`held_play is None` guard as the non-empty path before `reaction_pause.sync`, so a
counter release leaving a hold set with an empty queue cannot open a pause during the
hold. New sibling test `test_drain_empty_queue_opens_no_pause_during_a_hold` (real hold
from a queued Morale Boost, released key forgotten from seen): with the guard removed the
test fails (pause opens during the hold); with it, green.
QA: `uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py`
-> **90 passed**; `ruff check` on `queued_plays.py` + its test clean; `mypy queued_plays.py` clean.

### Attempt 9

Files touched: `src/engine/legal.py`, `tests/test_settle_label_classification.py`,
`tests/test_flows_agenda.py`, `tests/test_queued_plays.py` (held-release repro test),
this ticket. (The router label ternaries inlined in attempt 7 were already in the tree;
the working copy's `hold.py` keeps that form.)

1. **Agenda flows** (test fixes): `test_rider_order_through_api` now elapses the pause
   between the two rider plays (pass_reactions + finish_hold per rider - the second play
   in the same pause correctly 422s), and `test_hack_election_przez_api_glosujacy_ostatni`
   elapses the pause before finishing the hold so Hack Election resolves and reorders the
   vote. Every original assertion kept; no core change (queueing is correct).
2. **Settle walker** (`tests/test_settle_label_classification.py`): the walker now
   resolves a local `label` variable through its assignments in the same scope (per
   function, all branches), so JoinedStr heads in `hold.py` are classified as prefixes
   (`hold-rewind:` via `_NAMES`, incl. the bare-name form). This also surfaces three real
   labels previously hidden behind variables - `component-action:`, `turn:end`,
   `turn:end-blocked` - now classified in SETTLED. Unit test:
   `test_variable_label_resolves_through_local_assignments`.
3. **Release gates** (`src/engine/legal.py`): `HeldRelease`/`ReactionPauseRelease` are
   offered only when core would accept them - gated on the publicly visible expiry bound
   plus the exact bluff early-close condition as far as the view can know it: the new
   `_release_due` helper returns true at/after `opened_at + seconds` (visible), or, when
   bluffing (quick windows + jitter), at/after the bluff lower bound
   `opened_at + min(seconds, BLUFF_MIN_FRACTION * jitter)` - the earliest moment a bluff
   `closes_after` can have elapsed. The bluff `closes_after` itself is redacted from
   every projection, so this lower bound is the exact condition available to the
   enumeration: simulations that jump their clock to the true end pass it immediately
   (Titans stays green), while coarse-clock fuzz drivers never enumerate inside the
   uncertain interval (verified below). Eligible+passed gating from attempt 8 kept.
   The REACTION-only fall-through from attempt 8 is unchanged.

#### Attempt 9 anti-vacuity

- Fix 2 (assignment resolution disabled): walker unit test AND the rot test FAILED
  (`'component-action:'` unseen - a real variable label); restored -> green.
- Fix 3 (`_release_due` disabled): Titans test FAILED (stall at the bluff
  `closes_after`, round 1); restored -> green. (The pre-fix state also reproduced
  seed 125's `{'held_release': 8}` from deferred QA.)
- Fix 1: the original failures are the red evidence (second rider 422 "already have a
  play queued"; Hack Election still queued at assertion time).

#### Attempt 9 QA

- `uv run pytest -q tests/test_flows_agenda.py tests/test_settle_label_classification.py tests/test_bot_seat.py tests/test_queued_plays.py tests/test_reaction_pause.py tests/engine/test_legal_windows.py`
  -> **159 passed**.
- `uv run pytest -q tests/test_bot_seat.py::test_all_random_autonomous_titans_game_does_not_stall "tests/engine/test_fuzz_games.py::test_random_bots_game_survives[1]" "...[2]" "...[11]" "...[125]"`
  -> **5 passed** - seed 125 `first_rejected == {}` (asserted by the test), seeds 1/2/11
  stay `{}`.
- `uv run ruff check <touched files>` -> **All checks passed**;
  `uv run mypy <touched files>` -> **Success: no issues found in 5 source files**.
- Not rerun per instruction: full suite / fuzz beyond the seed nodes above.

### Attempt 10

Files touched: `src/engine/legal.py`, `src/core/action_cards.py`,
`tests/factions/test_flows_yssaril.py`, `tests/factions/test_flows_empyrean.py`,
`tests/factions/test_flows_xxcha.py`, `tests/factions/test_flows_mentak.py`,
`tests/factions/test_flows_pax_notes.py`, `tests/factions/test_flows_ghost.py`,
`tests/factions/test_flows_hacan.py`, `tests/test_pax_literal_guard.py`, this ticket.

1. **Flow cadence** (test fixes; core behaviour correct throughout - the TURN/START
   protective pause opens at turn start and ACTION plays/notes are pause-gated until it
   elapses; the harness `post()` only elapses pauses for non-REACTING paths, and direct
   `notes_playable` GETs never elapse anything):
   - `test_spy_net_na_poczatku_tury_rywala`, `test_deepgloom_pozycza_stall_tactics`,
     `test_dark_pact_zagranie_i_pelne_commodities`, `test_blood_pact_zagranie_i_zwrot`,
     `test_watcher_anuluje_karte_rywala`, `test_instinct_training_anuluje_karte_rywala`,
     `test_promise_of_protection_blokuje_pillage_i_wraca`,
     `test_creuss_iff_na_poczatku_tury_rywala`, `test_trade_convoys_akcja_i_zwrot`
     (found in the sweep): `pass_reactions()` right after turn start, before the
     playable/play asserts.
   - `test_pax_spy_net_owner_shows_and_holder_picks`,
     `test_pax_spy_net_shows_two_copies_of_one_action_card`: same elapse, plus the fixture
     hand used the non-existent card id `"sabotage"` (no such card in the PAX catalog;
     the turn-start pause's playability scan now surfaces it as
     "That action card is not known") - fixture changed to `sabo1` copies and the
     assertions updated to match. Test-data fix, not core.
   - `test_pax_ragh_moves_the_dock_onto_the_gained_planet`,
     `test_pax_malevolency_at_the_end_of_any_players_tactical_action`:
     `pass_reactions()` after `play_note` (the note queued in its pause; elapse to resolve).
   - `test_pax_promise_of_protection_takes_the_holders_ship_from_the_board`: dropped the
     `_advance_to_round_start` call - it overshoots to ROLL in this setup (the defender
     has no retreat), where the round-start window depends on the `announce_opened`
     trace; the window is already open at combat start (ANNOUNCE), where the test now
     checks playable and plays.
   - `test_research_agreement_po_badaniu_jolnar` already passes unchanged (its cadence
     elapses the research pause via subsequent posts).
2. **Literal guard** (`tests/test_pax_literal_guard.py`): `_ambuscade_condition_pax`
   count 2 -> 1 (the PAX clause moved into the shared `ambuscade_pax_blocked` helper),
   and classified `ambuscade_pax_blocked: ambuscade x1`. Verified against the code and
   by the guard going green.
3. **Fuzz seeds** (`src/engine/legal.py`, `src/core/action_cards.py`):
   - Diagnosis via `run_game` (seeds 125/11/1/2, rounds=2): seed 11/1/2 clean; seed 125
     showed `{'action_card_play': 1}` - Coup offered during the strategic-action pause
     but rejected: the queue-validation probe in `_play_reaction_card` ran the full
     effect on a clone with the pause still open, and Coup's strategy-pick replacement
     is pause-gated (`require_no_reaction_pause`), so the probe failed instead of
     queueing. Fix (core): the probe clone now clears that pause (and forgets its key,
     so moment windows stay live), mirroring resolution-time legality. Seed 125 green;
     seeds 1/2/11 stay `first_rejected == {}`.
   - Release offers: already gated on the bluff lower bound from attempt 9
     (`_release_due` + eligible/passed); no further legal change was needed for the
     seeds - the remaining seed-125 rejection was the Coup probe above, not a release.
   - `deal_rotation` (serial, `--timeout=600`): both tests **pass** (224s and 318s) -
     they are simply slow; the xdist crash is load-related (per-test timeout under
     parallel CPU contention), evidenced by the serial passes at the same code.

#### Attempt 10 anti-vacuity

- Fix 3 (probe pause-clear removed): seed 125 FAILED with exactly
  `{'action_card_play': 1}` (Coup rejected "Players may react now"); restored -> green,
  triply verified (helper script, fuzz node, QA run).
- Fix 1/2: the original failures are the red evidence (playable rows gated by the
  turn-start pause; literal-guard counts); the cadence/count fixes turn them green with
  no core change (fix 3 excepted, above).

#### Attempt 10 QA

- 12 named flow tests + `tests/factions -k flows` sweep -> **468 passed, 3 xfailed**;
  `test_flows_keleres.py` -> **15 passed**.
- Targeted list (flow files touched + literal guard + queued/reaction/legal_windows +
  titans + seed 125) -> **255 passed**.
- `uv run ruff check <touched files>` -> **All checks passed**;
  `uv run mypy <touched files>` -> **Success: no issues found in 13 source files**;
  the four additionally edited flow files separately -> **Success: 4 files**.
- `deal_rotation` serially: **2 passed** (224s / 318s at `--timeout=600`) - load-related
  xdist timeout, not a stall.
- Not rerun per instruction: full suite / fuzz beyond the named seeds.

### Attempt 8

Files touched: `src/engine/legal.py`, `tests/test_settle_label_classification.py`,
`tests/engine/test_legal_windows.py`, `tests/test_queued_plays.py`, this ticket.
(The routed label ternaries were inlined at their commit calls in attempt 7, which is
what the settle walker now walks.)

1. **Fall-through narrowed** (`legal.py`): the protective-pause branch falls through to
   offer handling only for `WindowType.REACTION` windows whose responder is this seat.
   Mandatory non-REACTION windows (battle_assign etc.) stay blocked by the pause, as core
   refuses them there. The Titans REACTION responder case keeps working (full game green).
2. **Release offers gated to answered seats** (`legal.py`): `HeldRelease` is offered only
   to a seat in `held.eligible` AND `held.passed`; `ReactionPauseRelease` likewise
   (eligible + passed). Expiry itself cannot be gated from the enumeration's view - the
   bluff `closes_after` is redacted from every projection (engine secret) - so core
   remains the arbiter on the full state, and simulations advance their clock past the
   true end before retrying. Repro covered by
   `test_held_release_offered_only_to_an_eligible_passed_seat` (queued Morale Boost hold,
   `eligible == ['p2']`: holder p1 not offered `held_release`; p2 offered pass, then the
   release once passed). `run_game(registry, 1, rounds=2)`:
   **`first_rejected == {}`** (was `{'battle_assign': 3}`).
3. **Settle walker BinOp nit**: a concatenation head is classified as a prefix even when
   it is a plain constant; the right side is walked but plain suffix constants are not
   labels. Unit test `test_binop_head_is_a_prefix_not_a_plain_label`.

#### Attempt 8 anti-vacuity

- Fix 1 (fall-through widened to all window types): `test_random_bots_game_survives[1]`
  FAILED with exactly `{'battle_assign': 3}` ("Players may react now ... wait until the
  reaction window closes"); restored -> green, `first_rejected == {}`.
- Fix 2 (held gate removed): `test_held_release_offered_only_to_an_eligible_passed_seat`
  FAILED (holder p1 offered `held_release` before expiry); restored -> green.
- Fix 3 (BinOp back to left-only plain classification): walker unit test FAILED
  (`('action-card:', False, ...)` vs prefix `True`); restored -> green.

#### Attempt 8 QA

- `uv run pytest -q tests/test_bot_seat.py tests/test_settle_label_classification.py tests/engine/test_legal_windows.py tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_card_hold.py`
  -> **163 passed**.
- `uv run pytest -q "tests/engine/test_fuzz_games.py::test_random_bots_game_survives[1]"`
  -> **passed** (`first_rejected == {}` asserted by the test).
- `uv run ruff check <touched files>` -> **All checks passed**;
  `uv run mypy <touched files>` -> **Success: no issues found in 8 source files**.

### Attempt 7

Deferred-QA fixes (full-suite failures at the re-checked HEAD). Files touched:
`src/engine/legal.py`, `src/api/routers/promissory.py`,
`src/api/routers/faction_components.py`, `src/api/routers/action_cards.py`,
`src/api/routers/hold.py`, `tests/test_settle_label_classification.py`,
`tests/test_flows_agenda.py`, `tests/factions/test_rulings_mentak.py`, this ticket.

1. **Titans stall** (`src/engine/legal.py`, core fix): two latent enumeration stalls the
   changed candidate lists exposed, both from bluff `closes_after` being redacted in the
   bot view while full-state expiry had already elapsed: (a) a pending REACTION window
   (Slumberstate ask, responder p3) coexisting with an open protective pause - the pause
   branch early-returned before offer handling, and p3 had already passed in the pause;
   the branch now falls through when this seat is the pending window's responder (offer
   answers only - play appending stays gated for passed/not-eligible seats, so no queue
   leak reopens); (b) once everyone answered, nobody was offered the release (view
   `expired()` uses `seconds`, hiding `closes_after`) - a passed autonomous seat is now
   offered `ReactionPauseRelease`, and likewise `HeldRelease` for a seat that cannot
   respond in a hold (core stays arbiter and rejects until truly expired; simulations
   advance their clock and retry).
2. **Settle-label tables** (`tests/test_settle_label_classification.py` + inlined router
   ternaries): the walker now recurses into conditional label expressions and adds
   `action-card:`, `component-use:`, `hold-rewind:` to SETTLED; the four routers now put
   the ternary directly at the commit call so every branch is a walked literal. All
   current labels are classified, none rot.
3. **Agenda rider test** (`tests/test_flows_agenda.py`, test fix): the rider queues in the
   agenda-reveal pause (54.17); the test now elapses the pause before finishing the hold,
   after which the prediction is recorded as asserted. No core change: queueing is correct.
4. **Mentak Ambush test** (`tests/factions/test_rulings_mentak.py`, test fix): Direct Hit
   queues in the Sustain Damage pause (same cadence as the Yin fix in attempt 2); the test
   now elapses the pause before finishing the hold, after which the dreadnought is
   destroyed as asserted. No core change.

#### Attempt 7 anti-vacuity

- Fix 1: both `legal.py` hunks temporarily reverted -> Titans test FAILED (stall at
  round 1, `now=7.361` past `closes_after`, no release offered); restored -> green
  (also green through the round-2 hold stall the first fix exposed).
- Fix 2: walker IfExp recursion disabled -> rot test FAILED (`'hold-rewind:'` unseen);
  restored -> green.
- Fixes 3-4: the original failures are the red evidence (predictions `[]`; dreadnought
  still 2); the cadence fixes turn them green with no core change.

#### Attempt 7 QA

- `uv run pytest -q <the 4 failing tests> tests/test_queued_plays.py tests/test_reaction_pause.py tests/test_activity.py tests/test_card_hold.py tests/engine/test_legal_windows.py`
  -> **281 passed**.
- `uv run ruff check <touched files>` -> **All checks passed**;
  `uv run mypy <touched files>` -> **Success: no issues found in 10 source files**.
- Not rerun per instruction: full suite / fuzz (orchestrator reruns the deferred QA).

### Director review 2026-12-12 (Opus re-review of attempts 2-3: MERGEABLE WITH FIXES)

Decisions (director, within the user's no-leak rule and 54.17; no user ruling needed):
- **Accepted:** a queued play is externally a pass (`reaction-pause:pass:<player>`, joins
  `pause.passed`, quick close). Verified on `/history`, `/history/activity`, `project_strict`,
  broadcasts, AFK bookkeeping and bluff timing. A second queuer published as "passed" at the close
  and "played" later is acceptable (`R_abilities.md:73`); T-0346 must keep this (its membership rule
  stays "eligible minus actually resolved").
- **Accepted:** attempt 3's refusals (pass-then-play and a second play -> 422, no commit), per
  `R_abilities.md:72-73`. "Open for director" item 2 is superseded by attempt 3.
- **Decided (Open for director item 1):** a fresh pause DOES open for the window after Sabotage (or
  Instinct Training) cancels a held queued play - the canceller resolved an ability after the others
  declined, which breaks the consecutive-decline run (`R_abilities.md:72-73`); the held-Sabotage path
  already does it (`card_hold.py:424`).

Attempt 4 - required fixes (reviewer numbering):
1. `src/core/card_hold.py:458-469` `cancel_in_place` - call `_drop_queued_pause_key(state, held)` so every
   cancellation path reopens the window's pause. Test: direct Sabotage on a held queued card -> new pause
   for that window; Instinct Training cancel -> same.
2. `src/core/queued_plays.py:48-72` `queue_outcome` - return true only when a NEW queue entry appeared; drop
   the dead "pending before, same entry after" branch (for components it returns `True` unconditionally and
   could hide a public immediate use under the pass label). Test: a standing component use while the
   player has a pending queued play keeps its named label.
3. `src/core/queued_plays.py:159` `mark_answered` - share `pass_pause`'s close logic through one helper so
   queue == pass by construction (today it calls `settle_quick`, which also settles an open `held_play`).
4. `src/core/queued_plays.py:487-489` - after a hold resolves, decide the post-effect `sync` from the released
   hold's window key, not from `ordered(work)[0]`; test: next entry from a newer window waits for the
   post-effect pause of the held window.
5. `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.queuedPlays.test.tsx` - assert
   the component's name ("Quash") and the note's name, not only the fallback wording.
6. Mark "Open for director" item 2 superseded (one line).
Then the deferred QA, alone on the CPU: fuzz smoke + full non-engine suite.
