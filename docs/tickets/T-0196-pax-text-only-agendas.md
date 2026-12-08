---
id: T-0196
title: PAX agendas that resolve as text only - Unconventional Measures, Wormhole Reconstruction, Wormhole Research
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game the three Absol agendas that today resolve with no effect do what their cards say, each outcome
through the engine, with the decisions popping up for the right players.

## Context

- Rulings (in force, read first): `docs/rules_pax/C_agendas.md` sections `## Unconventional Measures`,
  `## Wormhole Reconstruction`, `## Wormhole Research` (incl. the [C] points: Enforced Travel Ban makes the swap
  moot; prerequisite count = one per wormhole type in the systems with your ships). Card texts:
  `assets/data/agendas/absol.json`. Absol FAQ: `docs/rules_pax/SOURCE_absol_faq.md`.
- `docs/PAX_COVERAGE.md` marks all three `text-only`; only the official hooks exist
  (`src/core/hooks/agendas_directives.py:826`, `:861-879`, `:1078`; `src/core/hooks/agendas_laws.py:341`).
- Pattern to follow: the Absol agendas already coded in `src/core/hooks/agendas_pax_1.py` .. `agendas_pax_4.py`
  (variant registration, numbers from the card text via `src/core/card_amounts.py`, offers for "may").
- Lane A of `docs/tickets/QUEUE.md`; does not touch `agenda_phase.py`, `agendas_pax.py`, `exhaust.py`.

## Steps

1. Register the PAX effects (new module `src/core/hooks/agendas_pax_5.py` or the agenda module that fits), every
   number from the card text, every "may" as an offer, every choice on the map or as chips.
2. Wormhole Reconstruction law: movement adjacency through the swap (central movement graph hook, no
   `if card ==`), the commodity gain for the token holder, the Against token placement.
3. Wormhole Research: research gate (prerequisite cap per wormhole type) through `technology` central points;
   Against destruction and token removal.
4. Unconventional Measures as its card says.
5. Tests: one API flow per card in `tests/factions/test_flows_absol.py`; unit tests in `tests/test_pax_agendas_4.py`
   (or a new `tests/test_pax_agendas_5.py`); Activity feed lines in `tests/test_activity.py` (append only).
6. `uv run python -m src.audit.pax_coverage --write`: the three rows leave `text-only`.

## Done when

- The three cards are `coded` in `docs/PAX_COVERAGE.md`; flows and units green; no `text-only` agenda left.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run ruff check src/core/hooks
uv run mypy src/core/hooks
```

## Out of scope

- `src/core/agenda_phase.py`, `src/core/hooks/agendas_pax.py`, `src/core/exhaust.py` (T-0189, T-0197), `frontend/**`.

## Result

All three cards are coded and drive the real agenda path. The Absol text lives in the new
`src/core/hooks/agendas_pax_5.py` (registered `variant=absol`); every number is read from the card
text through `src/core/card_amounts.py`, every "may" is an offer, and every mandatory decision has
a legal bot answer.

### Changed files

- `+src/core/hooks/agendas_pax_5.py` - Unconventional Measures (draws / command-token pools /
  discard / strategy-card exhaust), Wormhole Reconstruction (control token, the alpha<->beta
  movement swap, the holder's commodity, the Against token placement) and Wormhole Research
  (capped research, the top voter's gain, the Against losses and command-token returns).
- `src/core/hooks/__init__.py` - imports the new module.
- `src/core/hooks/agendas_pax_3.py` - the PAX Enforced Travel Ban no longer lifts itself for
  Wormhole Reconstruction: the PAX swap is a movement type swap, so the ban makes it moot
  (C_agendas, Wormhole Reconstruction [C]).
- `src/core/card_amounts.py` - five card-text readers (gained command tokens, commodity, per-type
  prerequisites, ships per wormhole) and the "places N [of their] control token(s)" pattern.
- `docs/PAX_COVERAGE.md` - the three rows leave `text-only`; counts `coded` 226 -> 229,
  `text-only` 3 -> 0 (this ticket's rows and counts only; the rest of the generated file is left
  for the merge-time regeneration).
- `docs/rules_pax/C_agendas.md` - the implementation-gap bullet for these three cards removed;
  the section now reads `None.`
- `tests/test_pax_agendas_4.py` - appended batch-5 unit tests (append only; one block added).
- `tests/factions/test_flows_absol.py` - appended one API flow per card (append only).
- `tests/factions/test_keleres.py` - the `start_component_invasion` call passes
  `space_cannon_defense=False` (the signature eee22b1b added; the call was left un-updated on
  this branch and broke the module's tests - no behaviour change).
- `tests/test_activity.py` - appended three Activity-feed tests (append only).
- `tests/engine/test_legal_windows.py` - appended three all-bot "no stall" tests.
- `tests/test_pax_literal_guard.py` - a `_T0196` classification block for the new module (and the
  now-unused `travel_ban_blocked` recon read removed from `_T0125`).

### QA

```
uv run pytest -q tests/test_pax_agendas_4.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
215 passed in 34.68s
uv run pytest -q tests/engine/test_legal_windows.py
27 passed in 2.72s
uv run ruff check src/core/hooks
No issues found
uv run mypy src/core/hooks
Success: no issues found in 82 source files
```

Extra regression runs (outside the ticket, same area):
`tests/test_pax_agendas_3.py tests/test_pax_coverage.py
tests/rulings_general/test_rulings_agendas_2.py tests/test_rulings_audit.py` -> 135 passed;
`tests/test_agenda_effects.py tests/test_agenda_phase.py tests/test_agenda_tally.py
tests/test_agendas_smoke.py tests/test_flows_agenda.py tests/test_reactions_agenda.py
tests/test_pax_gate_notes_relics_agendas.py` -> 201 passed.

Skipped checks: none. `frontend/**` untouched (no designer work in this ticket); no commit/push.

### Anti-vacuity

Each probe temporarily disabled the production change and was reverted before the green rerun.

1. All new registrations off (`PAX = "absol_off"` instead of `variants.ABSOL`):
   - `test_unconventional_measures_for_draws_and_gains_tokens`:
     `assert law_tokens.count(state, RECON, "p1") == 1` ->
     `AssertionError: assert 0 == 1`.
   - `test_wormhole_reconstruction_for_swaps_alpha_and_beta_during_movement`:
     `assert error is None` ->
     `AssertionError: assert 'Systems 101 and 104 are not adjacent (R4).' is None`.
   - `test_the_three_text_only_agendas_are_coded_once_registered`:
     `assert 'text-only' == 'coded'`.
   - `tests/factions/test_flows_absol.py`:
     `assert 2 == (2 + 2)` (no draw) and
     `AssertionError: No offer 'Wormhole Reconstruction' for p2: []`.
   - `tests/engine/test_legal_windows.py`: `assert []` (no bot action at the empty window) for
     the three new tests.
   - `tests/test_activity.py::test_pax_recon_commodity_reaches_the_feed`: the `ability_used`
     lookup raised `AssertionError` at tests/test_activity.py:2148.
   Green rerun: the full QA block above (215 + 27 passed).
2. `_wormhole_prereq_cap` forced to `0`:
   `test_wormhole_research_for_caps_prerequisites_per_wormhole_type` failed at
   `assert one_type and two_types` -> `assert ([])`. Reverted; green.
3. `measures_against_exhaust` forced to return early:
   `test_unconventional_measures_against_discards_and_exhausts` failed at
   `assert state.strategy_card_tg.get(1, 0) == 0` -> `assert 2 == 0`;
   `test_pax_unconventional_measures_exhausted_card_reaches_the_feed` failed at
   `assert 3 in state.exhausted_pool_strategy_cards` -> `assert 3 in []`. Reverted; green.
4. `_recon_place_step` forced to return early:
   `test_pax_recon_placed_token_names_its_system_and_owner` failed at
   `assert entry is not None` -> `assert None is not None`. Reverted; green.
5. The old Enforced Travel Ban exemption re-added:
   `test_wormhole_reconstruction_for_swaps_alpha_and_beta_during_movement` failed at
   `assert blocked == frozenset({"ALPHA", "BETA"})` -> `assert frozenset() ==
   frozenset({'ALPHA', 'BETA'})`. Reverted; green.

### UI for the designer

No new component type; all windows reuse existing forms, but four are new card windows:

- **Wormhole Research - research** (offer, one per eligible player, voting order): the standard
  research tree with the technologies over the card's prerequisite cap locked. Confirming with no
  technology declines that player's free research.
- **Wormhole Research - gain** (offer, the top "For" voter): technology chips of the non-faction
  technologies researched this way, plus a "Gain no technology" chip.
- **Wormhole Reconstruction - place a command token** (offer, the top "For" voter, one per taken
  token): system chips/`describe_system` labels for systems holding an alpha or beta wormhole;
  the system is also the map target (the option carries its position). The Activity line names
  the system and the token's owner (`victim`).
- **Unconventional Measures - strategy card** (offer, the top "For" voter): one chip per strategy
  card of the set, named by initiative. The pool form ("pools", one pick per token) and the ship
  picker of Wormhole Research "Against" reuse the existing multi/number forms.

### Open questions

- `docs/PAX_COVERAGE.md` is generated; per the brief only this ticket's three rows and the
  summary counts are in the diff. A merge-time `uv run python -m src.audit.pax_coverage --write`
  over the combined tree will pick up the other in-flight tickets' statuses too.
- The PAX Wormhole Reconstruction swap is movement-only (card text: "during movement"), so it
  does not feed the map graph / "adjacent" effects; the user decision 2026-11-28 (map-graph link
  for every adjacency effect) applies to the official namesake, whose text says the systems are
  adjacent. Flagged for the ruling owner.

### Fix round 1 (review)

Night review round, plus the user decision 2026-12-08 on Enforced Travel Ban (option B: keep the
current behaviour). Files in this round: `src/core/hooks/agendas_pax_5.py`,
`src/core/card_amounts.py`, `src/core/research_offer.py`, `src/core/hooks/agendas_directives.py`,
`docs/rules_pax/C_agendas.md`, `tests/pax_rulings_status.json`, `tests/test_pax_agendas_4.py`,
`tests/test_rulings_audit.py`, `tests/test_pax_literal_guard.py`, `tests/factions/test_flows_absol.py`.
`tests/test_activity.py` is untouched.

1. **Wormhole Research prerequisite cap: enforced in the ONE central research gate.** The cap was
   only in the UI tree (`research_input(allowed=...)`); the answer path called
   `research_offer.resolve` with a bare ctx, so the check at `research_offer.py:236-238` never ran
   (reproduced: cap 1 accepted `{"research": {"tech": "da"}}`, 2 WARFARE prerequisites).
   `resolve` now takes `allowed` as an explicit argument (`None` keeps the ctx value, so
   `begin(..., allowed=...)` and `register_decision` are unchanged) and it is the only place the
   list is checked. The PAX card passes `_wh_techs` (its per-wormhole-type cap); the official
   namesake passes `_wr_allowed` (its own pool - the base text has no cap; the hole there was the
   same bare-ctx call at `agendas_directives.py:866`). Tests: `test_wormhole_research_over_cap_answer_is_rejected`
   (PAX, `ValueError` -> 422) and `test_wormhole_research_odpowiedz_tylko_s_dozwolonych_technologii`
   (official, the central message).
2. **Rulings citations and statuses.** The ten PAX points the ticket implements are no longer
   `todo "no test yet"`: the batch-5 tests carry `@pax_ruling` for `unconventional-measures/1-2`,
   `wormhole-reconstruction/1-2` and `wormhole-research/1,5,6`, and
   `tests/pax_rulings_status.json` records them as `covered-by-flow` naming the test
   (`wormhole-research/2-4` stay `todo` - no test yet). `tests/test_pax_ruling_coverage.py` is
   green.
3. **User decision 2026-12-08 (Enforced Travel Ban, option B: keep the behaviour).** The Wormhole
   Reconstruction point in `docs/rules_pax/C_agendas.md` is now `[U]` with `user 2026-12-08` in its
   `src` (same position, so IDs do not move), the Enforced Travel Ban point at the same file says
   the PAX swap is the exception (`user 2026-12-08`), and
   `C_agendas/wormhole-reconstruction/2` is cited by
   `test_wormhole_reconstruction_for_swaps_alpha_and_beta_during_movement`. The ETB behaviour is
   unchanged (with the law For the swap is off).
4. **Wormhole Reconstruction: an illegal `system` answer raises.** `_recon_place_step` no longer
   falls through to `_recon_advance` on a bad answer; it raises `ValueError` like the gain step.
   The offer form (a `choice` over `_recon_targets`) rejects a wrong answer one step earlier, so
   `test_wormhole_reconstruction_refuses_a_system_outside_the_card` drives the hook with an offer
   `ctx` and pins the hook's own guard (a forged answer must not advance the chain unplaced).
5. **The swap no longer overrides Nexus Sovereignty in the Wormhole Nexus.** The nexus hooks answer
   `POINT_MOVEMENT_WORMHOLES_BLOCKED` only with `position` / `neighbor` in the ctx, and the swap
   lives on `POINT_MOVEMENT_ALPHA_BETA_ADJACENT`, a global PERMIT that
   `movement_paths._neighbors_for_move` asks **without ctx**. A per-position rewrite on
   `POINT_MOVEMENT_EXTRA_ADJACENT` was tried and rejected: that point is read by
   `action_adjacency` for **every** player, which would widen the swap beyond "during movement"
   (Space Cannon reach, retreats, neighbours). The swap stays a movement-only permit, and a second
   hook (`recon_swap_cut`, `POINT_ADJACENCY_CUT_FOR_PLAYER`, movement-only reader) removes exactly
   the cross-type edges that permit adds and the pair refuses: it cuts nothing that the map graph
   or another effect (Lost Star Chart, Spatial Conduit Cylinder, Quantum Entanglement) already
   connects. Test: `test_wormhole_reconstruction_swap_keeps_nexus_sovereignty` (both laws For: a
   ship in the nexus gets no beta neighbour; without the nexus law the swap still carries it).
   - Follow-up, **out of scope and not changed**: `movement_paths.py:226` still adds the Lost Star
     Chart overlay pair-blind, so Nexus Sovereignty is not honoured for that card either; and the
     frontend marker (`WormholeBlockedLayer`) is not extended to the PAX swap.
6. Nits: `_ALPHA_BETA` is built from the central `movement_paths.WORMHOLE_TYPES` instead of
   re-declaring the two types; the "1 command token" of the "Against" clause is read from the card
   text through the new `card_amounts.law_returned_command_tokens` and used by both the form
   (`_wh_sheet_inputs`) and `wh_against_token`.
7. Test hygiene: the API flow docstring now says alpha/beta (the tiles are 39/40, not delta);
   `assert agendas_pax_5.recon_commodity` (always truthy) and the tautological
   `assert ...command_tokens or ...command_tokens` are gone - the latter replaced by a real check
   that every placed token sits in an alpha/beta system.
8. `tests/factions/test_keleres.py` is named under "Changed files" above
   (`space_cannon_defense=False`, needed after eee22b1b).

QA (targeted only; no full suite):

```
uv run pytest -q tests/test_pax_agendas_4.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py tests/test_pax_ruling_coverage.py
223 passed in 35.96s
uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_legal_choices.py tests/factions/test_deepwrought.py tests/factions/test_empyrean.py tests/factions/test_rulings_jolnar.py tests/factions/test_rulings_nekro.py tests/test_pax_agendas_1.py
263 passed in 168.54s
uv run pytest -q tests/test_pax_agendas_3.py tests/test_pax_coverage.py tests/rulings_general/test_rulings_agendas_2.py tests/test_rulings_audit.py
136 passed in 15.16s
uv run pytest -q tests/test_agenda_effects.py tests/test_agenda_phase.py tests/test_agenda_tally.py tests/test_agendas_smoke.py tests/test_flows_agenda.py tests/test_reactions_agenda.py tests/test_pax_gate_notes_relics_agendas.py
201 passed in 15.54s
uv run ruff check src/core/hooks src/core/card_amounts.py src/core/research_offer.py tests/test_pax_agendas_4.py tests/test_pax_literal_guard.py tests/test_rulings_audit.py
All checks passed!
uv run mypy src/core/hooks src/core/card_amounts.py src/core/research_offer.py
Success: no issues found in 84 source files
```

The engine runs above include the official and PAX research windows (`test_legal_choices`,
`test_legal_windows`), and `test_rulings_audit` holds the new official-card answer test. Skipped
checks: none.

#### Anti-vacuity (fix round)

Each probe reverted only the production change named; the fix was restored before the green run.

1. PAX cap: `allowed=_wh_techs(...)` dropped from `_wh_research_step` ->
   `test_wormhole_research_over_cap_answer_is_rejected` failed at tests/test_pax_agendas_4.py:1861
   (`Failed: DID NOT RAISE ValueError`); restored -> passed.
2. Placement guard: the old `if position in _recon_targets(...)` branch restored ->
   `test_wormhole_reconstruction_refuses_a_system_outside_the_card` failed at
   tests/test_pax_agendas_4.py:1894 (`Failed: DID NOT RAISE ValueError`); restored -> passed.
3. Nexus cut: `recon_swap_cut` forced to return an empty set ->
   `test_wormhole_reconstruction_swap_keeps_nexus_sovereignty` failed at
   tests/test_pax_agendas_4.py:1920 (`AssertionError: assert '104' not in {'104'}`); restored ->
   passed.
4. Official card gate: `allowed=_wr_allowed(...)` dropped from `_wr_research` ->
   `test_wormhole_research_odpowiedz_tylko_s_dozwolonych_technologii` failed at
   tests/test_rulings_audit.py:149 (`Regex pattern did not match. Expected regex: 'cannot be
   researched with this component'. Actual message: 'This technology is not in your technology
   deck.'`); restored -> passed.
5. Green rerun after all four probes: `tests/test_pax_agendas_4.py tests/test_rulings_audit.py`
   -> 80 passed; the full QA block above -> 223 passed.
