---
id: T-0198
title: PAX partial agendas - Minister of Antiquities, Minister of Policy, Search Warrant, Shared Research
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

The four Absol agendas that are `partial` today do everything their cards say, with every choice popping up for
the right player.

## Context

- Rulings: `docs/rules_pax/C_agendas.md` `## Minister of Antiquities`, `## Minister of Policy`, `## Search Warrant`,
  `## Shared Research`. Cards: `assets/data/agendas/absol.json`.
- Declared partials: `src/core/hooks/agendas_pax_2.py:177-182` (Antiquities: draw a relic instead of scoring),
  `:433-438` (Policy: status-phase action-card deal needs a peek inside `status_phase._deal`),
  `src/core/hooks/agendas_pax_3.py:840-845` (Search Warrant: hand a discarded secret to a token holder),
  `:969-974` (Shared Research: several frontier tokens and the frontier-token movement exception).
- Lane A, after T-0197 and T-0189 (T-0189 owns `status_phase.py` first).

## Steps

1. Each missing clause through the central point it touches (status-phase deal hook, relic draw, secret hand-over,
   exploration of frontier tokens), no `if card ==` in core; numbers from the card text.
2. Remove the `declare_partial` of each finished card; `uv run python -m src.audit.pax_coverage --write`.
3. Tests: units in `tests/test_pax_agendas_2.py` / `test_pax_agendas_3.py`; API flows in
   `tests/factions/test_flows_absol.py`; Activity lines (append only in `tests/test_activity.py`).

## Done when

- The four cards are `coded`; flows green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/factions/test_flows_absol.py tests/test_status_phase.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/agendas_pax_2.py src/core/hooks/agendas_pax_3.py src/core/status_phase.py
uv run mypy src/core/hooks/agendas_pax_2.py src/core/hooks/agendas_pax_3.py src/core/status_phase.py
```

## Out of scope

- `frontend/**` (any window these need is listed in the Result for phase 5).


## Result

### Orchestrator decisions (2026-12-08)

- Minister of Policy: the deal pauses status step 3 through an internal offer in `status_phase.py`
  (no new state field); steps 4-5 resume through one public function the card answers with; cards move
  through `card_draw` / `give_action_card`; the owner sees players + 1 cards privately; the feed carries
  counts only; an API flow is required.
- Shared Research: lane A may pass the system position to `POINT_MOVEMENT_IGNORE_ANOMALIES` in
  `movement_paths.py` and its `movement.py` callers, keeping Nav Suite / Circlet of the Void identical
  (proved by their existing tests).
- Then: regenerate `docs/PAX_COVERAGE.md` keeping only my rows + counts; `## Result`; status review.

All four cards are `coded`; the rules_pax "Implementation gaps" list now holds only the
Unconventional-Measures/Wormhole group (not this ticket).

### Minister of Antiquities (lane A)

- `src/core/status_phase.py`: point `SCORE_RELIC_INSTEAD` (declared next to its reader, like
  `relics.SECRET_LIMIT_TRIM`), `draw_relic_instead` (the ONE relic draw via `relics.draw_relic`) and
  `relic_instead_of_score` (step 1: the phase's public-objective opportunity is spent by recording the
  player in `status.scored_public`; an unscored secret objective stays allowed). `score_objective(kind=
  "relic")` delegates, so `POST /status/score` needs no schema change.
- `src/core/strategy_cards/imperial.py`: the primary step takes `{"relic": true}`, mutually exclusive
  with `objective`, calls the same draw, and `options.relic_instead` tells the panel.
- `src/core/hooks/agendas_pax_2.py`: `declare_partial` gone; the owner-law registers the PERMIT.

### Minister of Policy (lane A + `movement_paths.py` untouched)

- `src/core/status_phase.py`: `ACTION_CARD_DEAL = "status:action_card_deal"`; step 3 announces itself,
  fires the internal mandatory decision, and returns with `action_card_deal_pending` when an offer
  exists; `finish_after_action_card_deal(state, registry, drawn=None)` runs the step-3 log, steps 4-5
  and the REDISTRIBUTE transition for both the normal path and the card's answer (guarded so a repeated
  answer cannot run it twice).
- `src/core/hooks/agendas_pax_2.py`: `POLICY_DEAL = status_phase.ACTION_CARD_DEAL` (one name, no drift);
  one `_choice(f"to:{pid}")` per other player over the top players + 1 cards; the handler draws the pool
  through `card_draw.draw_action_cards`, gives each other player one through `card_draw.give_action_card`
  (2 stay with the owner), then grants each player's extra draws (`POINT_STATUS_ACTION_CARDS` - 1, the
  card's "as normal") and resumes through the one public status function. The offer form is the peek
  (per-player offers view); the status log and the Activity feed carry counts, not ids.

### Search Warrant (lane A)

- `src/core/hooks/agendas_pax_3.py`: the PAX "return the excess" step keeps the returned objectives in
  the owner's hand in an active-effect queue and fires `WARRANT_TAKE` for the token holder
  (`law_tokens.holders`, never the owner), a multi-select offer of those objectives. Taking uses
  `secret_objectives.transfer`; leaving them uses `discard_unscored`.
- The card's own discard path (the one the rules text describes) is complete; The Obsidian's trim and
  The Galactic Council are separate out-of-lane windows (see open questions).

### Shared Research (lane A + `movement_paths.py`/`movement.py`)

- `src/core/hooks/agendas_pax_3.py`: `shared_for` offers the top "For" voter ANY of the frontier tokens
  in anomaly systems holding their ships (`SHARED_EXPLORE`, multi 0..N) and the answer calls the
  existing central `exploration.queue_frontiers`, so several tokens open one after another (the player
  picks the order through the existing frontier-order decision).
- Movement clause: `movement_paths._ignores_anomalies` now takes `position` and passes
  `{"base_type", "position"}` to the anomaly PERMIT; `_node_passable_intermediate`, `_target_passable`
  (state/player/base_type added), `rift_nodes` and `rift_rolls`/`rolls_at` ask per system, and the
  `movement.py` callers pass their system (`from_pos`, the rift `position`). `shared_ignore_anomalies`
  answers "waived" only for an anomaly with no frontier token, for the active player only, during
  their tactical action. Nav Suite / Circlet answer the same for any position, so their behaviour is
  unchanged (`test_reactions_tactical`, `test_relics`, `test_rulings_ac_combat_move`,
  `test_rulings_relics`, `test_rulings_map`, `test_pax_relic_immunity` all green).

### Docs

- `docs/PAX_COVERAGE.md`: only my four rows (`absol_minsantique`, `absol_minspolicy`, `absol_warrant`,
  `absol_shared`: `partial` -> `coded`) and the counts moved by exactly those four
  (`partial` 7 -> 5, `coded` 224 -> 226). A full `pax_coverage --write` also rewrites other lanes'
  stale rows (it currently renders 2 partial / 229 coded), so the full regen is left to the orchestrator.
- `docs/rules_pax/C_agendas.md`: the four gap bullets for these cards are gone.
- `tests/test_pax_literal_guard.py`: the audit table gained the new law-id reads and counts (my four
  cards only).

### QA (this session)

```
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/factions/test_flows_absol.py tests/test_status_phase.py tests/test_activity.py tests/test_tickets.py tests/test_movement.py tests/test_movement_route.py
280 passed in 22.74s

uv run pytest -q tests/test_pax_coverage.py tests/test_central_points.py tests/test_pax_literal_guard.py tests/test_pax_catalogue_guard.py tests/test_pax_windows_guard.py tests/test_ruling_coverage.py
1286 passed in 29.51s

uv run ruff check src/core/hooks/agendas_pax_2.py src/core/hooks/agendas_pax_3.py src/core/status_phase.py src/core/strategy_cards/imperial.py src/core/movement_paths.py src/core/movement.py tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/factions/test_flows_absol.py
All checks passed!

uv run mypy src/core/hooks/agendas_pax_2.py src/core/hooks/agendas_pax_3.py src/core/status_phase.py src/core/strategy_cards/imperial.py src/core/movement_paths.py src/core/movement.py tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/factions/test_flows_absol.py
mypy: No issues found
```

Nav Suite / Circlet proof run: `tests/test_reactions_tactical.py tests/test_relics.py
tests/rulings_general/test_rulings_ac_combat_move.py tests/rulings_general/test_rulings_relics.py
tests/rulings_general/test_rulings_map.py tests/test_pax_relic_immunity.py tests/test_movement.py
tests/test_movement_route.py` -> 326 passed.

Skipped: `uv run python -m src.audit.pax_coverage --write` as the committed form (rewrites other lanes'
rows); `tests/engine/` (untouched); frontend QA (no frontend change).

### Anti-vacuity

- **Minister of Policy** - `_policy_deal_ready` forced to `False`:
  `test_minister_policy_deals_the_status_phase_action_cards` FAILED at
  `tests/factions/test_flows_absol.py:1034` (`assert state["status"]["step"] == "SCORE_OBJECTIVES"`;
  got `REDISTRIBUTE`: the normal draw ran and no offer existed). Restored: green.
- **Shared Research, several tokens** - `shared_for` offered only `targets[:1]` (the old behaviour):
  `test_shared_research_queues_every_chosen_frontier_token` FAILED (the queue held one token, the
  second frontier token was never queued). Restored: green.
- **Shared Research, frontier-token exception** - `shared_ignore_anomalies` forced to `True` (the old
  blanket waiver): `test_shared_research_frontier_token_anomaly_still_affects_movement` FAILED at
  `tests/test_pax_agendas_3.py:1352` (`assert waived("p1", "102") is False`; got `True`). Restored:
  green.
- **Minister of Antiquities** (earlier this session) - permit disabled: the two antiquities flow tests
  failed (`/status/score` and `/strategy/primary-step` both 422 "You cannot draw a relic instead of
  scoring a public objective."); restored green.
- **Search Warrant** (earlier this session) - old `official._return_excess` restored: both warrant
  take-over tests failed (`assert len(held) == 2`, got 0: the cards were discarded before the holder
  could answer); restored green.

### UI for the designer

- Status scoring panel (Antiquities owner, step 1): "Draw a relic instead of scoring" action posting
  `/status/score` with `kind: "relic"`, `objective_id: ""`; the row belongs in
  `src/api/web_objectives.py` (`status.publicOptions`), API layer, not lane A.
- Imperial primary panel: "Draw a relic instead" choice from `pending_strategy.options.relic_instead`,
  submitting `{"relic": true}`.
- Minister of Policy: the offer window renders the deal form (one card choice per other player); the
  option refs should show the action-card picture/name like other card choices.
- Shared Research: the offer is a multi-select of frontier-token systems (map chips would be natural);
  the existing frontier-order decision then picks the order when 2+ tokens queue.
- Search Warrant: the take-over is a multi-select over secret objective names (ordinary offer window).

### Open questions

1. Search Warrant covers the "return the excess" discard (the rules text's own case). The same clause
   would also apply to The Obsidian's trim (`hooks/relics_passive.py`, lane C) and The Galactic Council
   (`hooks/planets_legendary.py`); both are outside lane A and are not wired to the new pause.
2. The full `pax_coverage --write` output currently disagrees with the working `docs/PAX_COVERAGE.md`
   because of other lanes' partials - regenerate once all four lanes land.
3. ⚠️ ASSUMPTION (Minister of Policy): a deck too short for players + 1 cards falls back to the
   normal one-card draw (status log entry + Activity note). The card text does not cover a
   shortage; recorded in `C_agendas.md` - confirm or amend.
4. ⚠️ ASSUMPTION (Search Warrant): with several control tokens on the card the holders are asked
   in initiative order from the speaker (first refusal to the earliest; untaken cards pass to the
   next holder). Recorded in `C_agendas.md` - confirm or amend.

### Review round (2026-12-08) - fixes on top of 24749fe1

- **1 (blocker) - repeated finish-scoring.** `status_phase.finish_scoring` refuses a current
  player already in `status.done` ("You have already finished scoring.", HTTP 422), so a repeat
  during the Minister of Policy pause cannot reveal a second objective or stack a second deal.
  The Policy flow test posts the repeat during the pause and asserts 422 + unchanged log/offers.
- **2+5 (blocker) - deal shape and the bot.** The deal is now ONE `pairs` input ("take this card,
  give it to this player"), min = max = other players: the minimal answer is the full legal
  assignment and every variant `legal_tactical.param_variants` produces is legal (`distinct` by
  construction), so an all-bot game has a candidate at the deal. New engine test
  `tests/engine/test_legal_windows.py::test_minister_of_policy_deal_has_a_legal_answer_and_does_not_stall`
  (4 players): every seat finishes scoring, the owner answers the deal through the generator, the
  phase reaches REDISTRIBUTE and the hands are 2 / 1 / 1 / 1.
- **3 - Incentive Program window.** `agendas_pax.py` offers "Draw a relic instead of scoring, and
  draw N action cards" when the top voter owns Minister of Antiquities
  (`status_phase.SCORE_RELIC_INSTEAD`), also when the objective's requirements are not met
  (absol-faq 146-149); the handler draws through the central `draw_relic_instead` and still draws
  the cards. New API flow `test_minister_antiquities_in_the_incentive_program_window`.
- **4 - API flows.** `test_search_warrant_token_holder_takes_the_returned_secret` and
  `test_shared_research_explores_any_frontier_tokens_of_anomaly_systems` drive `/agenda/*` and
  `/offers/*` end to end (agenda-phase helper `_agenda_ready` / `_votes`).
- **6 - rift rolls per system.** `movement_route.route_report` asks `movement.rolls_at` for each
  rift on the route instead of the route-less `rift_rolls`, so a gravity rift holding a frontier
  token reports `riftRolls=true` and the viewer no longer says "without rolling (Circlet...)". New
  test `tests/test_movement_route.py::test_route_rift_rolls_follow_the_anomaly_waiver_per_system`.
- **7 - short-deck fallback.** The owner gets a one-option form that the engine answers at once:
  an Activity note "cannot deal players + 1 action cards (deck too short): the normal draw
  happens", and the normal draw runs. ⚠️ ASSUMPTION in `C_agendas.md` (Minister of Policy) and in
  the open questions below.
- **8 - Search Warrant, every token holder.** `_warrant_takers` returns the holders in initiative
  order from the speaker; each holder answers in turn (alternating internal abilities A/B, because
  a hook cannot re-fire itself from its own answer) and cards not taken pass to the next holder.
  ⚠️ ASSUMPTION recorded in `C_agendas.md` (Search Warrant) and tested with two holders
  (`test_search_warrant_every_token_holder_may_take_the_returned_secret`).
- **9 - docs.** `docs/rules/R41.md` step 3 and `docs/rules/R62.md:324` describe the Minister of
  Policy pause (deal form, steps 4-5 waiting, the repeated-finish 422, the short-deck fallback)
  and the relic-instead permit (`objectives.relic_instead_of_score`).
- **10 - labels.** Shared Research options name the system through `_system_label`
  (registry data), and the deal options carry `ref=("actionCard", card)`.

#### QA (review round)

```
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/factions/test_flows_absol.py tests/test_status_phase.py tests/test_activity.py tests/test_tickets.py tests/test_movement.py tests/test_movement_route.py tests/engine/test_legal_windows.py
311 passed in 26.16s

uv run pytest -q tests/test_pax_coverage.py tests/test_central_points.py tests/test_pax_literal_guard.py tests/test_pax_catalogue_guard.py tests/test_pax_windows_guard.py tests/test_ruling_coverage.py tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/test_pax_agendas_4.py
1398 passed in 33.40s

uv run ruff check <all touched files>
All checks passed!

uv run mypy <all touched files>
Success: no issues found
```

#### Anti-vacuity (review round)

- **Policy repeat guard** - removed `current in status.done` check: the flow test failed with
  `status.done == ["p1", "p2", "p2"]`, a second public objective revealed ("raise_fleet") and TWO
  mandatory deal offers stacked in `pending_offers`. Restored: green.
- **Deal shape** - restored the old whole-pool-per-recipient form: the engine test failed (the
  bot got no legal answer at the deal). Restored: green.
- **Incentive relic** - `_relic_instead_available` forced to `False`: the incentive flow failed
  (no offer at all when the objective is not scoreable, so the relic option is what opens the
  window). Restored: green.
- **Warrant holders** - `_warrant_takers` cut to the first holder: the two-holder test failed with
  `StopIteration` waiting for p3's offer. Restored: green.
- **Rift rolls** - `route_report` reverted to the route-less `rift_rolls`: the route test failed on
  the frontier-token case (`riftRolls` was false while the rift was on the route). Restored: green.
