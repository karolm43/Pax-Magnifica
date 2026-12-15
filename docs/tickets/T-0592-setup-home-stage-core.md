---
id: T-0592
title: Setup core - home placement and starting-tech choice in game, Ready, automatic Custodians and Stage I reveal
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

A new game opens in setup with every player's starting units already placed by the faction default and, for factions
that choose starting technologies, no starting tech yet. Each player (simultaneously) may rearrange their starting
ground forces and structures among their home planets, picks their starting technologies if their sheet says
"choose", keeps 1 of 2 secret objectives, and is then ready. When the last player is ready, the engine places the
Custodians token on Mecatol Rex and reveals two Stage I objectives by itself, the deferred Keleres / Deepwrought
choices run as today, and the strategy phase starts. Bots are ready at once with the defaults.

## Context

- Source: `docs/rules/R45.md` §45.4 (written by T-0591 - read it first), R02 §2c, R16 16a, `R_structures.md:10-16`
  (1 dock / 2 PDS per planet), Saar Floating Factory in space (R62 §62.14).
- Today: `src/core/game_setup.py` - stages `SECRETS -> CUSTODIANS -> OBJECTIVES` (`:1-13`), `begin_setup` `:144-164`
  (bots auto-pick secrets `:154-163`), `choose_secret` `:167-195`, `place_custodians` `:198-205`,
  `reveal_objectives` `:208-227` (sets `setup=None`, first strategy picker, fires `GameEvent.SETUP` `:219-220`),
  `_advance` `:278-290`. `SetupStage` / `SetupState` `src/core/game_state.py:712-736`.
- Starting units: `src/core/faction_setup.py` `apply_setup_to_state` `:178-248`, `build_setup_plan` `:298-331`
  (suffix -> planet, fallback first home planet). Starting tech: `resolve_starting_tech` `:133-175` (`chosen=None` ->
  first N options `:158-159` today); `src/core/new_game.py:146,161,518` passes `starting_tech` from the request.
- Engine / bots: `src/engine/legal.py:339-350` (setup legal actions), `src/engine/actions.py:67,356-366`
  (`setup_secret`, custodians, reveal), `src/api/bot_http.py:40` - the bot path and the HTTP path must stay in parity
  (`tests/engine/test_actions_parity.py`).
- Keep backward compatibility: a `starting_tech` given in the new-game request (tests, lab, bots, old saves) still
  resolves at creation and leaves nothing pending; states with `setup=None` are untouched.
- Lesson T-0558: grep every caller of a changed predicate (actor wait reasons `src/core/actor.py:300-315`, engine
  legal, web setup) before editing.

## Steps

1. `src/core/game_state.py` - `SetupState`: `home_ready: set[str]`, `tech_pending: dict[str, int]` (player -> amount
   still to choose); stages become `HOME` (placement + tech + secret, simultaneous) -> done (keep `CUSTODIANS` /
   `OBJECTIVES` enum values only if old saves need them to load).
2. `src/core/faction_setup.py` / `src/core/new_game.py` - when the request gives no `starting_tech` for a chooser,
   leave its techs empty and record `tech_pending` (deferred factions unchanged).
3. `src/core/game_setup.py` - `set_home_setup(state, player_id, placement, starting_tech)`: validates placement
   (exactly the player's starting ground forces / structures, only home-system planets they control, structure
   limits, ships and Saar Floating Factory stay in space) and tech (exact amount, allowed options; same checks as
   `resolve_starting_tech`); applies both through the central unit/tech functions; marks `home_ready` only when the
   secret is also chosen. `choose_secret` marks ready when home is already set. When everyone is ready:
   `place_custodians` + `reveal_objectives` run in the same commit (no speaker click). Illegal input -> `ValueError`.
4. `src/core/game_setup.py` `begin_setup` - bots: default placement, first-N tech options (as today), secret as
   today, ready.
5. `src/engine/legal.py`, `src/engine/actions.py`, `src/api/bot_http.py` - one `setup_home` action (default placement
   + tech) for engine-driven seats; drop the custodians / reveal actions from legal setup moves.
6. `src/core/actor.py:300-315` - setup wait reason: "choosing their setup" for players not ready; drop the speaker
   Custodians / reveal reasons.
7. `src/api/routers/setup.py` - `POST /setup/home` (`actor: ActorId`, body `placement` + `starting_tech`) next to
   `/setup/secret` (`:22-37`); remove `/setup/custodians` and `/setup/reveal-objectives` (`:40-80`); `/setup/skip`
   (host) keeps defaults for everyone and ends setup. `tests/setup_helpers.py:39-42` (shared "finish setup" helper)
   switches to `/setup/home` + `/setup/secret`; every test that called the removed routes is updated
   (`rg -n "setup/custodians|reveal-objectives" tests`). Guard `tests/test_actor_guard.py` stays green.
8. Tests: `tests/test_game_setup.py` - placement moves 1 infantry between home planets; second dock on one planet ->
   `ValueError`; a PDS in space -> `ValueError`; Saar Floating Factory stays in space; Winnu must pick exactly 1 from
   its options; ready only after placement + secret; last ready -> Custodians on Mecatol, 2 Stage I revealed,
   `setup is None`, strategy picker set; request with `starting_tech` -> nothing pending; bots ready at creation.
   `tests/engine/test_actions_parity.py` - `setup_home` parity case. `tests/test_wait_reasons.py` updated.

## Done when

- Setup works as above in core and engine; all listed tests green; new tests red on HEAD.

## QA

```bash
uv run pytest -q tests/test_game_setup.py tests/test_faction_setup.py tests/test_setup_factions.py tests/test_wait_reasons.py tests/test_network_game.py tests/test_actor_guard.py tests/engine/test_actions_parity.py tests/factions/test_keleres.py tests/factions/test_deepwrought.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/core/game_setup.py src/core/game_state.py src/core/faction_setup.py src/core/new_game.py src/core/actor.py src/engine/legal.py src/engine/actions.py src/api/bot_http.py src/api/routers/setup.py tests/setup_helpers.py
uv run mypy src/core/game_setup.py src/core/game_state.py src/core/faction_setup.py src/core/new_game.py src/core/actor.py src/engine/legal.py src/engine/actions.py src/api/bot_http.py src/api/routers/setup.py tests/setup_helpers.py
```

## Out of scope

- web-data and activity lines (T-0593), frontend (T-0594..T-0596), the lobby chooser (T-0595).
- The broad `--ignore=tests/engine` run is here because `tests/setup_helpers.py` is shared by many suites; restart
  the backend after commit (new route).

## Result

- Implemented:
  - `SetupState` HOME stage with `home_ready`/`tech_pending` (plus internal `home_placed`), legacy
    `SECRETS|CUSTODIANS|OBJECTIVES` stages kept for old saves.
  - `set_home_setup` with placement validation (exact ground forces/structures, home planets, structure
    limits, ships/floating structures stay in space), starting-tech choice via `resolve_starting_tech`
    checks; applies units through `unit_ops.replace_zone_units` and tech through
    `technology.add_setup_technologies`; ready when home + secret are both set; auto Custodians + Stage I
    reveal when the last player becomes ready.
  - Bots place default home + first-N tech + secret and are ready at creation; `skip_setup` fills defaults
    for everyone and ends setup; legacy saves still load and finish through the old sequence / host skip.
  - Engine `setup_home` action + legal move (default placement/tech); removed setup custodians/reveal actions
    and HTTP routes; wait reasons are "choosing their setup" for unready players; settle label
    `settle_labels.setup_home` mirrored in `engine.actions.step_label`.
- Changed files: `src/core/{game_state,game_setup,faction_setup,actor,settle_labels}.py`,
  `src/api/{bot_http.py,routers/setup.py,schemas/setup.py}`,
  `src/engine/{legal,actions}.py`, `tests/setup_helpers.py`, `tests/test_game_setup.py`,
  `tests/test_wait_reasons.py`, `tests/test_network_game.py`, `tests/test_bot_seat.py`,
  `tests/test_web_data.py`, `tests/test_settle_label_classification.py`,
  `tests/engine/{test_actions_parity.py,test_compute.py,test_passive_games.py,fuzz.py}`.
- QA results:
  - Targeted: `uv run pytest -q tests/test_game_setup.py tests/test_faction_setup.py tests/test_setup_factions.py tests/test_wait_reasons.py tests/test_network_game.py tests/test_actor_guard.py tests/engine/test_actions_parity.py tests/factions/test_keleres.py tests/factions/test_deepwrought.py`
    -> `603 passed in 128.75s`.
  - Broad: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
    -> `11307 passed, 4 failed, 112 skipped in 427.62s`.
    Failures are outside this ticket's changed files: `test_pax_agendas_2.py::test_ixthian_disaster_neighbour_losses_all_at_once`
    (passes when run alone; xdist/order-flaky), `test_presence.py::test_a_lobby_member_without_a_seat_relays_nothing`
    (seats/lobby `game_started` inference on `initial_state` with players), `test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count`
    (`src/core/milty_slices.py` `emelpar` reads), `test_pax_no_mod_names.py::test_every_pax_source_carries_the_pax_badge`
    (`uncharted_space` source badge). None touch setup files; no source changes for them made here.
  - `uv run ruff check ...` (listed QA files) -> `No issues found`.
  - `uv run mypy ...` (listed QA files) -> `No issues found`.
  - Extra verification: `tests/test_bot_seat.py tests/test_web_data.py tests/test_settle_label_classification.py
    tests/test_timing_emissions.py tests/engine/test_compute.py tests/test_activity.py` -> `271 passed`;
    `tests/factions/test_flows_deepwrought.py tests/factions/test_flows_sol.py tests/test_bot_seat.py tests/engine/test_bot_runner.py`
    -> `57 passed`; `tests/test_messages.py::test_no_old_error_wording_in_raise_lines` + `tests/test_central_points.py::test_pola_stanu_zmienia_tylko_modul_wlasciciel`
    green after fixing our messages/central-point writes.
  - Skipped: full `tests/engine/` suite (ticket QA excludes it; slow simulation), frontend (out of scope).
- Restart backend after commit (new `/setup/home` route, removed old setup routes).
- Open questions: none.

### Anti-vacuity

- Auto finish on last Ready (`game_setup._advance` HOME branch temporarily `return state`): failed
  `test_full_setup_flow_ends_with_strategy_phase` (`test_game_setup.py:193` `assert ... is None`),
  `test_last_ready_places_custodians_reveals_objectives_and_sets_strategy_picker` (`:448`),
  `test_bots_are_ready_at_creation_with_defaults` (`:431`); restored -> green (`62 passed`).
- Deferred starting tech / `tech_pending` (temporarily removed assignment in `begin_setup`): failed
  `test_winnu_must_pick_exactly_one_tech_from_its_options` (`test_game_setup.py:369` `assert {} == {'p1': 1}`),
  `test_starting_tech_choice_is_deferred_to_the_setup_window` (`test_web_data.py:966`),
  `test_setup_home_matches_http` (`test_actions_parity.py:135` `assert None`); restored -> green.
- Setup wait reason (temporarily changed summary): failed `test_setup_waits_for_every_unready_player`
  (`test_wait_reasons.py:168` `assert False`); restored -> green.
- Engine `setup_home` legal action (temporarily disabled adding it): failed `test_setup_home_matches_http`
  (`test_actions_parity.py:134` `StopIteration`) and `test_setup_secret_is_drawn_for_a_passive_bot_only`
  (`test_bot_seat.py:118` list missing `setup_home`); restored -> green.
- Legacy save finishing (temporarily forced `skip_setup` through HOME branch): failed
  `test_legacy_setup_save_keeps_old_stages_and_finishes` (`ValueError: Home setup is not in progress.`);
  restored -> green.
- Placement validation (temporarily disabled structure-limit and floating checks): failed
  `test_second_space_dock_on_one_planet_is_rejected` (`test_game_setup.py:313` expected "at most 1 spacedock")
  and `test_saar_floating_factory_stays_in_space` (`:363` expected "floating structure"); restored -> green.

### Review

Reviewer APPROVE (orchestrator 2026-12-15); orchestrator QA 575 passed, ruff clean. Nits: frontend still calls removed `/setup/custodians` and `/setup/reveal-objectives` (`useBoardEditor.ts:1193,1201`, T-0594); `activity.py` quiet prefixes lack `setup:home:` (T-0593); no direct tests for exact-total mismatch, non-home planet, Ready twice, HOME-state save round trip. Pre-existing on clean HEAD (not this ticket): `test_presence` lobby member, `test_pax_literal_guard` emelpar in `milty_slices.py`, `test_pax_no_mod_names` uncharted_space badge.
