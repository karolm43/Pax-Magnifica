---
id: T-0552
title: PAX legendary planets Prism (tech swap) and Tarrock (agenda prediction)
status: done
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

In a PAX game: Prism's controller may, at the end of their turn, exhaust it and purge one of their non-faction,
non-unit-upgrade technologies to gain any other such technology with the same number of prerequisites (any colour,
prerequisites ignored), chosen in the Technology overlay. Tarrock's controller gets an offer right after an agenda is
revealed to exhaust it and publicly predict an outcome; if that outcome resolves, they draw 1 secret objective.

## Context

- Rules: `docs/rules/R60.md` entries for Prism and Tarrock (T-0549, incl. user decisions); texts
  `assets/planets/prism.json:27-28`, `assets/planets/tarrock.json:28-29`.
- Planets exist only in the PAX registry after T-0550.
- Pattern + guards as T-0551: `src/core/hooks/planets_legendary.py` (`_register_timed` `:88-149`, Avernus effect
  inputs `:827-850`), `tests/factions/test_flow_coverage.py:106-123`, `tests/test_activity.py`.
- Agenda reveal windows: `src/core/agenda_phase.py` and the after-reveal protective pause (T-0307 pattern,
  `src/core/reaction_pause.py`); outcome resolution in `agenda_phase.py`. Secret objective draw and technology
  gain / purge: use the central `core` functions (RULES 43.1a), no local mutation.
- UI: technologies are chosen only in `TechnologyOverlay`; an agenda outcome is chosen with the same outcome chips the
  voting window uses (reuse, do not rebuild).

## Steps

1. `src/core/hooks/planets_legendary.py` - Prism end-of-turn offer (inputs: purged tech, gained tech; legality per
   R60) and Tarrock after-reveal offer (input: outcome); prediction stored on the agenda state, checked at
   resolution, cleared after.
2. `src/core/activity.py` + `describeActivity.tsx` - Prism swap line; Tarrock prediction line (public) and result
   line.
3. Frontend: Prism picks in `TechnologyOverlay` (purge then gain), Tarrock outcome chips in its offer window - only if
   the generic offer UI cannot already do it.
4. `tests/test_legendary_planets.py` - Prism: same prerequisite count only, faction / unit upgrade refused, owned tech
   refused, prerequisites ignored; Tarrock: correct -> 1 secret objective, wrong -> none, agenda discarded -> none.
5. `tests/factions/test_flows_planets.py` - `@covers("planets:prism")`, `@covers("planets:tarrock")` scenarios.
6. `tests/test_activity.py` - the new lines.

## Done when

- Both abilities work in PAX through the API and the UI; tests green; coverage guards green; ruff + mypy + tsc clean.

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_agenda_phase.py
uv run ruff check src/core/hooks/planets_legendary.py src/core/activity.py
uv run mypy src/core/hooks/planets_legendary.py src/core/activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/technology
```

## Out of scope

- Silence, Echo, Domna (T-0551); lore (T-0553); bot use.

## Result

Implemented both abilities end to end (PAX only, `variant="uncharted_space"`, following T-0551):

- **Prism — Mystic Library** (`src/core/hooks/planets_legendary.py`): end-of-turn offer via the
  Radical Advancement dependent-field pattern — `purged` choice, then `gained_<purged>` shown
  only for that pick. Legal pairs come from `technology.tech_pool`: non-faction, non-unit-upgrade
  on both sides, not owned, not superseded, same printed prerequisite count, any colour;
  prerequisites are not checked (`technology.grant_technology` after `technology.purge_technology`).
  Valefar Assimilator tokens/copies are skipped on the purge side (Radical precedent). No legal
  pair -> no offer (R60 60.2). Frontend needed no change: both fields carry `ref=("tech", id)`,
  so the generic offer UI picks them in `TechnologyOverlay` (`TechPickField`).
- **Tarrock — Council Black Site**: offer on `AGENDA_REVEALED/AFTER` (custom hook — the speaker
  is the subject, so `_register_timed` does not fit) with one `outcome` choice over
  `agenda.outcomes` (For/Against or the electable candidate; manual/unresolvable agendas offer
  nothing). Accepting exhausts the card and stores the prediction in
  `AgendaPhaseState.tarrock_predictions` (`src/core/game_state.py`, default `{}` so old saves
  load; one prediction per player, in practice the single Tarrock controller). `agenda_phase._resolve`
  checks it against the resolved outcome (exact outcome string, also for elect-type agendas):
  a match draws 1 secret objective via central `secret_objectives.draw`; the prediction is
  cleared at resolution, on discard (`_clear_round_of_voting`) and on void (Deadly Plot) — a
  discarded agenda draws nothing and the card stays exhausted. Mid-agenda save/load round-trips
  the prediction (tested).
- **Activity** (`src/core/activity.py`, `describeActivity.tsx`): `legendary_ability` fact for
  Prism (`detail="<purged>|<gained>"`) and Tarrock (predicted outcome, public "aloud"), plus a
  `tarrock_result` fact at resolution (delta 1 = correct/drew, 0 = wrong) with headline and
  fact lines in the feed.
- **Compliance sweep**: the temporary `prism`/`tarrock` broken-row exemption in
  `tests/test_compliance_sweep.py` is removed; the PAX sweep now asserts zero broken rows.

Changed files: `src/core/hooks/planets_legendary.py`, `src/core/agenda_phase.py`,
`src/core/game_state.py` (the `AgendaPhaseState` home of the prediction field — ticket step 1's
"stored on the agenda state"), `src/core/activity.py`,
`frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` (+ `.legendaries.test.tsx`),
`tests/test_legendary_planets.py`, `tests/factions/test_flows_planets.py` (`@covers("pax:planets:prism")`,
`@covers("pax:planets:tarrock")`), `tests/test_activity.py`, `tests/test_compliance_sweep.py`, this ticket.

### Anti-vacuity

- Prism: commented out `technology.grant_technology(...)` in `_prism` ->
  `test_prism_purges_one_technology_and_gains_same_prerequisite_count` FAILED
  (`assert [] == ['sr']`, tests/test_legendary_planets.py:762). Restored -> green.
- Tarrock: forced the payout loop to skip every prediction in `agenda_phase._resolve` ->
  `test_tarrock_correct_prediction_draws_a_secret_objective` FAILED
  (`assert [] == ['sec_a']`). Restored -> green.
- Activity: dropped the `_tarrock_result_facts` extend in `activity.py` ->
  `test_tarrock_result_correct_and_wrong` FAILED (`assert None is not None`). Restored -> green.

### QA

- `uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py
  tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_agenda_phase.py
  tests/test_compliance_sweep.py` -> **306 passed**.
- `uv run ruff check` on all touched Python files -> clean.
  `uv run mypy src/core/hooks/planets_legendary.py src/core/activity.py src/core/agenda_phase.py
  src/core/game_state.py` -> clean. (One pre-existing mypy error at
  `tests/test_legendary_planets.py:706` in T-0551's Domna test is outside the ticket's mypy files.)
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx vitest --run
  src/domains/game-shell/components/ActivityPanel src/domains/technology` -> 170 passed;
  `npx eslint` on the two changed frontend files clean.
- Full suite not run (per instructions).

### Open questions / assumptions

- Bot use remains out of scope; the bot answers offers through the generic form path.

### Attempt 2

Reviewer CHANGES_REQUESTED on the attempt-1 hand-limit assumption (auto-return of the drawn
card). Settled by the rulings (`R_objective_cards.md:48` — over the limit the player MUST CHOOSE
an unscored secret objective to return; `:59` — all scored, the drawn one goes back), so the
auto-return is gone:

- **Payout** (`src/core/agenda_phase.py`): a correct Tarrock prediction now draws with
  `secret_objectives.draw_to_hand`; when `secret_objectives.excess(...) > 0` it schedules the
  marker effect `agenda_phase.TARROCK_RETURN_KEY` (`agendas:tarrock:return`, scope PHASE) —
  the Search Warrant pattern (`hooks/agendas_directives._draw_revealed`). No helper rename was
  needed: the shared helpers are reused as-is (`_return_inputs` / `_return_excess`, the same
  `noqa: SLF001` cross-module use as in `agendas_pax.py`).
- **Return offer** (`src/core/hooks/planets_legendary.py`): mandatory `decide` hook on
  `AGENDA_OUTCOME_RESOLVED/AFTER` for that effect source (variant `uncharted_space`) — the
  payout runs before the AFTER pass, so the offer opens in the resolution commit. The player
  picks any unscored secret objective in hand (a hand secret or the drawn one); the chosen
  card returns to the deck, shuffled (`secret_objectives.discard_unscored`), and the marker is
  removed. With a single legal answer (all secrets scored) the engine applies it at once, per
  the one-answer rule in `triggers._decide`.
- **Activity**: unchanged facts, now truthful — `tarrock_result` (delta 1) still announces the
  draw, which really happened (`draw_to_hand`); the return is its own feed entry through the
  existing hand-secret facts (tested: hand −1 on the return commit).

Tests added (`tests/test_legendary_planets.py`): at-limit payout opens the mandatory return
offer with all hand secrets as options; returning a hand secret keeps the drawn one; returning
the drawn secret works; all-scored case returns the drawn one (single legal answer, applied
immediately, marker gone); elect-type agenda (`disarmament`, prediction = planet candidate id)
pays on match and draws nothing on mismatch. `tests/test_activity.py`: the return commit is its
own `hand`/`secret_objectives` −1 entry.

Anti-vacuity: disabled the marker scheduling in `_resolve` (`excess(...) < 0`) ->
`test_tarrock_at_the_limit_must_return_a_secret_objective` FAILED (`AssertionError: []` — no
return offer at tests/test_legendary_planets.py:953). Restored -> green.

QA (attempt 2): `uv run pytest -q tests/test_legendary_planets.py
tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py tests/test_activity.py
tests/test_agenda_phase.py tests/test_compliance_sweep.py` -> **311 passed**;
`tests/rulings_general/test_rulings_agendas.py` + `tests/test_agenda_effects.py` (the warrant /
archived-secret return regression; there is no `tests/test_agendas_directives.py`) -> warrant/
secret subset **11 passed**; ruff clean and mypy clean on `agenda_phase.py` +
`planets_legendary.py`; frontend `npx vitest --run src/domains/game-shell/components/ActivityPanel
src/domains/technology` -> **170 passed**. `npx tsc --noEmit -p tsconfig.app.json` currently
fails with 3 errors in `frontend/src/domains/setup/useSetupStore.ts` — the parallel Milty
builder's in-progress file, untouched here (no frontend file changed in attempt 2); re-run tsc
once that lands.
