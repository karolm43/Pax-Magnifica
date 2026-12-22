---
id: T-0863
title: End-of-turn window opens right after the last action, the turn ends by itself when it closes
status: done
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

When a player finishes their last action of the turn (or passes), the game at once shows their "at the end of your
turn" options (legendary planets such as Hope's End, Exterrix, Jupiter Brain; Codex, Heart of Ixth, Predictive
Intelligence, Mercer / Garv and Gunn boosts, the Thunder's Edge expedition, ...). The turn stays with that player. When
the whole window is closed (every option used or declined), the turn passes to the next player automatically - no
End Turn click. If there is nothing to resolve, the player ends the turn with the End Turn button as today.

User decision 2026-12-21: "akcja -> powiadomienie efekty koniec tury, jeśli jakieś; jak je zrobię wszystkie (może być
kilka) -> auto koniec tury". With Fleet Logistics (2 actions) the window comes only after the last action.

## Context

- Rules check 2026-12-21 (rulings agent): compatible with tirules. Constraints that must hold:
  - end-of-action abilities resolve before end-of-turn ones (`R_action_phase.md:22`, `R_tactical_action.md:27`;
    already done by `src/core/turn_flow.py:347-358`);
  - pass turn also gets the window (`R_action_phase.md:23-24`);
  - no TURN/END between Fleet Logistics actions (`C_technology.md:41`, test `test_rulings_technology.py:184`);
  - forced end of turn (`R_tactical_action.md:28`, `R_legendary_planets.md:22`): end-of-turn abilities still resolve;
  - window rules: one at a time, other players get their slot, closes when everyone consecutively declined
    (`R_abilities.md:69-73`; `triggers.py:934-`, `:1091-1198`);
  - expedition is an end-of-turn choice (`R_expedition.md:13,23`); Jupiter Brain must stay reachable after an
    expedition gains Thunder's Edge at the same end of turn (`C_legendary_planets.md:42`, `planets_legendary.py:895-910`);
  - turn-duration effects expire at the `TURN/END` fire (`triggers.EXPIRY`, `triggers.py:57-58,256-258`) - in the held model that is when the window OPENS, before the hand-over (R31.10, attempt 2 alignment).
- **Director decisions (user delegated authority 2026-12-21; recorded, no tirules source):**
  1. Expedition and turn-end abilities are offered in the same held window; the player picks the order. An expedition
     that gains Thunder's Edge adds Jupiter Brain to the window.
  2. The player chooses the order of their own turn-end abilities (engine already does).
  3. Forced end of turn: the turn is held through the window, then handed over (same shape as the normal path).
  4. End of the action phase: no new pause; the phase advances as today once the last turn ends.
  5. Transactions stay legal while the window is open; closing the window ends the turn, so trades come first.
  6. "Available now" during-your-turn abilities (PAX Psychoarchaeology) must be used before or during the window.
  7. The turn ends only when the whole window is closed, not just the ending player's own offers.
- Today: TURN/END fires only in `end_turn` (`src/core/turn_flow.py:396-399`), which hands the turn over in the same
  commit (`:415-422`, `TurnEndWindow` `:438-442`), so offers outlive the turn. Forced ends:
  `hooks/factions/xxcha.py:468`, `hooks/factions/mahact.py:1135`, `hooks/reactions_stop.py:253`, `invasion.py:990`.
  Expedition gate `src/core/expeditions.py:62-107`; frontend `expeditionButton.ts:25-31`, `TurnControls.tsx:368-375,687-705`.
  Cooperative previews `src/core/cooperative.py:627-682` (`_turn_end_ctx` requires `took_action_this_turn`, `:641` -
  fix for pass turns).
- Docs to update first (rules discipline): `docs/rules/R31.md:89-99,126-130,175-212,296-313`,
  `docs/rules/R54.md:32-37,99-100`, `docs/rules/R60.md:6`, `docs/rules/R50.md:11-21` (`R47.md` "transactions legal
  while the window is open" line is written by T-0864, which owns R47);
  `tests/rulings_status.json:272` (`R_tactical_action/notes/3` `na` -> real test).
- Frontend: End Turn button `TurnControls.tsx:286,668,682`, duplicate `GameStatePanel.tsx:1250,1263`; offers pop up
  from `OffersModal.tsx:314-341`. Expedition becomes an option of the window (a chip / button there), not a separate
  button after the action.
- Guards: `tests/test_actor_guard.py`, `tests/test_flow_coverage.py`, `tests/test_activity.py` (a "turn ended" fact
  must still appear once).

## Steps

1. Docs: the R sections above describe the held end-of-turn window, auto hand-over, and decisions 1-7.
2. `src/core/turn_flow.py` - split `end_turn` into "open the end-of-turn window" (fires TURN/END, holds the turn) and
   "hand over" (runs when the window closes). Open it automatically when the last action finishes or the player passes,
   if any end-of-turn option exists; otherwise keep the manual End Turn click. Forced ends use the same path.
3. `src/core/triggers.py` - when a held end-of-turn window closes, call the hand-over.
4. `src/core/expeditions.py` - expedition offered inside the held window; after it, re-check new end-of-turn options.
5. `src/core/cooperative.py` - turn-end previews also on a pass turn.
6. Bots: `src/engine/**` must answer the window and never call `end_turn` while it is open; check
   `tests/engine/test_legal_choices.py` and one greedy smoke game.
7. Frontend: End Turn button hidden while the window is open; expedition shown in the window; Activity shows the turn
   end once.
8. Tests: `+tests/test_end_of_turn_window.py` - window opens after the last action, after a pass, not between Fleet
   Logistics actions; auto hand-over on close; other players' slots respected; forced end path; expedition then Jupiter
   Brain; no options -> manual click; plus the `R_tactical_action/notes/3` ruling test.

## Done when

- Action done -> end-of-turn options pop up (turn still mine) -> resolve / decline all -> next player's turn starts.
- No options -> End Turn button as today. Fleet Logistics: window only after the second action.
- Backend suite green (`-n auto`, including `tests/engine`), frontend tests green.

## QA

```bash
uv run pytest -q tests/test_end_of_turn_window.py tests/test_cooperative_turn_end.py tests/rulings_general tests/test_ruling_coverage.py tests/test_activity.py tests/test_actor_guard.py tests/factions/test_flow_coverage.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/domains/offers
npx vitest --run src/domains/game-shell src/domains/offers
```

## Out of scope

- Look of the window (T-0866), status phase flow.

## Result

Held end-of-turn window implemented per director decisions 1-7 (R31.10): `TURN/END` fires
while the turn stays with the ending player (`TurnEndWindow.held`), the post-step settle
auto-opens it after the last action / a pass when a TURN/END option exists (probe, no firing
for the probe; Fleet Logistics only after the second action), and the hand-over runs in the
same commit as the last window answer (`triggers._settle_queue` close hook + settle +
expedition tails). No options -> manual End Turn as before. Forced ends take the same path.
Expedition is an option INSIDE a window opened by abilities (gate allows the held TURN/END
window; placement/Jupiter Brain re-offer via `offer_new_source`, incl. a fresh window when the
first already closed; Jupiter gate in `planets_legendary.py` needed NO edit - it reads the
held pause). An affordable expedition alone does not open the window (the End Turn click is
its decline, as before) - recorded in R31.10/R50.1. Cooperative turn-end previews now also
on pass turns (`actions_left` gate). Bots answer the window and never emit `turn_end` while
it is open (`engine/legal.py`); expedition competes only inside a held window. Frontend:
End Turn hidden while the TURN/END REACTION window is open (TurnControls + GameStatePanel),
expedition enabled inside it (`expeditionButton.turnEndWindowOpen`). Activity: the
`turn.end` fact appears once, at the hand-over commit (diff-based), not at window open.

Changed files: docs/rules/{R31,R54,R60,R50}.md; tests/rulings_status.json (notes/3 -> real
test); src/core/turn_flow.py, triggers.py, expeditions.py, cooperative.py, game_state.py
(`TurnEndWindow.held`), step_settle.py (settle auto-open/complete), activity.py,
hooks/reactions_misc.py (no TURN/START window while held); src/engine/legal.py;
tests/test_end_of_turn_window.py (new, 10 tests), tests/factions/flow_harness.py
(`pass_and_end`/`decline_all` held-aware), tests/test_pax_literal_guard.py (classify the new
`secret` read); frontend TurnControls.tsx/.test.tsx, expeditionButton.ts/.test.ts,
GameStatePanel.tsx; this ticket.

### QA (this session, real output)

- `uv run pytest -q tests/test_end_of_turn_window.py tests/test_cooperative_turn_end.py
  tests/rulings_general tests/test_ruling_coverage.py tests/test_activity.py
  tests/test_actor_guard.py tests/factions/test_flow_coverage.py` (+ test_tickets,
  test_pax_literal_guard): **2119 passed**.
- `uv run pytest -q tests/factions -n auto --dist worksteal`: **2216 passed**.
- `uv run pytest -q -n auto --dist worksteal` (full, incl. tests/engine): 12315 passed,
  15 failed, 3 worker crashes at that point in the session. Attribution after fixes:
  mine - engine `test_an_ended_turn_offers_only_turn_end`, absol/mahact/unit/relics TURN/END
  flows, literal-guard `secret` read (all fixed + green targeted); T-0862's in-flight files
  (Domna/Acropolis flows, legal_choices ruff import order - not edited per instructions);
  fuzz worker crashes = load artefacts (seed 1, seed 11, deal_rotation, dump_windows,
  warfare[14] each pass individually). The greedy smoke below found and fixed a real loop
  (settle reopening a declined offer when all passed -> `turn_is_over` guard in
  `maybe_open_turn_end_window` + regression test). A second full run was not repeated while
  the parallel builder is still editing the shared tree; recommend the orchestrator rerun it
  at commit time.
- `uv run ruff check src tests`: clean except ONE error in T-0862's
  `tests/engine/test_legal_choices.py:1657` (import sort; their file). My files clean.
- `uv run mypy src tests`: **Success: no issues found in 893 source files**.
- Frontend (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
  `npx eslint src/domains/game-shell src/domains/offers` exit 0;
  `npx vitest --run src/domains/game-shell src/domains/offers`: **143 files, 998 tests passed**.
- Greedy smoke: `uv run python -m tests.engine.fuzz --games 1 --seed 7 --seats
  greedy,greedy,greedy,greedy --rounds 3 --iterations 20 --out <tmp>/t0863-smoke2` ->
  `OK seed=7 ... round=3 steps=297, 0 failed, rejected candidates: 0` (exit 0). The same
  seed at default iterations first exposed the reopen loop above (3957 steps, 1878
  turn_end + 1859 offer_decline, stalled at max_steps) - fixed and covered by
  `test_end_of_action_phase_waits_for_the_held_window`.

### Anti-vacuity

Temporarily disabled (edit tool only, then restored): the hand-over call in
`triggers._maybe_complete_held_turn` and the `complete_turn_handover` /
`maybe_open_turn_end_window` calls in `core/step_settle.settle_step`. Run:
`uv run pytest -q tests/test_end_of_turn_window.py` -> **4 failed, 6 passed**
(failing: `test_window_opens_after_a_pass` - AssertionError at `assert
done.active_player_id == "p2"`; `test_manual_end_turn_opens_the_window_instead_of_handing_over`;
`test_forced_end_still_resolves_end_of_turn_abilities`;
`test_end_of_action_phase_waits_for_the_held_window` - `assert turn_flow.turn_is_over(done)`).
Restored -> **10 passed**. The tests therefore pin the new behaviour, not vacuous greens.

Skipped: second full-suite run (see above). Open questions: none blocking; expedition-alone
window semantics settled as documented in R31.10 (revisit if the user wants expedition-only
auto-open - the probe/decision guard would change in two places).

### Attempt 2

Combined Code Review + Ponytail Review + orchestrator findings, all fixed:

1. **Activity `turn.end`** (`activity.py`): the diff-based detection now keys on the window
   transition (held -> not held), not on an active-player change - the fact survives
   same-player hand-overs (all others passed / speaker ends the phase). Tests in
   `tests/test_activity.py`: normal hand-over (exactly once; the opening click carries
   none), same-player-stays, speaker-ends-phase (turn.end + phase_started in one entry).
2. **Production grant blocker**: `maybe_open_turn_end_window` and `complete_turn_handover`
   both refuse while `state.production_grant` is open (Sling Relay). Test:
   `test_open_production_grant_blocks_open_and_handover`.
3. **Crisis in held window**: `_hand_over_turn` honours the held window's provisional
   `next_player` (set by `skip_next_turn`) when it is a live unpassed player. Test:
   `test_crisis_skip_in_held_window_is_honoured_at_handover` (p2 skipped -> p3).
4. **Jupiter bonus restore**: `_finish_bonus_turn` (held branch) calls
   `action_budget.mark_turn_ended` again - expedition offered after the bonus, Fleet
   Logistics grants no extra action. Test:
   `test_jupiter_bonus_restores_end_of_turn_for_expedition_and_fleet`.
5. **`expedition_affordable`**: TG now convert via `payment.trade_good_value` (Mirror
   Computing = 2/TG), the central helper `validate_payment` charges with. Test:
   `test_expedition_affordable_counts_mirror_computing_trade_good_value`.
6. **Registry threading**: `_expedition_decision_open(state, pid, registry)` receives the
   registry `complete_turn_handover` was called with (no more `_bound_registry()` there).
7. **Engine legal**: the unreachable held guards in `_action_phase` deleted; `held` computed
   once at the top. `test_an_ended_turn_offers_only_turn_end` still green.
8. **One dry-run predicate**: `triggers._hook_applies` is now `fire`'s single applicability
   filter; new `triggers.would_offer` (optional: applicability + muting + cooperative pull
   outcome via the new non-mutating `cooperative.would_intercept`, factored out of
   `intercept` as `_intercept_decision`) and `triggers.decide_needs_player` (via the shared
   `decide_inputs`, now also used by `_decide`). `_turn_end_option_exists` is a thin loop
   over both - the old SELF/muting divergence is gone.
9. **`_new_source_offers`** factored out of `offer_new_source`/`_offer_new_source_held`.
10. **Missing tests added**: fresh-window Jupiter path
    (`test_jupiter_brain_in_fresh_window_after_offers_declined_first` - offers declined
    first, expedition keeps the turn held, Thunder's Edge placement opens a fresh TURN/END
    window), bot legal candidates while held
    (`tests/engine/test_legal_choices.py::test_held_end_of_turn_window_keeps_turn_end_available`),
    save/resume (`test_held_window_survives_save_and_resume`: JSON round-trip -> close ->
    hand-over), HTTP flow (`tests/factions/test_flows_planets.py::
    test_end_of_turn_window_opens_and_hands_over_over_http`: pass auto-opens over HTTP ->
    decline -> other player active).
11. **`flow_harness.pass_and_end`**: on a 422 it now ASSERTS the held state
    (`turn_end_window.held` for that player) instead of silently returning.
12. **Fuzz worker crashes**: cause found in `pyproject.toml` - a global 300 s
    pytest-timeout; seed 1 had NO per-test mark, seed 11 had 760 s, `test_dump_windows...`
    and `test_deal_rotation_resolves_each_gain` had none. Under `-n auto` (12 workers) +
    external load their wall times exceed the marks and xdist reports worker crashes (no
    assertion failures). Per this file's own convention (marks sized for xdist contention),
    marks were raised: seed 1 -> 900 s, seed 11 -> 1500 s, dump_windows/deal_rotation -> 900 s.
    **Partial baseline** (alternating HEAD/T-0863, alone, driver killed by session close
    before dump/deal runs; worktree removed): seed 1 HEAD 122.4s/121.7s vs T-0863
    123.5s/121.4s; seed 11 HEAD 541.3s/564.1s vs T-0863 550.6s/(killed) - no measurable
    difference on the two completed seeds, so no regression signal there. The five crashing
    tests also pass together with `-n 4` (5 passed, 548s) on this tree.
    Open: dump_windows/deal_rotation alternating timings and the steps/probe-count script
    (`t0863_probe_count.py`, settles + `_turn_end_option_exists` calls for seeds 1/11) were
    not completed - the raised marks rest on seed 1/11 parity + the timeout cause above;
    if dump/deal timings later show >20% T-0863 slowdown, revert those two marks and treat
    it as a regression.

Nits: R54.8 wording fixed (expedition alone does not open the window); ticket Context expiry
line aligned with R31.10 (effects expire at the TURN/END fire, when the window opens);
Pass buttons disabled while the held window is open (both panels, tooltip added); one shared
`isTurnEndWindow` helper next to `canExpedition` used by TurnControls + GameStatePanel;
notes/3 test now also asserts no further action/pass/end-over-the-window ("no further
abilities in that timing window"); **`TurnEndWindow.held` is a new state field - existing
games need a server restart to load it** (old saves default it to False, which is the
classic post-hand-over pause semantics).

#### Attempt 2 QA (this session)

- Ticket QA block chunk: **2110 passed**; `tests/test_activity.py` full file green;
  `tests/test_end_of_turn_window.py` 16 passed.
- `uv run ruff check src tests`: **All checks passed**. `uv run mypy src tests`:
  **Success: no issues found in 893 source files**.
- Frontend: tsc exit 0; eslint (game-shell + offers) exit 0; vitest **143 files, 999 tests
  passed**.
- Greedy smoke (seed 7 again): `--seats greedy,greedy,greedy,greedy --rounds 3
  --iterations 20` -> `OK seed=7 round=3 steps=297, 0 failed, rejected candidates: 0`.
- Full suite `uv run pytest -q -n auto --dist worksteal`: **12346 passed, 112 skipped in
  1689s, exit 0** (the run before the timeout-mark raise: 12342 passed, 4 xdist worker
  crashes on the fuzz tests above, no assertion failures).
- Open (from fix 12, session closed mid-baseline): alternating HEAD/T-0863 timings for
  `test_dump_windows...` + `test_deal_rotation_resolves_each_gain`, and the steps/probe
  count comparison - partial numbers recorded under fix 12 above.

#### Attempt 2 anti-vacuity (per new test, edit-revert -> fail -> restore -> pass)

- Activity (x2 of 3): restored the `after.active != ended` requirement ->
  `test_held_handover_same_player_stays...` + `test_speaker_ends_phase...` FAIL
  (`entry.action == "update"`); restored -> pass.
- Production grant: removed both `production_grant` guards -> test FAIL; restored -> pass.
- Crisis: `preferred = None` -> `test_crisis_skip...` FAIL (active p2); restored -> pass.
- Jupiter restore: removed `mark_turn_ended` -> Fleet test FAIL (actions_left > 0);
  restored -> pass.
- Mirror Computing: `tg_value = tg` -> affordable test FAIL; restored -> pass.
- Fresh window: `_offer_new_source_held` guard forced -> test FAIL
  (`placed.pending_window is None`); restored -> pass.
- HTTP flow: settle auto-open calls commented out ->
  `test_end_of_turn_window_opens_and_hands_over_over_http` FAIL (`window.get("held")` is
  None); restored -> pass.
- Bot candidates: `turn_ended_early` branch returning `[]` ->
  `test_held_end_of_turn_window_keeps_turn_end_available` FAIL ("no candidate at all");
  restored -> pass.
- Save/resume: covered by the same hand-over reverts above (decline -> hand-over assert);
  the JSON round-trip itself is exercised by the test passing on the restored code.

### Attempt 3

All 10 attempt-3 review items fixed (attempt 2 code continued on the shared tree):

1. **Deadlock (Coup d'Etat forced end, took_action_this_turn false):** web-data exposes per-player `turnEndedEarly` (`api/web_players.py`); `TurnControls.tsx` and `GameStatePanel.tsx` enable End turn from it and `expeditionButton.ts` enables Expedition from it (shared `isTurnEndWindow` unchanged for hidden End turn/disabled Pass). Vitest: TurnControls, GameStatePanel `PhaseControls`, expeditionButton. Core/HTTP test asserts web-data `turnEndedEarly` and End Turn/Expedition resolution.
2. **Shared hand-over guard:** `turn_flow._handover_blocker` (open window/offers, `production_grant`, `expeditions.pending_placement`) is shared by `complete_turn_handover` and the held End Turn branch of `end_turn`; the click declines only the expedition choice. Removed the unreachable explicit `pending_window` check from the held branch. Tests production grant and pending Thunder's Edge placement (placement still leads to Jupiter Brain).
3. **`triggers.would_offer` mirrors `fire`:** returns `not cooperative.would_intercept(...)` (a non-mutual pull records a boost and opens no offer, so it is not a turn-end option). Tests Garv and Gunn ASK/STANDING do not auto-open/end the turn, plus synthetic ASK/STANDING non-mutual and mutual pull `would_offer` vs `fire`.
4. **Crisis skip wraps to the ending player:** `_hand_over_turn` no longer rejects `preferred == current`; tests 2-player and 3-player where the others passed (p3 passed, p2 skipped -> p1 again).
5. **Activity false `turn.end`:** the held-handover diff fact requires `after.bonus_turn is None`; starting Jupiter Brain/Puppets from the held window is not the hand-over. Test held -> bonus -> hand-over has `turn.end` only at the real hand-over.
6. **Forced end with no offer but affordable expedition:** `_open_turn_end_window(forced=...)` holds until the expedition or End Turn decline; core test, bot legal candidate test (TurnEnd + expedition, both pass referee), R31.10 updated (R50.1/R54.8 aligned).
7. **`flow_harness.pass_and_end`:** declines the held offers (and clicks End Turn for the owed expedition) or fails loudly; Exterrix HTTP self-test. Existing faction flows that expect to answer turn-end offers now pass only (absol Tyrant/Maw, relics Tyrant); forced-end flows decline the held expedition (mahact Starlancer core+flow, xxcha Nullification, Il Na Viroset); `test_duress_survives_a_coup` declines p2's held expedition.
8. **Expedition payability one source:** `expeditions.cheapest_payment` is the single cost/legality source; `expedition_affordable` and `engine/legal_components.end_of_turn` use it; engine `_cheapest_payment` removed, pax literal guard map updated. All-six-slice parity test (affordable -> perform succeeds, unaffordable -> None).
9. **Small:** `fire` checks `hook_filter` before `_hook_applies` (condition) again; `_turn_end_option_exists` drops unused `registry`.
10. **Save/resume:** new test writes a held window through `EventStore` (SaveManager saves dir), loads `/saves/load` in a new app, declines the Exterrix offer, and asserts hand-over.

Callers searched for further held states with no move / double hand-over (none found): `end_turn(..., forced=True)` callers (`reactions_stop.Coup`, `xxcha` Nullification, `mahact` Starlancer, `invasion._finish_forced_end`, `elimination`, `tactical` own-token activation); `complete_turn_handover` callers (`triggers._settle_queue` / accept / decline, `expeditions.perform_expedition` / `place_thunders_edge`, `step_settle`, `_finish_bonus_turn`); `begin_bonus_action` from held (Jupiter/Puppets); `skip_next_turn`; `maybe_open_turn_end_window` vs `step_settle` ordering; auto-advance blocker (`phase_flow.ready_to_auto_advance`); production/placement blockers; both frontend panels.

#### Attempt 3 QA (this session)

- `uv run pytest -q tests/test_end_of_turn_window.py tests/test_cooperative_turn_end.py tests/rulings_general tests/test_ruling_coverage.py tests/test_activity.py tests/test_actor_guard.py tests/factions/test_flow_coverage.py`: **2144 passed in 50.26s**.
- `uv run pytest -q -n 6 tests/factions tests/engine/test_legal_choices.py tests/test_pax_literal_guard.py`: **2292 passed in 352.94s**.
- Extra targeted (post-change behaviour check): `uv run pytest -q tests/test_turn_flow.py tests/test_thunders_edge.py tests/test_legendary_planets.py tests/test_triggers.py tests/test_cooperative.py`: **255 passed in 6.76s**; `tests/test_web_data.py`: **69 passed in 8.32s**.
- `uv run ruff check src tests`: **All checks passed**. `uv run mypy <all changed python files>`: **no issues**.
- Frontend (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` no errors; `npx eslint src/domains/game-shell src/domains/offers` no issues; `npx vitest --run src/domains/game-shell src/domains/offers`: **1003 passed**.
- Greedy smoke (`--games 1 --seed 7 --seats greedy,greedy,greedy,greedy --rounds 3 --iterations 20 --out <temp>/t0863-smoke3`): `OK seed=7 mixed players=5 round=3 steps=297 695.2s`, `1 games, 297 steps, 0 failed`, `rejected candidates: 0` (exit 0).
- Full suite not run (per instructions).

#### Attempt 3 anti-vacuity (edit-revert -> fail -> restore -> pass)

- TurnControls/GameStatePanel/expeditionButton: forced `turnEndedEarly = false` in the three components -> 3 vitest failures (`TurnControls.test.tsx:253`, `expeditionButton.test.ts:66`, `GameStatePanel.test.tsx`); restored -> 1003 passed.
- `test_forced_end_without_action_can_decline_and_take_the_expedition`: removed web-data `turnEndedEarly` -> FAIL `KeyError: 'turnEndedEarly'` (`test_end_of_turn_window.py:392`); restored -> pass.
- `test_held_end_turn_refuses_while_production_grant_is_open` + `..._pending_placement_...`: disabled the two `_handover_blocker` guards -> both FAIL (`end_turn` accepted; placement ValueError regex got "not p1's turn"); restored -> pass.
- `test_non_mutual_turn_end_pull_does_not_open_the_window` (ask/standing) + `test_would_offer_mirrors_fire_for_a_non_mutual_pull` (ask/standing): `would_offer` returned `True` after muting -> 4 FAIL; restored. `test_would_offer_mirrors_fire_for_a_mutual_pull` (ask/standing): `would_offer` forced `False` -> 2 FAIL; restored -> all pass.
- `test_crisis_skip_wraps_to_the_ending_player` (2, 3): restored `preferred != current` -> both FAIL (`assert 'p2' == 'p1'`, line 474); restored -> pass.
- `test_bonus_action_from_a_held_window_is_not_a_turn_end_until_handover`: removed `after.bonus_turn is None` -> FAIL (`opening.action == "turn.end"`, line 2950); restored -> pass.
- `test_forced_end_without_offers_holds_for_an_affordable_expedition`: removed forced-expedition hold -> FAIL (`assert 'p1' == 'p2'`, line 490); restored -> pass.
- `test_forced_end_with_expedition_only_holds_and_bot_resolves_it`: removed `lc.end_of_turn` from `turn_ended_early` branch -> FAIL (`"expedition_perform" not in ['turn_end']`, line 932); restored -> pass.
- `test_pass_and_end_finishes_a_held_exterrix_window`: restored early silent return on held -> FAIL (`assert 'p2' == 'p1'`, line 820); restored -> pass.
- `test_cheapest_expedition_payment_covers_every_slice`: disabled `tradeGoods` branch -> FAIL (`AssertionError: tradeGoods`, line 543); restored -> pass.
- `test_held_window_resumes_from_a_real_save_file_and_hands_over`: excluded `TurnEndWindow.held` from serialization -> FAIL (`loaded held is None`, line 574); restored -> pass.

Smoke result: `OK seed=7 mixed players=5 round=3 steps=297 695.2s`; `1 games, 297 steps, 0 failed`; `rejected candidates: 0 (default candidate rejected: {})` — exit 0, no stall/loop (same 297 steps as attempt 2).

### Closing fix

Frontend-only closing fix (approved by the user; no `src/core` or Python changes):

- Shared `turnButtonBlockers` helper in `expeditionButton.ts` now drives both `TurnControls.tsx` and `GameStatePanel.tsx`: Pass is disabled (with tooltip) while `turnEndedEarly` / the held end-of-turn window is active; End turn is disabled with "Finish the production decision first." when `productionGrant` is open and "Place Thunder's Edge first." while `thundersEdge.pendingPlacement` is pending. Existing web-data fields (`productionGrant`, `thundersEdge.pendingPlacement`) suffice - no backend change. Coup d'Etat / forced-held state still keeps End Turn and Expedition enabled.
- `coachHint.ts` + `useCoachContext.ts`: `turnEndWindowOpen` (from the existing `isTurnEndWindow`) makes the coach say "End-of-turn options" / resolve the end-of-turn options, never "press End turn", while the held window is open.
- Vitest: TurnControls + GameStatePanel PhaseControls per state (Coup held, production grant, pending Thunder's Edge placement, normal action), `coachHint` and `useCoachContext` held-window hint. Anti-vacuity: forcing `turnButtonBlockers` to null -> 6 failures across both panels; restoring -> green. Reverting the hint branch and `turnEndWindowOpen` wiring -> 2 failures (`coachHint.test.ts`, `useCoachContext.test.tsx`); restored -> green.

QA (this session, real output):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/domains/game-shell src/domains/offers src/domains/tutorial`: no issues.
- `npx vitest --run src/domains/game-shell src/domains/offers src/domains/tutorial`: **1194 passed**.
- `uv run pytest -q tests/test_end_of_turn_window.py`: **24 passed**.
