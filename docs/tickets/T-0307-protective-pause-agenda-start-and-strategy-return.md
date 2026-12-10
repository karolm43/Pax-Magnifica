---
id: T-0307
title: Ancient Burial Sites and Political Stability get a protective pause, so another player's click cannot skip them
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

A player holding **Ancient Burial Sites** ("At the start of the agenda phase") or **Political Stability** ("When you
would return your strategy card(s) during the status phase") always gets the chance to play it. Today the speaker's
agenda reveal, or the automatic end of the status phase, closes the window in one step, and the Hold rewind cannot
bring it back (a deck draw / a round change is irreversible). After this ticket the game opens the same 10 s
protective pause it already uses for other key windows (banner with "Pass" / "More time"), and the agenda reveal and
the strategy-card return wait for it. User decision 2026-12-10: fix both slips.

## Context

- Audit: `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:48-64` - both cards are `slips` in official and PAX.
- Card text: `assets/data/action_cards/action_cards.json:3-11` (`abs`), `:683-690` (`stability`). No PAX version of
  either (`assets/config/pax.json:26-40`, `:317-331`); the PAX content set uses the official cards.
- Rulings (checked by `rulings` 2026-12-10, all implemented and tested; this ticket changes only *when the game
  waits*):
  - `docs/rules_tirules/C_action_cards.md:6-8` `C_action_cards/ancient-burial-sites/1`: played **before the first
    agenda is revealed** (tests `tests/rulings_general/test_rulings_ac_eco_planets.py:64-72`).
  - `C_action_cards.md:387` `political-stability/4`: "Return Strategy Cards" is the last status step; all other steps
    first (`tests/rulings_general/test_rulings_ac_agenda_riders.py:937-942`). `:388` `/4.1`: drawn in the status
    phase -> playable in it.
  - `docs/rules_tirules/R_abilities.md:37` and `:72`: a timing window closes only after every player has had the
    chance to resolve or has consecutively declined. This is the rule the slip breaks.
- The protective pause (RULES 54.10, `docs/rules/R54.md:46`): `src/core/reaction_pause.py:46-57` `PAUSE_POINTS`
  (`Point = (GameEvent, Moment)`, `:43`); opened by `reaction_pause.sync` (`:174-230`) after every step
  (`src/core/step_settle.py:112`), only when some player is eligible (`:191-193`); players without a matching card
  are auto-passed (`:220-222`). Gate: `timing.require_no_reaction_pause` (`src/core/timing.py:176-187`). Template:
  `(PHASE, END)` for Gift of Prescience (`reaction_pause.py:55`, provider `src/core/hooks/reactions_misc.py:105-118`,
  gate `src/core/turn_flow.py:639-641`).
- The windows already exist, only the pause points and the gates are missing:
  - Agenda start: provider `src/core/hooks/reactions_agenda.py:142-149` opens `OpenWindow(GameEvent.PHASE,
    Moment.START, {"player": speaker, "phase": "agenda"})` while `agenda.step is REVEAL`, no card, agenda #1, no
    history. It closes on `agenda_phase.reveal_agenda` (`src/core/agenda_phase.py:1339`) -> `_open_top_agenda`
    (`:1374-1413`, draw at `:1391`). Callers: `src/api/routers/agenda.py:52`, bot `src/engine/actions.py:472`.
    No pause gate in `reveal_agenda` today (only `cast_vote` `:980`, `skip_agenda` `:1078`).
  - Strategy-card return: provider `src/core/hooks/reactions_stop.py:260-272` opens
    `OpenWindow(GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN, {"player": pid})` at `StatusStep.COMPLETE`. It
    closes in `status_phase.finish_status` (`src/core/status_phase.py:606-649`: trigger `:631-632`, reset `:633`,
    next round `:637-638`). `finish_status` is reached by the automatic phase advance
    (`src/core/phase_flow.py:125-126`); `ready_to_auto_advance` already refuses while `reaction_pause` is open
    (`phase_flow.py:102-103`), and `step_settle._apply_rules` (which calls `sync`) runs **before** `_auto_advance`
    (`step_settle.py:82-84`, `:146-162`). So the pause opens first and the advance waits - verify this with a test.
- `(PHASE, START)` is a generic point: adding it also protects other start-of-phase windows (e.g. strategy phase
  start). That is intended (same rule, R_abilities 37/72). List every other provider that yields `PHASE/START` in
  `## Result` so the director sees which cards gain the pause.
- The pause label shown in `ReactionPauseBanner` comes from the pause (`reaction_pause.py:205-217`); make sure both
  new points produce a readable **English** label (e.g. "Start of the agenda phase", "Strategy cards are about to be
  returned"); the `EventInfo` text at `src/core/game_events.py:215-218` is Polish.
- Bots: `src/engine/legal.py:185-191` already handles any open pause (auto-pass / release / reaction cards). No bot
  change expected; `tests/engine/test_legal_windows.py` must stay green.
- Audit module: `src/audit/action_card_windows.py:224-230` `pause_coverage()` reads `PAUSE_POINTS`, and
  `_point_class` (`:429-483`) returns `WAITS` first for a covered point (`:438-439`), so both cards move to `waits`
  with no audit code change. Tests that assert the slip today: `tests/test_action_card_windows.py:32`
  (`SLIPS_CARD = "abs"`), `:209-218`, `:407-428`, `:431-447`.
- Activity feed: the pause is an existing mechanism with existing feed entries; no new event kind. If a new visible
  event appears, follow `core/activity.py` + `describeActivity.tsx` + `tests/test_activity.py`.
- Flow coverage: `tests/factions/test_flows_action_cards.py` holds the action-card API scenarios (T-0293);
  `tests/factions/test_flow_coverage.py` is the guard.
- Ordering: T-0301 owns `src/audit/action_card_windows.py`, `tests/test_action_card_windows.py` and
  `tests/factions/test_flows_action_cards.py`; T-0300 owns `docs/rules/R53.md`. Start only after both are committed.
- Out of this ticket, recorded by `rulings` (no decision yet): the Political Stability holder's initiative order in the
  next round (`src/core/initiative_zero.py:40-45` uses the lowest kept card; `R_initiative_order.md:13` says only
  cards chosen in the strategy phase count). Do not change it here.

## Steps

1. `src/core/reaction_pause.py:46-57` - add `(GameEvent.PHASE, Moment.START): ((GameEvent.PHASE, Moment.START),)` and
   `(GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN): ((GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN),)`; give both
   an English pause label.
2. `src/core/agenda_phase.py` `reveal_agenda` (`:1339`) - `timing.require_no_reaction_pause(state)` with the same
   `# protective pause (RULES.md 54.10)` comment as `:980`.
3. `src/core/status_phase.py` `finish_status` (`:606`) - `timing.require_no_reaction_pause(state)` before the return
   trigger (`:631`).
4. Tests in `tests/test_reaction_pause.py`: (a) agenda phase starts with a player holding `abs` -> pause open,
   `reveal_agenda` raises `ValueError`; after pass/release the reveal works; (b) status reaches `COMPLETE` with a
   player holding `stability` -> pause open, the automatic advance does not run, `finish_status` raises; after the
   pause the round advances; (c) neither card is in the game (absent from the deck and every hand) -> no pause,
   the flow is exactly as before.
5. `tests/test_action_card_windows.py` - `abs` and `stability` are now `waits`; rewrite the two slip scenarios
   (`:407-447`) to prove the engine waits (the reveal / round change is refused while the pause is open). Drop
   `SLIPS_CARD` or point it at nothing if no slip is left, and assert the slips count is 0.
6. `tests/factions/test_flows_action_cards.py` - two API scenarios with `@covers("action_cards:abs")` and
   `@covers("action_cards:stability")`: the holder sees the pause, plays the card through the API, the effect lands
   (cultural planets exhausted / strategy cards kept).
7. Regenerate the audit report: `uv run python -m src.audit.action_card_windows --write` (slips 0 / 0).
8. `docs/rules/R54.md:46` - list the two new pause points; `docs/rules/R53.md:191-192` and `:331` - one sentence each
   that the window is protected by the 54.10 pause.

## Done when

- A human holding Ancient Burial Sites sees the reaction banner at the start of the agenda phase and the speaker
  cannot reveal the first agenda until the pause is passed or over.
- A human holding Political Stability sees the banner at the last status step and the round does not change until the
  pause is passed or over.
- Neither card is in the game (absent from the deck and every hand), so no new pause appears (test (c)).
- `ACTION_CARD_WINDOWS.md` shows slips 0 / 0; `test_action_card_windows.py`, `test_flow_coverage.py`,
  `test_legal_windows.py` green.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
uv run pytest -q tests/rulings_general/test_rulings_ac_eco_planets.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_agenda.py tests/test_hold_rewind.py tests/test_turn_flow.py tests/test_activity.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run python -m src.audit.action_card_windows --write
uv run ruff check src/core/reaction_pause.py src/core/agenda_phase.py src/core/status_phase.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
uv run mypy src/core/reaction_pause.py src/core/agenda_phase.py src/core/status_phase.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
```

`tests/test_turn_flow.py:707-773` covers `phase_flow.ready_to_auto_advance` / the automatic advance.

## Result

status: review. Both slips are closed: the agenda-start pause blocks `reveal_agenda`, the
strategy-return pause blocks `finish_status` (and with it the automatic advance and the round
change). Audit report regenerated: **slips 0 / 0** (waits 37→41 official, 35→39 PAX).

### Changed files

- `src/core/reaction_pause.py` - `PAUSE_POINTS` gains `(PHASE, START)` and
  `(STRATEGY_CARDS_RETURNED, WHEN)`; module docstring lists both. **Labels:** no code needed -
  `timing_view.label` already yields English banner text for both: `label(PHASE, START,
  {"phase": "agenda"}) == "At the start of the agenda phase"`, `label(STRATEGY_CARDS_RETURNED,
  WHEN, ...) == "When strategy cards are returned"` (asserted in the new tests).
- `src/core/agenda_phase.py` - `reveal_agenda`: `timing.require_no_reaction_pause(state)`.
- `src/core/status_phase.py` - `finish_status`: `timing.require_no_reaction_pause(state)` after
  the Sabotage `held_play` check and before the round-limit end and the return trigger, so a
  pause also holds the `max_rounds` game end.
- `tests/test_reaction_pause.py` - 3 tests (a) agenda start, (b) strategy return incl. "the
  automatic advance does not run" and "after the pause the round advances", (c) no card in the
  game -> no pause and the flow is exactly as before.
- `tests/test_action_card_windows.py` - `SLIPS_CARD` dropped; `abs`/`stability` asserted `waits`;
  new `test_no_action_card_window_slips` (official + PAX, slips == 0); the two slip scenarios
  rewritten as "the engine waits" (the reveal is refused by the pause; the round does not
  change until the pause is over); `_agenda_phase` now lets the two new pauses elapse.
- `tests/factions/test_flows_action_cards.py` - `@covers("action_cards:abs")` and
  `@covers("action_cards:stability")` scenarios (pause visible, card played through the API,
  cultural planets exhausted / strategy cards kept into the next round); `_to_agenda` lets the
  new pauses elapse.
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` - regenerated with the script only.
- `docs/rules/R54.md:47` - the two new pause points; `docs/rules/R53.md:193`, `:332` - one
  sentence each that the window is protected by the 54.10 pause.

### Other providers of `PHASE/START` (they gain the pause too, as the ticket expects)

- `src/core/hooks/reactions_agenda.py:133` `agenda_windows` - agenda phase (`abs`).
- `src/core/hooks/reactions_misc.py:88` `strategy_phase_start` - `manipulate_investments`
  ("At the start of the strategy phase"); the audit moved it from `rewind` to `waits`.
  No other `@window_provider` yields `PHASE/START` (all remaining `PHASE/START` hits are
  `@on_event` hooks, not windows).

Activity feed: no new event kind. The pause is the existing mechanism (a `reaction-pause:*`
commit label); `ReactionPauseBanner` renders every pause, the banner text is the new English
labels above.

### QA (real output, this session)

```text
$ uv run pytest -q tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
55 passed in 69.23s

$ uv run pytest -q tests/rulings_general/test_rulings_ac_eco_planets.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_agenda.py tests/test_hold_rewind.py tests/test_turn_flow.py tests/test_activity.py
403 passed in 7.85s

$ uv run pytest -q tests/engine/test_legal_windows.py
45 passed in 3.89s

$ uv run python -m src.audit.action_card_windows --write
Wrote ...\docs\audit\2026-12-09\ACTION_CARD_WINDOWS.md
# Counts: waits 41 / 39, holder-gated 66 / 66, rewind 35 / 37, slips 0 / 0, unreachable 0 / 0

$ uv run ruff check src/core/reaction_pause.py src/core/agenda_phase.py src/core/status_phase.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
All checks passed!

$ uv run mypy <same files>
Success: no issues found in 6 source files

$ uv run python -m src.audit
Wynik: OK (same ostrzezenia lub czysto)   # the unchanged frontend data-diff warnings only

$ uv run pytest -q tests/test_tickets.py
6 passed
```

### Anti-vacuity

1. **Pause points removed** (both `PAUSE_POINTS` lines commented out, then restored):
   - `tests/test_reaction_pause.py` - 2 failed:
     `test_pauza_zwrotu_kart_strategii_blokuje_zmiane_rundy` at `assert pause is not None and
     (pause.event, pause.moment) == ("strategy.cards_returned", "when")` (pause was `None`);
     `test_pauza_startu_agendy_blokuje_pierwsze_ujawnienie` failed earlier in the same way.
     `11 passed` after the restore (`13 passed`).
   - `tests/test_action_card_windows.py -k "no_action_card_window_slips or scenario_cards or
     agenda_start_card or status_return_card"` - 5 failed: `test_scenario_cards_have_the_claimed_class`
     (`rows["abs"].klass == audit.WAITS` - was `slips`), `test_no_action_card_window_slips[official]`
     and `[pax-1.0]` (`slips == []` - got abs/stability), `test_agenda_start_card_waits_for_the_start_pause`
     and `test_status_return_card_waits_for_the_return_pause` (`assert state["phase"] == "STATUS"`
     - got `STRATEGY`). `5 passed` after the restore.
   - `tests/factions/test_flows_action_cards.py -k "ancient_burial or political_stability"` - 2 failed
     (`assert pause is not None ... ("phase", "start")`; `assert state["phase"] == "STATUS"` - got
     `STRATEGY`). `2 passed` after the restore.
2. **Gates removed** (`timing.require_no_reaction_pause` commented out in `reveal_agenda` and in
   `finish_status`, then restored): `tests/test_reaction_pause.py -k "startu_agendy or
   zwrotu_kart"` - 2 failed with `Failed: DID NOT RAISE ValueError` at
   `with pytest.raises(ValueError, match="react")` (lines 210 and 243); green again after the restore.

### Out-of-scope fallout the orchestrator must queue (not touched)

The new `STRATEGY_CARDS_RETURNED/WHEN` pause opens in every game whose table still holds
`stability` in the deck and where any player has an action card after status step 3 - that is
every `flow_harness` game (quick windows are off there). Flow helpers that assert the AGENDA or
STRATEGY phase *immediately after* `flow.finish_status()` now see `STATUS`. One-line fix in each:
`flow.pass_reactions()` right after `flow.finish_status()` (exactly what `_to_agenda` in
`tests/factions/test_flows_action_cards.py` got here). Confirmed failing files:
`tests/factions/test_flows_hacan.py::_to_vote`, `tests/factions/test_flows_mahact.py::_to_vote`,
`tests/test_flows_agenda.py::_to_agenda` (15 tests in those three files; same helper pattern also in
`test_flows_absol.py:424`, `test_flows_arborec.py:46`, `test_flows_deepwrought.py:170`,
`test_flows_firmament.py:361,490,521`, `test_flows_keleres.py:226`, `test_flows_naalu.py:123,170`,
`test_flows_nekro.py:62`, `test_flows_pax_notes.py:86`, `test_flows_xxcha.py:34`,
`tests/factions/test_rulings_hacan.py:411`, `tests/factions/test_rulings_sol.py:316`,
`tests/test_pax_agendas_1.py:554`). UI games are unaffected (Quick windows on: a pause where every
eligible player is auto-passed does not open, so the pause only appears when the holder is asked).
Not edited: out of this ticket's file list.

Also out of scope, for the audit's owner: `src/audit/action_card_windows.py:737-740` still emits
the fixed sentence "`abs`: the first agenda reveal draws the agenda deck... `stability`: ...
Both are playable in the window NOW..." under a now-empty **Slips** section. The report is
generated, so the paragraph should become conditional on `slips` in a follow-up ticket (report
not hand-edited here).

No open question: the two rulings the change relies on were already implemented and tested.

### Attempt 2 (review rework: central flow fix, audit paragraph, full-suite sweep)

Supersedes "Out-of-scope fallout" above: the 26 flow breakages are fixed centrally, not per file.

**Central fix - `tests/factions/flow_harness.py`.**
- `Flow.pass_reactions()` is now a loop over a new single-step `Flow.release_pause()` (same
  behaviour: server clock +1 s past the pause, one release per pause, snapshot taken).
- `Flow.finish_status(*, stop_at: str | None = None)`: after the last redistribute it lets every
  protective pause elapse (`pass_reactions`) - finishing the status phase means everybody is done
  with its windows. `stop_at` keeps ONE window open for a scenario after releasing the others:
  `"strategy.cards_returned"` (Political Stability) or `"phase"` (start of the next phase,
  Ancient Burial Sites); it raises `AssertionError` if that pause is never reached. No scenario
  assertion was weakened - only the pause bookkeeping moved into the harness.
- Used as `finish_status()` by `_to_agenda`-style helpers (default elapses everything),
  `stop_at="phase"` by the agenda-start scenario, `stop_at="strategy.cards_returned"` by the
  Political Stability scenario. `tests/test_action_card_windows.py::_finish_status_steps` passes
  `stop_at` through; the duplicated `_status_scoring_steps` / `_release_pause` / `_release_until`
  helpers are gone.

**`src/audit/action_card_windows.py` (`render_markdown`, Slips section).** The hardcoded
"`abs`: the first agenda reveal draws… `stability`: … Both are playable in the window NOW…"
paragraph is gone: the rows of the Slips table now generate their own one-line explanation
(`"<card> (<set>): <what closes it>."`) plus the general closing sentence, and nothing prints when
the table is empty (`_None._`). Report regenerated with the script only.

**`tests/test_status_api.py`** (the two non-engine API failures caused by the new pause):
- the `client` fixture now gets a controllable server clock (`now=lambda: clock[0]`, a new
  `clock` fixture), and `_pass_pauses(client, clock)` releases every open protective pause by
  advancing that clock - the same mechanism the flow harness and `tests/test_reaction_pause.py`
  use. The two tests call it after the last redistribute; their phase/round assertions are
  unchanged.

**Full-suite sweep (real output, `-n 4`, this session).**

```text
$ uv run pytest -q -n 4 tests/factions tests/rulings_general tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_agenda_phase.py tests/test_status_phase.py
1 failed, 3490 passed in 194.97s
  FAILED tests/rulings_general/test_rulings_leaders.py::test_a_hero_is_purged_after_its_abilities_are_resolved  (pre-existing, unrelated)

$ uv run pytest -q -n 4 --ignore=tests/engine          # before tests/test_status_api.py was fixed
4 failed, 9520 passed, 112 skipped in 526.74s
$ uv run pytest -q -n 4 --ignore=tests/engine          # after the fix
2 failed, 9522 passed, 112 skipped in 599.16s
  FAILED tests/rulings_general/test_rulings_leaders.py::test_a_hero_is_purged_after_its_abilities_are_resolved
  FAILED tests/test_web_data.py::test_set_player_hand_endpoint_populates_hand

$ uv run pytest -q tests/engine/test_legal_windows.py
45 passed in 4.18s

$ uv run pytest -q tests/engine/test_fuzz_games.py -k "bots_game_survives or reproduces"
7 passed, 19 deselected in 674.98s (0:11:14)
```

`-k "smoke or short"` matches **no test** in `tests/engine/test_fuzz_games.py` (there is no test
with `smoke` or `short` in its name). The 2-round all-bot smoke games are
`test_random_bots_game_survives` (seeds 1/2/11/125), `test_pax_bots_game_survives` and
`test_a_seed_reproduces_the_whole_game` - run above, all green, so bots answer the two new pauses
in full rounds (the engine auto-pass/release path in `src/core/reaction_pause.py:220-230` and
`src/engine/legal.py:185-191`).

The two remaining failures are **not caused by this ticket** and were red before it:
- `test_rulings_leaders.py::test_a_hero_is_purged_after_its_abilities_are_resolved` asserts on
  card TEXT from `registry.leaders` ("ACTION: PLACE THIS CARD…" on `letnevhero`); no pause is
  involved. `assets/` and that test file are unmodified in the working tree (`git status`).
- `test_web_data.py::test_set_player_hand_endpoint_populates_hand` gets
  `422 {"detail": "Unknown action card: bounty"}`: `bounty` exists only in `assets/data/
  action_cards/acd2.json` and is not in the official catalog of the enabled sources. Verified with
  the state in hand: `phase STRATEGY pause None` right before the call, so no reaction pause is
  involved.

**QA re-run after the rework**

```text
$ uv run pytest -q tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py tests/test_status_api.py
60 passed in 82.44s

$ uv run pytest -q tests/rulings_general/test_rulings_ac_eco_planets.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_agenda.py tests/test_hold_rewind.py tests/test_turn_flow.py tests/test_activity.py
403 passed in 7.85s

$ uv run python -m src.audit.action_card_windows --write
Wrote ...\docs\audit\2026-12-09\ACTION_CARD_WINDOWS.md   # slips 0 / 0, "## Slips" = _None._

$ uv run ruff check <changed files: core x3, audit, 5 test files>
All checks passed!

$ uv run mypy <same files>
Success: no issues found in 9 source files

$ uv run python -m src.audit
Wynik: OK (same ostrzezenia lub czysto)

$ uv run pytest -q tests/test_tickets.py
6 passed
```

**Anti-vacuity (re-proven on the reworked tests)**

1. Both `PAUSE_POINTS` lines commented out, then restored:
   - `tests/test_reaction_pause.py` - 2 failed (`test_pauza_zwrotu_kart_strategii_blokuje_zmiane_rundy`
     at `assert pause is not None and (pause.event, pause.moment) == ("strategy.cards_returned",
     "when")` - pause `None`; `test_pauza_startu_agendy_blokuje_pierwsze_ujawnienie` the same);
     `13 passed` after the restore.
   - `tests/test_action_card_windows.py -k "no_action_card_window_slips or scenario_cards or
     agenda_start_card or status_return_card or protective_pause"` - 5 failed (class `slips`,
     slips list non-empty, and both scenarios seeing `STRATEGY` instead of `STATUS`);
     `6 passed` after the restore.
   - `tests/factions/test_flows_action_cards.py -k "ancient_burial or political_stability or
     distinguished"` - 2 failed (no pause of the expected event); `3 passed` after the restore.
2. Both `timing.require_no_reaction_pause(state)` gates commented out, then restored:
   - `tests/test_reaction_pause.py -k "startu_agendy or zwrotu_kart"` - 2 failed with
     `Failed: DID NOT RAISE ValueError` at `with pytest.raises(ValueError, match="react")`
     (lines 210 and 243); green after the restore.
   - `tests/test_action_card_windows.py -k "agenda_start_card"` -
     `assert refused.status_code == 422` got `200`; green after the restore. The flow stability
     scenario stays green without the `finish_status` gate (it never calls `finish_status`: the
     automatic advance is stopped by `phase_flow.ready_to_auto_advance`), so the gate is covered
     by the unit test above, which does fail without it.
3. Harness `stop_at`: both branches are exercised by the reworked scenarios (default in
   `_agenda_phase`/`_to_agenda`; `"phase"` and `"strategy.cards_returned"` in the two T-0307
   scenarios). With both pause points removed, `stop_at="strategy.cards_returned"` never finds its
   pause and the scenario fails - i.e. the parameter really drives the window the test then plays
   in, not a fixed no-op.

### Changed files (attempt 2 adds)

`tests/factions/flow_harness.py`, `src/audit/action_card_windows.py`, `tests/test_status_api.py`,
plus the retargeted `tests/test_action_card_windows.py` and
`tests/factions/test_flows_action_cards.py` helper calls and the regenerated
`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`. No game-rule behaviour changed in this attempt
(the three `src/core/` files are byte-identical to attempt 1's review state).

### Attempt 3 (items 2 and 3 only; item 1 stopped by user decision)

**Item 1 - stopped and fully reverted.** The tolerance for a hand card outside the active content
set is gone: `src/core/reaction_window.py` is byte-identical to HEAD (`git diff` empty; the
`_known_hand` helper and its use in `has_playable_reaction` removed), the regression test was
deleted, and `tests/test_web_data.py` / `assets/` were never touched. Reason (user decision
pending): `bounty` is not an official card, so the `/player/hand/set` test itself is the open
question, not the pause. `tests/test_web_data.py::test_set_player_hand_endpoint_populates_hand`
is therefore listed below as a **known failure, awaiting the user decision on the non-official
card in the test**. Note: reverting also removed the central-point violation that `_known_hand`
introduced (`core/reaction_window.py` writing `action_cards` / `promissory_notes` outside their
owner modules, caught by `tests/test_central_points.py` - it was mine, now gone).

**Item 2 - the false strategy-phase claim and the audit (soft option, no gate added).**
- `docs/rules/R54.md:47`: the pause list now says the **agenda** start is gated by
  `agenda_phase.reveal_agenda` (Ancient Burial Sites) and the strategy-card return by
  `status_phase.finish_status` (Political Stability), and adds an explicit ⚠️ that the same
  `PHASE/START` point also opens at the strategy-phase start but that window is **NOT gated yet**
  (`strategy_phase.pick_strategy_card` has no pause gate, so the first pick still closes
  Manipulate Investments / Summit) - open follow-up for the director.
- `src/audit/action_card_windows.py` (classifier input, not the report): new
  `GATED_BY_PHASE = {("phase", "start"): "agenda"}` + `pause_gated(point, provider_phase)`;
  `_point_class` asks `pause_gated` instead of a bare `point in pause_coverage()`. A pause point is
  `waits` only where a step actually waits for it.
- Regenerated report (script only): waits **39 / 37**, holder-gated 66 / 66, rewind **37 / 39**,
  slips **0 / 0**, unreachable 0 / 0. `investments` and `summit` are back in the rewind table
  ("the first strategy pick") for both sets; `abs` (waits) and `stability` (waits) keep their pause.
- `tests/test_action_card_windows.py`: `test_pause_points_come_from_reaction_pause` feeds the
  gated phase for each point and asserts the strategy-phase start classifies as `rewind` with
  "the first strategy pick"; `test_scenario_cards_have_the_claimed_class` pins
  `investments`/`summit` to `rewind` (they would fail if the pause claim came back).

**Item 3 - nits.**
- `tests/factions/flow_harness.py:671` `finish_status(*, stop_at=None)` now matches **event and
  moment** (`"strategy.cards_returned/when"`, `"phase/start"`) and raises `AssertionError` when
  `stop_at` is given and that pause never opens (`no pause of ... after the status phase` /
  `did not reach the pause of ...`), as its docstring says. Call sites updated.
- English inline comments: `status_phase.py:621` and `agenda_phase.py:1345` now read
  `# protective pause (RULES.md 54.10)`.
- The "no pause" case is worded "absent from the game" everywhere it is claimed: the ticket's
  `## Done when` and Steps 4(c), the `test_bez_abs_i_stability_nowa_pauza_sie_nie_otwiera`
  docstring, and R54 (which never claimed "from any hand"; its opening rule is unchanged).

**QA (this session, `-n 4`)**

```text
$ uv run pytest -q tests/test_web_data.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/test_status_api.py tests/engine/test_legal_windows.py
1 failed, 165 passed in 70.38s
  FAILED tests/test_web_data.py::test_set_player_hand_endpoint_populates_hand   [known failure, awaiting user decision]

$ uv run pytest -q -n 4 --ignore=tests/engine
2 failed, 9522 passed, 112 skipped in 396.47s
  FAILED tests/test_web_data.py::test_set_player_hand_endpoint_populates_hand            [known failure]
  FAILED tests/test_component_windows.py::test_pause_points_come_from_reaction_pause      [see below]

$ uv run ruff check <10 changed files>
All checks passed!

$ uv run mypy <9 changed files>
Success: no issues found in 9 source files

$ uv run python -m src.audit
Wynik: OK (same ostrzezenia lub czysto)

$ uv run pytest -q tests/test_tickets.py
6 passed
```

**The `test_component_windows.py` failure is T-0309's untracked WIP file (T-0307 must not touch
it).** It is a direct consequence of the new `(PHASE, START)` pause point: that module shares my
`cards._point_class` and its probe passes `phase=""` (no phase), so the point now classifies as
`slips` for a `hand` channel instead of `waits` (`assert 'slips' == 'waits'`,
`tests/test_component_windows.py:110`). One-line fix for its owner, matching what T-0307 did in
the action-card audit test:

```python
    for point in expected:
        klass, _closes, _block = audit.classify_point(
            point, audit.RULES.get(point), SELF,
            phase=audit.cards.GATED_BY_PHASE.get(point, ""), channel="hand",
        )
        assert klass == audit.WAITS, point
```
(The engine fact is the same one my test encodes: the point is protected only in the agenda
phase.)

**HEAD baseline (proof for the `-n 4` numbers).** `git archive HEAD` into a temp dir + the repo's
venv python: `1 failed, 9497 passed, 112 skipped` - the only failure is
`tests/test_demo_map.py::test_demo_tiles_image_files_exist`, which needs the graphics that live
outside the repo (absent in the copy; it passes in the working tree). So the working tree fails
one test more than HEAD: the known `test_web_data` one.

**Order-dependent flake in `tests/rulings_general/test_rulings_leaders.py` (not touched).**
`test_a_hero_is_purged_after_its_abilities_are_resolved` failed in two earlier `-n 4` runs of this
ticket (attempt 2 and the first attempt-3 run) and passed in the last two full runs. It passes
alone, as a file (`30 passed`), and at HEAD. It depends on the global `rules_hooks.all_hooks()`
(`leaders._purges_at_round_end` -> `usage_cost` returns `None` for `letnevhero` once the official
ROUND.END purge hook is loaded), i.e. on which tests shared the worker - no file of this ticket is
on that path (`leaders.py`, `assets/`, the test file are unmodified). Reported, not "fixed".

**Anti-vacuity (re-proven for attempt 3's own change)**

- Audit classifier: `_point_class` temporarily back to `point in pause_coverage()` ->
  `tests/test_action_card_windows.py -k "scenario_cards or pause_points or
  no_action_card_window_slips"` = **2 failed** (`rows["investments"].klass` `'waits' != 'rewind'`;
  `('phase','start')` probe expected `waits`), **4 passed** after the restore.
- Item 1 is reverted, so its old anti-vacuity run no longer applies; nothing of it remains.
- Item 3 is structural (parameter matching, error text, comments): the harness branches are
  exercised by the two T-0307 scenarios (`"strategy.cards_returned/when"` and `"phase/start"`),
  which fail if the pause points are removed (see Attempt 1/2 anti-vacuity) - the "never reached"
  raise itself has no dedicated negative test (it would need a deliberately wrong event).

## Out of scope

- The Political Stability holder's initiative order (open question, see `## Context`).
- Two copies of the same card in one window, and the disabled `project_pi` / `miltymod` variants of `abs`.
- Any frontend change: `ReactionPauseBanner` already renders every pause.
- The other `rewind`-class cards of the audit (combat windows blocked by a die roll).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).
