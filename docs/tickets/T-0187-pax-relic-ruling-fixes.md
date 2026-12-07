---
id: T-0187
title: PAX relics follow the new rulings - Prophet's Tears, Thalnos, Quantumcore, Luxarch, Obsidian
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Five PAX relics behave as their rulings say: The Prophet's Tears ACTION is real research, The Crown of Thalnos
counts only ships' capacity, Quantumcore moves the Plenary Orbital only to a legal planet, a placed Luxarch
Treatise leaves the play area, and losing The Obsidian trims an over-limit unscored secret objective.

## Context

- Rulings (in force): `docs/rules_pax/C_relics.md` — The Prophet's Tears `[C]` ACTION, The Crown of Thalnos `[C]`
  capacity (ships only, no space dock), Quantumcore `[U]` Plenary move (DEPLOY conditions), Luxarch Treatise
  `[U]` out of the play area, The Obsidian `[U]` over-limit discard (scored never discarded, no VP lost).
  `docs/rules/R59.md` §59.10 corrected in T-0185.
- Contradicting code (T-0185 report): Prophet's Tears `src/core/hooks/relics_actions.py:846`, `:868-873`
  (direct grant, no prerequisites); Thalnos `src/core/hooks/relics_pax_b.py:535-543` (whole capacity report);
  Quantumcore `relics_pax_b.py:796-809`, `:851-873` (any planet; conditions only in `_orbital_planets`
  `:969-1009` — reuse it); Luxarch `relics_pax_b.py:650-666`, Neuraloop offer `relics_events.py:186-189`;
  Obsidian no trim in `relics_events.py:219-240`, `firmament_pax.py:458`, `relics.py:246-259`.
- Research must go through the central technology point (`core/technology.py`).
- **Precondition:** the five pending PAX tickets are committed and T-0186 is `review` or `done` (shared files).

## Steps

1. Prophet's Tears ACTION → two normal researches through the central point, prerequisites checked. Per the
   Absol FAQ (`docs/rules_pax/SOURCE_absol_faq.md` "The Prophet's Tears") the card is purged **before** the
   research, so its own ignore-prerequisite/draw clause does **not** apply to these two.
1a. Luxarch Treatise activation of a system with own token: the tactic-pool token goes to reinforcements, not
   into the system (Absol FAQ "Luxarch Treatise", rule 5.2a) - check and fix if the code places it.
2. Thalnos → dice limit from ships only.
3. Quantumcore → Plenary destination filtered by the DEPLOY conditions; the card re-attaches.
4. Luxarch → placing it moves it out of `player.relics` (not offered to Neuraloop or relic effects) until purged.
5. Obsidian → one trim in the central relic-loss path: over the limit ⇒ discard 1 unscored secret (player
   choice window if several); all scored ⇒ nothing.
6. Tests per step (`tests/test_pax_relics_b.py`, `tests/test_pax_relics_*.py` as fits) + flow scenarios where a
   player decision appears; Activity feed lines.

## Done when

- Each of the five behaviours is covered by a test through the API or the central core function.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_activity.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
uv run ruff check src/core
uv run mypy src/core/hooks/relics_actions.py src/core/hooks/relics_pax_b.py src/core/hooks/relics_events.py src/core/relics.py
```

## Out of scope

- T-0186 items, `frontend/**`, `docs/rules_pax/**`.

## Result

Changed files:
- `src/core/hooks/relics_actions.py` - Prophet's Tears ACTION: input list is now "researchable now" (`technology.plan_with_skips`), the effect validates both researches on a clone with the card purged first (Absol FAQ) and applies them through `technology.apply_research` (normal research: prerequisites, `TECHNOLOGY_RESEARCH` triggers). The card's own skip is never offered.
- `src/core/technology.py` - `apply_research(..., force=...)`: the Tears ACTION forces its two researches past a replacing faction ability (Propagation, C_relics [C]); every other caller unchanged.
- `src/core/hooks/relics_pax_b.py` - Thalnos dice = `capacity.ship_capacity` (ships only); Quantumcore structure list includes space docks, the Plenary moves only to `_orbital_planets` (the DEPLOY conditions) and its card stays with the unit; Luxarch placement calls `relics.place_out_of_play` and the end-of-action purge finds the placed card.
- `src/core/capacity.py` - new `ship_capacity` reader (capacityValue of the player's ships in the system; a space dock adds nothing).
- `src/core/relics.py` - `place_out_of_play`, `purge_relic` handles a placed card, `SECRET_LIMIT_TRIM` + `_trim_secret_objectives` in `_remove` (one trim in the central loss path; a real choice between several unscored objectives is a mandatory offer).
- `src/core/game_state.py` - `PlayerState.placed_relics` (cards next to the board). This file carries an unrelated in-flight hunk from a parallel session (ObjectivesState docstring) - do not stage it with this ticket.
- `src/core/hooks/relics_passive.py` - Obsidian trim hook (mandatory offer, discard via `secret_objectives.discard_unscored`, `ability_notes` feed entry) registered for both the official and the Absol version.
- `docs/rules/R59.md` - §59.2/59.5/59.9/59.10 entries for the five fixes.
- `tests/test_pax_relics_a.py` - Tears: offered-only-researchable, two normal researches, no card drawn, locked tech rejected, Nekro cannot replace them.
- `tests/test_pax_relics_b.py` - Thalnos ships-only (space dock and Plenary), Quantumcore Plenary DEPLOY filter + home-planet exclusion + card re-attach, Luxarch out of play + not offered to Neuraloop + purge at action end + token to reinforcements, Obsidian trim (choice) and all-scored case.
- `tests/factions/test_flows_absol.py` - API scenarios for Tears `POST /relic/play`, Luxarch placement/purge, Obsidian Neuraloop trim offer, Quantumcore Plenary move, Thalnos offer maximum; each checks the Activity feed.
- `tests/test_pax_literal_guard.py` - classified the new `prophetstears` literal in `_tears_plans` (the guard's documented workflow).

QA (this session):
- `uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_relics_b.py tests/test_pax_relic_immunity.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py` -> 243 passed.
- `uv run pytest -q tests/factions/test_flows_absol.py tests/test_pax_gate_notes_relics_agendas.py tests/test_pax_literal_guard.py tests/test_central_points.py` -> folded into the 294-passed run; all passed.
- `uv run pytest -q -n auto --ignore=tests/engine` -> 8810 passed, 112 skipped.
- `uv run ruff check src tests` -> clean.
- `uv run mypy src tests` (791 files) -> clean.
- Ticket QA commands rerun: `ruff check src/core` clean; `mypy` on the four named files clean.

Skipped: `tests/engine/**` (slow bot/parity suite; not in the ticket QA and no engine file changed).

Open questions: none. Note the ticket's QA path for flow coverage was corrected to `tests/factions/test_flow_coverage.py` (the bare path does not exist).

### Review fixes

1. Quantumcore destroy clause: `_return_choices` now uses the same `_movable_structures()` helper as the move source, so the owner may destroy its own Plenary Orbital (any structure, C_relics "The Quantumcore"); destroying it purges the relic through the existing UNIT_DESTROYED link. New API scenario `test_quantumcore_destroys_the_plenary_to_return_committed_units`.
2. Tears form: the input is now ONE `choice` of legal PAIRS (`_tears_pairs`, combinations filtered through the same evolving-clone planning as `_tears_plans`), so a pick can never 422. `test_prophets_tears_offers_only_pairs_that_resolve` (p1 controls Tiamat with one ready CYBERNETIC specialty) plays every offered pair through `POST`-equivalent `relic_cards.play_relic`.
3. `_tears_skips` deleted; both the form and the effect read `technology.skip_choices` (planet specialties, AIDA, Omar's returned infantry; the card's own relic skip is gone).
4. Forced research (`apply_research(force=True)`) by a player whose research is normally replaced does not fire `TECHNOLOGY_RESEARCH`/AFTER and leaves no `last_research` trace (`F_nekro.md` 40); the "when" clause still fires (`F_nekro.md` 38). Generic, read through `research_replaced` - no faction check. Test asserts Nekro gains both technologies and `last_research == []`; R59 §59.9 cites the ruling.
5. `capacity._ship_capacity_total` is now the one reader for `capacity_report().general` and `ship_capacity` (same skips: Eidolon Maximum in the fleet pool, Miniaturization lost zone; `ships_only` drops docks/structures); docstrings corrected.
6. Luxarch placement: web-data serialises `placedRelics` (`src/api/web_players.py`), and the Activity feed emits `relic`/`placed` instead of `relic`/`lost` (`src/core/activity.py`, `describeActivity.tsx` text + vitest). The visible marker next to the board stays a later phase-5 UI ticket (not built here).
7. Docstrings in `relics.py` and `relics_passive.py` corrected: a single unscored objective still opens a mandatory one-option offer (`always=True`), covered by `test_obsidian_one_unscored_opens_a_one_option_offer`.
8. The trim is generic: `_remove` compares `secret_objectives.secret_limit` before and after the loss and trims only when the limit dropped; no card id is named (`SECRET_LIMIT_TRIM`). `test_losing_an_unrelated_relic_does_not_trim_secrets` proves another relic loss never opens it.

Leftovers from re-verification:

a. `_tears_pairs` now tries BOTH orders of every unordered pair and offers it in the order that resolves; the "shared exhausted planet cannot be rescued by reversing" premise was false (the first technology can satisfy the second's prerequisite). On the Tiamat setup `td+pi` and `td+gls` are offered and resolve; `test_prophets_tears_offers_only_pairs_that_resolve` asserts both and still plays every offered pair.
b. The purge of a placed card is visible: `activity._facts` diffs `old.placed_relics` and emits `relic`/`purged`; `describeActivity` says "purged relic"; `tests/test_activity.py` + the ActivityPanel vitest + the Luxarch flow assert the fact.
c. The form's option value follows the repo's string-with-separator convention (`"td+pi"`); the effect accepts both that string and a two-item list (`_tears_chosen`). `test_prophets_tears_effect_accepts_both_pair_shapes` drives both through the effect.
d. Generic helpers renamed: `obsidian_trim` → `secret_trim`, `obsidian_trim_inputs` → `secret_trim_inputs`, `_obsidian_trim_condition` → `_secret_trim_condition`. The `covers` key `relics:obsidian` and the hook label stay stable (component identity read by the coverage guard and R59); no save or test read the Python function names. `docs/rules/R59.md` and the earlier Result mention now say `SECRET_LIMIT_TRIM` / `relics_passive.secret_trim`.

Review-fix files: `src/core/hooks/relics_actions.py`, `src/core/hooks/relics_pax_b.py`, `src/core/hooks/relics_passive.py`, `src/core/relics.py`, `src/core/technology.py`, `src/core/capacity.py`, `src/core/activity.py`, `src/api/web_players.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.relics.test.tsx`, `docs/rules/R59.md`, `tests/test_pax_relics_a.py`, `tests/test_pax_relics_b.py`, `tests/factions/test_flows_absol.py`, `tests/test_activity.py`, `tests/test_web_data.py`, `tests/test_pax_literal_guard.py`.

Review-fix QA (this session):
- `uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_relics_b.py tests/test_pax_relic_immunity.py tests/test_activity.py tests/factions/test_flows_absol.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py tests/test_pax_literal_guard.py tests/test_web_data.py tests/test_capacity.py` -> 339 passed.
- `uv run pytest -q -n auto --ignore=tests/engine` -> 8818 passed, 112 skipped.
- `uv run ruff check src tests` clean; `uv run mypy src tests` (791 files) clean.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint describeActivity.tsx describeActivity.relics.test.tsx` clean; `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> 22 files / 64 tests passed.
- Skipped: `tests/engine/**` (unchanged, slow).
