---
id: T-0885
title: Reaction windows - no timer in solo, one secret close moment in network, a window for every Sustain
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

Alone against bots a reaction window waits until the player plays or passes. With other people it closes by itself at a random
moment that nobody can read anything from, and the table game does not get longer. Every "Sustain now" gives the others their
chance for Direct Hit, also the second one in the same round.

## Context

- Spec: `docs/plans/reaction-windows.md` sections 1 and 3. User decisions 2026-12-23, checked against the rulings. Line numbers are from that day.
- **Non-negotiable:** nothing may show that a player has, or does not have, a card. The game must not get longer.
- Timing today: `src/core/reaction_window.py` (`expired:108`, `auto_passers:233`, `bluffing:267`, `bluff_offset:284`, `schedule_auto_passes:299`,
  `quick_settle:318`, `record_timeout:403`, `ask_for_time:435`), used by `reaction_pause.sync:556` and `card_hold.begin:129` (Sabotage). There is no
  background loop: `StateService.settle_due` (`src/api/state_service.py:266`) closes windows on any request, clients probe `release`.
- **Solo** (`bot_seat.human_seat_count(state) < 2`): a window in which the human can do nothing closes at once, as today. A window that stays has
  no time limit and shows no clock.
- **Network**: one close moment per window, drawn from the secret seed and the window key like `bluff_offset`, never from hands, players or
  passes. Suggested draw: 4 + 16 * u^3 s outside combat (average 8), 3 + 7 * u^2.5 s in combat (average 5). Strategy-card pause and Sabotage hold included.
  - It closes sooner only when every eligible human has clicked Pass. A pass made by the engine (no card, declared pass, muted card) never
    shortens it, because that would tell the table something.
  - The moment is private (`src/core/visibility.py`). The client knows only the longest possible time and must not show a countdown to the real end.
  - "More time": +10 s, once per player per window, also for a player the engine has passed for. Others see only that somebody asked.
  - Picking up a card or opening its form asks for more time by itself. The freeze of the Sabotage clock is removed
    (`card_hold.freeze:343`, `unfreeze:364`, routes in `src/api/routers/action_cards.py:203,219`, `HeldPlayBanner.tsx:71-75`): it would show the card.
  - Windows wait for nobody any more, so they give no AFK strike and AFK does not pass windows for a player (`R54.md` 54.12 e changes).
- **Settings**: window length, strategy pause, bluff range and Quick windows lose their effect. Their controls leave the UI
  (`SettingsModal.tsx`, `CurrentGameReactionWindow.tsx`, `TurnControls/ReactionSettings.tsx`, `GameScreen/Wheel.tsx`); old saves and lobby drafts with these
  fields still load. Pass declarations and muted cards stay.
- `cooperative.expire` (`src/core/cooperative.py:1095`) uses `window_seconds`: it gets its own constant of 20 s in network and no limit in solo (T-0890 builds on it).
- **Sustain** (`docs/rules_tirules/C_action_cards.md:124,126`, `R_sustain_damage.md:25-26`: a Direct Hit for each sustain, and the owner decides about the
  next ship only after the answer):
  - `battle.sustain_one` (`src/core/battle.py:2673`) never calls `_hold_for_sustain:2770`, and the window key is already in `reaction_pause_seen`
    (`reaction_pause.sync:574`). So the second "Sustain now" of a round opens nothing although Direct Hit is legal. Proven on the live engine.
  - `assign_combat_hits:2335` opens one shared window for the ships sustained in it; after each Direct Hit played another one opens, as long as another
    sustained ship can still be hit. Look at ground combat too (`:2784` asks for ships only) and keep what the rulings allow there.
  - "Sustain now" (`frontend/src/domains/battle/BattleCenter.tsx:617-635`, `battleAssign.ts:308`) is shown only with at least 2 hits left to assign.
    New text: "Use one shield and wait", tip: "This ship sustains now. The others may answer with Direct Hit before you assign the remaining hits."
- Autonomous bots answer windows themselves (`R65.md` 65.9) and play at the same moments as before.

## Steps

1. `docs/rules/R54.md` 54.10-54.13 and 54.12 e, `docs/rules/R53.md:319` (window length of Sabotage and queued plays): the new timing with "user decision
   2026-12-23" as source. Rules text first, then code.
2. `src/core/reaction_window.py`, `reaction_pause.py`, `card_hold.py`, `game_state.py`, `visibility.py`: the timing above. `schedule_auto_passes`, the
   per-player moments and the freeze are deleted, not left beside the new way.
3. `src/api/state_service.py`, `src/api/routers/{reaction_pause,action_cards,reaction_settings}.py`, `src/api/web_game.py`, `src/api/schemas/setup.py`.
4. `src/core/battle.py`, `src/core/reaction_pause.py`: a window for every sustain, with its own key.
5. Frontend: `BottomHandDock/{ReactionPauseBanner,HeldPlayBanner,reactionWindowParts,useWindowCountdown}`, the settings controls, `entities/data/types.ts`, the
   Sustain button. Plain layout with the existing parts; the look belongs to T-0877.
6. Tests in the files of `## QA`; the ones that pin the old lengths change with the rule and are named in `## Result`.

## Done when

- Solo: with a playable card the window is open after 10 minutes of the injected clock; without one it does not stop the game.
- Network: over 2000 window keys the close moments lie within 4-20 s with an average of 7-9 s (combat: at most 10 s, average 4.5-5.5 s); two states that
  differ only in hands give the same moment, and the same answer to every `release` probe.
- One player passes by hand and the engine passes for the other: the window does not close early. Both click Pass: it closes.
- "More time" works once per player and window, also without a card; picking up a card uses it; the view of the others carries no name.
- The payload for any player or spectator contains neither the close moment nor who was passed by the engine.
- Two "Sustain now" in one round open two windows and Direct Hit can be played in each; a sustain with 1 hit left shows no such button.
- Undo or a replay of the same step gives the same window.

## QA

```bash
uv run pytest -q tests/test_reaction_pacing.py tests/test_reaction_bluff.py tests/test_reaction_window.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_battle.py tests/test_reactions_combat.py tests/test_web_data.py tests/test_cooperative.py tests/test_visibility.py tests/test_actor_guard.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell src/domains/battle src/domains/settings src/domains/setup src/api
```

## Out of scope

- What the window says about the event (T-0886), Hold and Undo (T-0887), The Crown of Thalnos and Heart of Ixth (T-0891, T-0892).
- New looks. A backend restart is needed: say so in `## Result`.

## Result

Status: review. **A backend restart is needed** to pick this up (new routes removed, new state fields); an already
running server keeps the old timing until restarted. Old saves and lobby drafts carrying the retired settings still load
(retired fields are stripped and ignored).

Rules first: `docs/rules/R54.md` 54.10-54.15 rewritten for the new timing (54.11: solo = no clock, network = one secret
moment 4 + 16*u^3 s / combat 3 + 7*u^2.5 s from seed + window key + `situation_seq`, engine passes never shorten, clicks do,
"More time" +10 s once also after an engine pass, Sabotage freeze deleted; 54.10a: a window for every sustain; 54.12 e:
no AFK; 54.13: stale releases + conditional pre-passes only; 54.15: cooperative lapse 20 s network / never solo) and
`docs/rules/R53.md` window-end paragraph. Then the code: `core/reaction_window.py` rewritten (per-player moments, bluff
schedule, quick-settle, AFK recording deleted), `reaction_pause.py` (`answered`, per-sustain keys via `sustain_seq`),
`card_hold.py` (freeze gone), `game_state.py` (old fields dropped on load), `visibility.py` (moment/`answered` redacted),
`cooperative.py` (`ANSWER_SECONDS = 20`), `battle.py` + `hooks/reactions_combat.py` (window per sustain; round-end stage
key names ships left to hit), API routers/settings/web-data, and the frontend (no countdown - clients probe `release`
once a second and ask for more time when picking up a card; settings controls and retired endpoints removed; "Sustain now"
is now "Use one shield and wait", shown only with 2+ hits left).

### Sustain, several ships at once

Proven by three tests in `tests/test_reactions_combat.py`: `test_window_after_each_direct_hit_on_simultaneous_sustains`
(two ships sustained in one `assign_combat_hits`: a window, Direct Hit, another window, Direct Hit, then none),
`test_window_after_a_direct_hit_that_waited_for_sabotage` (the first Direct Hit waits in its Sabotage hold - no pause
opens and the combat keeps waiting during the hold; the next window opens when the effect lands), and
`test_round_end_window_key_names_what_is_left_to_hit` (round-end assignment: the key carries the ships left, so a Direct
Hit played outside a pause still leaves the next ship its window, and the last one leaves none). Ground combat is
unchanged: a window opens only for units Direct Hit can name (Eidolon Maximum; every ground force with the PAX text).

### Removed tests - behaviour gone, or kept elsewhere

- `test_reaction_bluff.py` (19 removed): bluff offsets/schedules, quick-toggle and jitter scheduling, fixed 10 s game
  default, strategy pause 8 s - all deleted behaviour (54.11). Solo/bots-only cases kept in new form
  (`test_solo_window_*`, `test_bots_only_game_never_waits`, `test_payload_never_carries_the_moment_or_foreign_passes`).
- `test_reaction_pacing.py` (22 removed): AFK strikes/auto-pass (54.12 e gone), quick windows and jitter validation,
  bluff timing of bot/counter passes. Kept in new form: `test_timeouts_never_pass_for_a_silent_player`,
  `test_close_moments_over_many_windows` (2000 keys: range and averages), `test_hands_change_neither_the_moment...`,
  `test_replayed_step_gives_the_same_window`, `test_engine_pass_never_shortens_a_window`,
  `test_declared_pass_never_shortens_a_window`, `test_sabotage_window_needs_every_click`, solo tests. Counter-cancel
  itself stays covered in `tests/factions/test_xxcha.py`.
- `test_reaction_pause.py` (12 removed): host-set length, strategy 8 s default, quick/jitter defaults, manual-pass early
  close at `seconds`, explicit quick-off full length. Kept in new form in pacing/bluff/window tests above; "More time"
  extension kept (`test_more_time_raz_na_gracza_takze_po_auto_pasie` asserts the moment moves by 10 s).
- `test_reaction_prefs.py` (5 removed): quick-window variants - replaced by the solo tests in the same file.
- `test_reaction_window.py` (4 removed): host length/strategy settings and bluff-delay - replaced by distribution,
  hand-independence, replay and retired-route tests.
- `test_card_hold.py` (freeze x3 removed): the freeze is deleted (it showed the card). The pass-not-shortening API test
  was rewritten to the new rule (the only asked person's click closes it).

### Files outside the ticket's `## Steps` list, and why

- `src/engine/{simulate,legal,legal_social,actions}.py`, `src/api/bot_runner.py`: bots must answer windows under the new
  timing (click Pass also after an engine pass; the table's clock jump reads the real window end).
- `src/core/{new_game,queued_plays}.py`, `src/core/hooks/reactions_combat.py`: seeding before the first window; the
  round-end sustain stage key.
- `tests/engine/{driver,test_parity_rare,test_simulate,test_bot_runner,test_route_coverage}.py`,
  `tests/test_pax_literal_guard.py`, `tests/test_settle_label_classification.py`, `tests/factions/test_cabal.py`,
  `tests/test_game_state.py`, `tests/test_e2e_sweep_clock.py`: fixtures/std tables named the retired fields, routes and
  labels; the guard classification for `kind="tactical"` in `derive_activity` was already missing at HEAD (T-0881) and is
  classified now.
- Frontend neighbours: `src/state/appStore*` (the retired setting left the store), `src/content/whatsNew*` (new entry for
  the new timing; the 2026-12-11 entry marked superseded), `BottomHandDock.tsx` (passes `playing` down),
  `TurnControls.test.tsx` / `Wheel.tsx` (dropped the removed prop).

### Anti-vacuity

1. Sustain window key: commented out `ctx["use"] = uses` in `reaction_pause.window_key` ->
   `test_every_sustain_now_opens_its_own_window` FAILED (`tests/test_reactions_combat.py:1567: assert (None is not None)` -
   the second "Sustain now" opened nothing). Restored -> green.
2. Engine-pass shortening: `settles_now` made to read `passed` instead of `answered` ->
   `test_engine_pass_never_shortens_a_window` and `test_declared_pass_never_shortens_a_window` FAILED
   (`tests/test_reaction_pacing.py:273/285: assert None is not None` - the window closed early). Restored -> green.
3. Round-end stage key: reverted the stage to `round_end{len(sustained_ships)}` ->
   `test_round_end_window_key_names_what_is_left_to_hit` FAILED (`...:1688: 'round_end2-1' in '...stage: round_end1...'`).
   Restored -> green.

### QA

- `uv run pytest -q tests/test_reaction_pacing.py tests/test_reaction_bluff.py tests/test_reaction_window.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_battle.py tests/test_reactions_combat.py tests/test_web_data.py tests/test_cooperative.py tests/test_visibility.py tests/test_actor_guard.py` - 689 passed (final code).
- `tests/factions/` files that use `core/hooks/reactions_combat.py` (`test_sardakk`, `test_rulings_nekro`, `test_l1z1x`, `test_flows_pax_tech`, `test_empyrean`, `test_nomad`) - 235 passed.
- `uv run ruff check src tests` - clean. `uv run mypy src tests` - clean (902 files).
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint` on the changed files clean;
  `npx vitest --run src/domains/game-shell src/domains/battle src/domains/settings src/domains/setup src/api` - 211/212
  files passed; the one failure was the new settings test mounting the clock controls without a QueryClient, fixed and
  re-run green (`src/domains/settings`, `src/content` green).
- Full suite: the first run (before the last core changes) gave 12614 passed, 6 failed - all six were old-timing
  fixtures (`test_pax_literal_guard`, `test_settle_label_classification`, `test_route_coverage`, `test_bot_runner`, both
  `test_simulate` clock tests). A second full run started before the last core change
  (`src/core/hooks/reactions_combat.py`), so its result would describe mixed code: it was stopped and is not counted.
  The six files were re-run on the final code - 54 passed. The full suite on the final code is the orchestrator's batch
  run (test budget).
- Skipped: Playwright (test budget: targeted checks only for this ticket). `frontend/e2e/tacticalScenario.ts` still sends
  the retired fields on purpose - it now also covers that old drafts load.

### Attempt 2

Rework after both reviews (CHANGES_REQUESTED). Timing, sustain and redaction stood; fixed:

1. **Held release claimed by the viewer** (`HeldPlayBanner.tsx`): probes now send `viewerId ?? owner` - the server seat
   check no longer 403s everyone but the card owner. Tests: `the release probe is claimed by the viewer, not the card
   owner` (frontend) and `test_api_held_release_by_non_owner_after_the_moment` (API, non-owner seat releases at 200).
2. **Bot runner still-open probes** (`bot_runner.py`): a 200 `released: false` is `"still_open"`, not a move - no stuck
   mark, the scan continues to the next bot in the same tick, and `_idle_seq` cannot stall the window (the idle skip is
   bypassed while a window is open; closing it is a commit that moves the seq). Test:
   `test_still_open_release_probe_is_no_move_and_next_bot_is_asked` (2 humans + 2 autonomous bots, probes at 4 s of a
   10 s moment: both bots asked, step False; past the moment the window closes).
3. **Passive-only windows** (`reaction_window.settles_now`, `only_passive_bots`, `would_pause_stay`): with no eligible
   person, all-passive-bot windows close at once; an autonomous bot among them keeps only the 3 s floor. Tests:
   `test_passive_bots_only_window_closes_at_once`, `test_autonomous_bot_only_window_gets_the_floor`; R54.11 line added.
4. **Restored Sabotage window** (`card_hold.cancel_by_component`): after Instinct Training cancels a waiting Sabotage the
   restored window gets a fresh secret moment (its own deterministic `|restored` key; public maximum raised to match),
   instead of the counter window's leftover fraction. Test: `test_cancel_counter_gives_restored_window_fresh_time`
   (cancel with the counter window 0.1 s from its end; the next Sabotage has real time).
5. **History labels** (`settle_labels.public_label`, applied in `/history` and `/undo/mine`): pass and queued-play labels
   go out as `reaction-pause:pass` with no name and no own/engine difference; `player-undo:` labels drop the player
   segment too. Envelope and socket carry no label; the feed never had per-pass entries. Test:
   `test_history_labels_nie_zdradzaja_kto_kliknal_pass`.
6. **Pause more-time while a hold is open** (`ReactionPauseBanner.tsx`): not asked while `heldPlay` is set (the route
   would 422); asked when the hold ends and the player is still playing. Test: `while a Sabotage hold is open the pause
   more-time is not asked (it would 422), then it is`.
7. **AFK machinery removed**: `mark_active` / `carry_presence` / `with_presence` / `PRESENCE_LABEL` and their callers
   (`app.py` middleware, `engine/actions.py`, `routers/tactical.py`, `player_undo.py`) deleted; `afk_strikes` /
   `responded` fields dropped on load (`ReactionPrefs._drop_retired`). Old histories still undo: the literal legacy
   label is skipped read-side in player undo and undo-move. Tests rewritten in `test_card_hold`, `test_http_audit`,
   `test_accounts_api`, `test_move_batch`, `test_playtest_watch`, `test_player_undo`
   (`test_migawka_obecnosci_innego_gracza_jest_przezroczysta`, `test_stare_pola_afk_zapisu_sa_pomijane`),
   `test_reaction_pacing`, `test_tables*` (marker is now `only_involved`), `test_settle_label_classification`.
8. **Leftovers**: stale comments fixed (`activity.py` keeps the retired-settings branches - old feed entries still
   render - with the comment saying so; `game_state.py` pause docstring; `actor.py` private-fields list; `R19.md`,
   `R65.md`); the `"Seconds left"` mask removed from `e2e/visual/windows.visual.ts`; the test renamed in
   `ReactionSettings.test.tsx`; combat lower bound in `test_close_moments_over_many_windows` is 3 s.

#### Anti-vacuity (attempt 2 additions)

Each revert was by editing my own hunk, running the named test red, then restoring green:

- Visibility redaction removed (`answered`/`closes_after` no longer redacted) ->
  `test_payload_never_carries_the_moment_or_foreign_passes` FAILED (`test_reaction_bluff.py:69: ... and 26.78 is None`).
- Hand-dependent moment (card ids hashed into the draw) ->
  `test_hands_change_neither_the_moment_nor_any_release_answer` FAILED (`test_reaction_pacing.py:216`, release answers differ at index 22).
- `unlimited()` forced False -> `test_solo_window_waits_for_the_person` FAILED (`test_reaction_pacing.py:350: True is False` - the probe released).
- "More time" after an engine pass refused -> `test_more_time_raz_na_gracza_takze_po_auto_pasie` FAILED
  (`ValueError: The engine already passed for you`); once-check removed -> same test FAILED (`test_reaction_window.py:88: DID NOT RAISE ValueError`).
- Passive-only branch removed from `settles_now` -> `test_passive_bots_only_window_closes_at_once` and
  `test_autonomous_bot_only_window_gets_the_floor` FAILED (`test_reaction_pacing.py:301/313`, window waits / 8.7 s instead of 3 s).
- Fresh-time extension removed in `cancel_by_component` -> `test_cancel_counter_gives_restored_window_fresh_time` FAILED
  (`test_card_hold.py:520: assert 5.0 == (5.0 + 9.45)`).
- `public_label` returning the raw label -> `test_history_labels_nie_zdradzaja_kto_kliknal_pass` FAILED
  (`test_reaction_window.py:197: 'reaction-pause:pass' in ['initial', 'reaction-pause:pass:p1']`).
- Combat floor set to 0 -> `test_close_moments_over_many_windows[True-3.0-...]` FAILED (`test_reaction_pacing.py:192`).
- `afk_strikes` field restored (validator dropped) -> `test_timeouts_never_pass_for_a_silent_player` and
  `test_stare_pola_afk_zapisu_sa_pomijane` FAILED (extra-field validation error).
- `released: false` counted as posted again -> `test_still_open_release_probe_is_no_move_and_next_bot_is_asked` FAILED
  (`test_bot_runner.py:409: assert True is False`).
- Frontend: releaser back to `owner` -> `the release probe is claimed by the viewer, not the card owner` FAILED
  (`HeldPlayBanner.test.tsx:110`); heldPlay gate removed from the pause banner ->
  `while a Sabotage hold is open...` FAILED (`ReactionPauseBanner.test.tsx:184`, a wait was sent anyway).

#### QA (attempt 2)

- Backend targeted batch (ticket QA line + undo/audit/tables/xxcha files): 896 passed.
  `tests/engine/test_bot_runner.py` + `test_simulate.py`: 36 passed. `ruff check src tests` clean; `mypy src tests` clean.
- Frontend: `tsc --noEmit` clean, eslint clean on changed files, vitest QA folders + content: 213 files / 1823 tests passed.
- Skipped per test budget: Playwright, full suite (orchestrator's batch run).

### Attempt 3

Rework round 2 (both reviews' remaining points):

1. **Public maximum no longer reveals the draw** (`card_hold.cancel_by_component`): `closes_after` still gains the
   secret draw, but `seconds` now grows by the constant longest time (`COMBAT_MAX_SECONDS` in combat, else
   `MAX_SECONDS`). Test: `test_restored_window_public_max_does_not_reveal_the_draw` - two different draws give the same
   public maximum, `closes_after <= seconds` holds before and after "More time".
2. **Restored window is a new client window**: `HeldPlay.restores` counts counter-cancels; the payload carries it and
   `HeldPlayBanner`'s client key includes it, so automatic "More time" asks again for the fresh window. The server
   release key (`hold_key`) is unchanged. Test: `a restored window (Sabotage cancelled) is a new window...`.
3. **No pause release probes during a Sabotage hold** (`ReactionPauseBanner`): probes pause while `heldPlay` is set
   (the route would 422) and resume after. Test: `no release probe while a Sabotage hold is open...`.
4. **Activity branches removed** (`activity.py`): the `reaction-settings:window` / `:quick` derive branches and their
   comment are deleted; stored older entries still render via `Activity.from_stored` (frontend rendering kept).
   Assertions updated in `test_reaction_window.py` / `test_reaction_prefs.py` to the stored-entry path.
5. **`player-undo:` branch removed from `public_label`**: confirmed in code - `player_undo._BLOCKED_PREFIXES` includes
   `"reaction-pause"` and `step_block_reason` refuses such steps, so an undone label can never be a pass label. The
   classification comment/entries went with it.
6. **Docs**: fresh time of a restored window in R54.11 and R53 (window end); R44 no longer claims the middleware writes
   presence snapshots (legacy steps stay transparent when reading old histories).

#### Anti-vacuity (attempt 3)

- Public maximum: reverting `seconds += public_max` back to `seconds += fresh` ->
  `test_restored_window_public_max_does_not_reveal_the_draw` FAILED
  (`test_card_hold.py:562: assert 26.95 == 24.15` - the banner's "up to" differed by draw). Restored -> green.
  (Points 2-5 are pinned by their new/updated tests listed above; point 5's deletion is guarded by
  `test_classification_tables_do_not_overlap_or_rot` and `test_every_literal_label_is_classified`.)

#### QA (attempt 3)

- `tests/test_card_hold.py`, `test_reaction_*.py`, `test_activity.py`, `test_player_undo.py`, `test_move_batch.py`,
  `test_settle_label_classification.py`, `test_reactions_combat.py`, `test_battle.py`: 477 passed.
- `ruff check src tests` clean; `mypy src tests` clean. Frontend: `tsc` clean, eslint clean on changed files,
  vitest BottomHandDock + ActivityPanel: 61 files / 381 tests passed.
- Skipped per instructions: Playwright, full suite. No `git add` was run in this round.

### Orchestrator check

- QA on the final code: pytest 1014 passed (the ticket's files plus undo, activity, guards and three tests/engine files), ruff and mypy on src and tests clean, tsc and eslint clean, vitest 218 files / 1896 tests. Not run: full pytest suite (batch run of step 2), Playwright. Not yet seen by the user in the running game.
- Reviews (Opus medium): round 1 both CHANGES_REQUESTED, round 2 both CHANGES_REQUESTED (one shared finding, also found by the orchestrator: the public length gave the secret draw away), Attempt 3 both APPROVE.
- Built by two models: Opus until 21:17, then Muse Ember 1.1. Rework rounds by Muse alone.
- Open nits: no test for a restored window in combat or twice in a row; HeldPlayBanner.test.tsx checks the repeated request without a count.
- The backend needs a restart.
