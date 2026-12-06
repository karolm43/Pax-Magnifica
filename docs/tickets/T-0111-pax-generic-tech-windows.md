---
id: T-0111
title: Code 9 PAX generic technologies (exhaust, ACTION and new trigger windows)
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game these Black Spectrum technologies work by their PAX text, each exhaust / ACTION ability popping up
for the player and the bot at the right moment, while an official game is unchanged: Scanlink Drone Network,
Psychoarchaeology, Predictive Intelligence, Dacxive Animators, Sling Relay, Integrated Economy, Fleet Logistics,
X-89 Bacterial Weapon, Hyper Metabolism.

## Context

- Cards: bsp_sdn, bsp_pa, bsp_pi, bsp_dxa, bsp_sr, bsp_ie, bsp_fl, bsp_x89c4, bsp_hm. Text:
  `assets/data/technologies/black_spectrum.json` vs `pok.json`.
- Same baseline and registration API as T-0110 (read its `## Context`): `inherit_official` is empty, register per
  card with `variant=`, add `tech_effects.register_contexts(..., variant="black_spectrum")`, reuse official clauses.
- Rulings report (2026-12-05), official code to reuse: sdn `technologies_actions.py:238,268`, `exploration.py:875`
  (+ extra explore draw with 2+ structures); pa `technologies_actions.py:159,174`, `technologies_passive.py:81`
  (2nd clause = ready 1 technology instead of 1 TG); pi `technologies_actions.py:549,580`, `agenda_phase.py:420`
  (votes = structures, exhaust up front, ready on win); dxa `technologies_choices.py:52` (+ infantry-destroyed
  trigger, once per planet per action); sr `technologies_actions.py:96,105,129` (+ adjacent placement at doubled
  cost); ie `technologies_actions.py:396`, `:96` (rewritten: structures → adjacent placement, ACTION copies
  PRODUCTION); fl `technologies.py:98` (+ ACTION: move a token-less ship for half cost); x89c4
  `technologies_combat.py:425,439,455` (rewritten: destroy all, half saved); hm `technologies.py:132` (rewritten:
  end-of-turn token; ready costs 2 influence).
- Rulings that stop describing the PAX card (write a PAX note in the R entry, test the PAX side):
  `psychoarchaeology/1-2`, `x89-bacterial-weapon-omega-omega/1-7`, `hyper-metabolism/1`.
- Rules: `docs/rules/R67.md` §67.8; `R55.md`, `R57.md`; rulings `docs/rules_tirules/C_technology.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling of the official card,
  record each choice in `## Decisions for review` (open ones from the rulings report: sdn deck of the extra card;
  dxa bombardment counts?; hm who pays and when; x89 which units survive "half, rounded up"; ie structure count,
  placement limits, which PRODUCTION is copied, Sarween; fl anomalies/capacity/rounding on the half-cost move;
  sr doubled-cost rounding; pi/pa structure scope). A card with no reasonable analogue: leave it `text-only`,
  explain it in `## Result`, finish the rest — do not block the whole batch.
- Kit `tests/pax_kit.py`; Activity entry for every visible effect (`tests/test_activity.py`).

## Steps

1. `src/core/hooks/technologies*.py`, `exploration.py` / `agenda_phase.py` only where a PAX hook point is missing —
   PAX registrations.
2. `src/core/tech_effects.py` — PAX contexts.
3. `tests/test_pax_tech_generic_b.py` (new) — one `PaxCardCase` per card.
4. R notes for the three rulings above; guard tables.

## Done when

- The coded cards show `coded` after `uv run python -m src.audit.pax_coverage --write`; each has a `PaxCardCase`.
- Official tests unchanged and green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/rulings_general/test_rulings_technology.py tests/test_technologies_actions.py tests/test_technologies_general.py tests/test_technologies_combat.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0110: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- T-0110 cards, Self-Assembly (T-0112), unit upgrades (T-0113), faction techs, objectives, frontend.

## Decisions for review

Gap policy applied: the text is silent in places, so the closest official ruling decides. Each
choice below is implemented and tested on the PAX side.

- **sdn extra card.** Drawn from the SAME deck as the first card of that planet (the PAX text
  names no deck; Distant Suns draws from the same deck). The PERMIT is
  `exploration.extra_draw` and a PERSISTENT hook at the same point exhausts the card before the
  draw, so a game with the card exhausted cannot pay; 2+ structures is read from `UnitDef.is_structure`
  on that planet.
- **dxa destroyed trigger.** "Your infantry on a planet is destroyed" is ANY destruction of your
  infantry on a planet (bombardment, ground combat, card effects), not only combat; mech losses do
  not count (the text says infantry). Once per planet per action is keyed by the planet plus the
  player's action counter, and the win clause shares the same limit.
- **hm ready cost.** The 2 influence is paid by the card's owner, only during the action phase;
  the status-phase bulk ready stays free. Bio-Stims is the only same-owner ready effect in core and
  it offers the payment; the payment form accepts trade goods as influence, like every other
  influence cost in this repo (`payment`).
- **x89 clause 1.** "Ground forces" = infantry and mech. The engine has no "destroyed by" field on
  `UNIT_DESTROYED`, so the trigger is: the owner is the active player, the planet is in the active
  system, and the tactical action is running. A destruction caused by a third party during the
  active player's action would therefore also qualify (the closest reading available).
- **x89 clause 2.** Not automated (partial): the engine applies destruction directly
  (`unit_ops.remove_units` / hit assignment) and has no "would be destroyed" replacement step for
  ground forces.
- **ie.** The ACTION is coded (exhaust + 1 strategy token -> `start_standalone_production`, token
  refunded in the home system; Sarween applies because it is a regular PRODUCTION use, R55 §55.4).
  Clause 1 ("for every 2 structures place 1 produced unit in an adjacent system") needs a per-unit
  placement field in the production window; the frontend is out of scope, so the card stays
  `partial`.
- **fl.** Half the printed cost, rounded up (destroyer 1 -> 1, cruiser 2 -> 1). Only adjacency and
  "a system that contains your ships" are checked; anomalies are not special (the text names none)
  and capacity/fleet checks happen through the standard windows after `direct_move.apply_moves`.
- **sr.** "Doubled cost" is applied to the printed total with `ProductionGrant.cost_multiplier`
  and paid normally. Adjacent = `board_graph.neighbors_for_player` (geometry + wormholes + player
  adjacency); the target must contain your units or a planet you control. Production rules of the
  target system still apply (blockade etc.).
- **pi.** Structures on the whole game board count (space and planets), read from
  `UnitDef.is_structure`; no structure = no offer. The card is exhausted when the votes are cast and
  readied when the voted outcome resolves; a losing outcome leaves it exhausted.
- **pa.** The planet is exhausted as a cost, so it must be ready. "Matching color" is the planet's
  specialty colour; the prerequisite limit compares the technology's prerequisites of that colour
  with the total matching specialties on controlled planets (Tiamat's two count twice). The official
  TG clause is gone for the PAX card (note added to R55/R57).
- **x89/hm/pa rulings.** `x89-bacterial-weapon-omega-omega/1-7` and `hyper-metabolism/1` describe the
  official cards; the PAX notes are in R55 §55.10 / R57 §57.9 and the PAX side is covered by the new
  tests.

## Result

### Changed files

- `src/core/hooks/technologies_pax.py` - the nine PAX cards: Scanlink (official offer reuse + the
  paid extra draw), Psychoarchaeology (specialty clause reuse + the new ready-technology ability),
  Predictive Intelligence (official redistribution reuse; the vote clause lives in `agenda_phase`),
  Dacxive (win + destroyed-infantry triggers, once per planet per action), Sling Relay (dock or
  doubled-cost adjacent placement), Integrated Economy (ACTION; partial), Fleet Logistics (official
  action count + the half-cost move), X-89 (destroy-the-rest trigger; partial), Hyper Metabolism
  (end-of-turn token + the 2-influence ready cost); PAX `TechContexts` for all nine.
- `src/core/rules_hooks.py` - `technology.ready_cost` (MODIFY) point.
- `src/core/exhaust.py` - `ready_technology(..., paid=)` reads that point (shared file, see below).
- `src/core/exploration.py` - `draw(extra=True)` runs the PERSISTENT hooks of `exploration.extra_draw`.
- `src/core/agenda_phase.py` - `structure_count` / `predictive_votes`; PAX votes per structure,
  exhaust up front and ready on a resolved outcome (shared file, see below).
- `src/api/web_agenda.py` - the ballot payload reports `agenda_phase.predictive_votes`.
- `src/core/game_state.py` - `ProductionGrant.cost_multiplier` (default 1.0).
- `src/core/production.py` - `order_cost` applies the multiplier.
- `src/core/hooks/technologies_choices.py` - Bio-Stims pays a costly ready target and hides it
  when unaffordable.
- `tests/test_pax_tech_generic_b.py` (new) - 9 parametrised `PaxCardCase`s + 14 clause tests.
- `docs/rules/R55.md` - §55.10 PAX table; `docs/rules/R57.md` - §57.9 PAX windows.
- `docs/PAX_COVERAGE.md` - regenerated by the audit; **not committed**.

The two shared files were split-hunk committed in `7cb5603f` (only this ticket's hunks):
- `src/core/exhaust.py` - `ready_technology(..., paid=)` reads `technology.ready_cost`.
- `src/core/agenda_phase.py` - `predictive_votes` / `cast_vote` / `_resolve` (PAX vote timing).

The other lanes' hunks in those files (`COMPONENT_READIED` from T-0117, the PAX agenda work from
T-0123) were left unstaged and landed later in their own commits (`8aa7fa19`, `08a6649d`).

`tests/test_pax_literal_guard.py` (my entries + counts) was picked up by another lane's commit
`916f95e4` while it was in the working tree; nothing left to commit there.

### QA (run in this session)

- During the batch:
  `uv run pytest -q tests/test_pax_tech_generic_b.py tests/rulings_general/test_rulings_technology.py tests/test_technologies_actions.py tests/test_technologies_general.py tests/test_technologies_combat.py tests/test_pax_literal_guard.py`
  -> **155 passed** (after the other lanes committed their guard entries; the ticket's own files
  were already clean during the batch).
- `uv run pytest -q tests/test_pax_tech_generic_b.py` -> **24 passed**.
- Self-containedness: a detached worktree at `8252e567` (my commits on top of the parents) ran
  `tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py
  tests/test_agenda_phase.py tests/test_technologies_actions.py` -> **96 passed** (no hunk from the
  split files is missing).
- PAX guards: `tests/test_pax_catalogue_guard.py tests/test_pax_coverage.py tests/test_pax_kit.py
  tests/test_pax_content_set.py tests/test_pax_errata_inherit.py tests/test_pax_gate_*.py` ->
  **1391 passed**.
- Core neighbours: `tests/test_activity.py tests/test_production.py tests/test_exploration.py
  tests/test_exploration_api.py tests/test_agenda_phase.py tests/test_agenda_effects.py
  tests/test_offers.py tests/test_component_action.py tests/test_technologies_review.py
  tests/test_pax_tech_generic_a.py` -> **264 passed**.
- Full suite after the split commits: `uv run pytest -q -n auto --dist worksteal
  --ignore=tests/engine` -> **8270 passed, 1 failed, 112 skipped**. The one failure is
  `test_settle_label_classification` (`src/api/routers/reaction_settings.py:54`), explicitly not
  this ticket's.
- `uv run ruff check src tests` -> **All checks passed**.
- `uv run mypy src tests` -> **Success, no issues** (766 files).
- `uv run python -m src.audit.pax_coverage --write` -> `bsp_sdn`, `bsp_pa`, `bsp_pi`, `bsp_dxa`,
  `bsp_sr`, `bsp_fl`, `bsp_hm` = `coded`; `bsp_ie`, `bsp_x89c4` = `partial`.
- Frontend (open item 1 fixed): `npx tsc --noEmit -p tsconfig.app.json` -> clean;
  `npx vitest --run src/domains` -> **1329 passed** (including the new PAX ballot-label test);
  `npx eslint` on the changed frontend files -> clean.

### Skipped / not run

- `tests/engine/` (slow bot simulation) excluded as the QA command allows; no engine file changed.

### Open questions

1. ~~Ballot text~~ - fixed in `8252e567`: the backend sends `predictive.exhaustUpFront` and the
   toggle reads "exhausted now; readies if the outcome wins" for the PAX card.
2. Acropolis / Super Dreadnought II "ready a technology" effects cannot pay the PAX Hyper
   Metabolism cost, so they will raise instead of readying it in those rare combos; they need the
   payment form if the user wants those interactions.
3. Integrated Economy clause 1 and X-89 clause 2 stay `partial` until the production window offers
   an adjacent placement per produced unit and the engine has a "would be destroyed" step for
   ground forces.

### Review fixes

Commit `29a3d2f1` (own hunks only; the literal-guard hunk was split out, the T-0120 / T-0118 hunks
in that file stayed unstaged).

1. **Dacxive destroyed trigger.** `_dxa_destroyed_ready` now requires `ctx["player"] == player_id`
   ("your infantry"). Test destroys another player's infantry and asserts no offer.
2. **Hyper Metabolism ready cost on every "ready a technology" effect.** `exhaust.ready_cost` is
   the one reader; `payment.can_ready_tech` / `ready_payment_inputs` / `pay_ready_cost` are the
   shared helpers. Psychoarchaeology, Acropolis (`planets_legendary`), Super Dreadnought II
   (`l1z1x`) and Bio-Stims drop an unaffordable HM from their options, show its payment block only
   for that target and pay through `payment`. `technology.return_technology` / `purge_technology`
   stay free (the card is out of play before the ready). Tests: PA positive + negative, Acropolis
   negative/positive in a PAX game, SDN2 inputs, Bio-Stims block cost.
3. **Fleet Logistics payment.** One payment block per cost, conditioned (`when`) on the move
   options of that cost, so the chosen ship's half cost is paid (never the max of the list). Test
   through `technology_abilities.form` + `run_action_effect` with a destroyer (1) and a dreadnought
   (2) in the same system.
4. **Scanlink extra draw vs Distant Suns.** The PERSISTENT hook charges the exhaust only when no
   other permit (Naaz-Rokha `distant_suns`) allows the same draw; test with and without the mech.
5. **Integrated Economy ACTION gate.** Inputs return an empty system choice when
   `command_tokens.can_spend_strategy_token` is false, so the widget blocks the use; test switches
   the token on and off.
6. **Bio-Stims payment field.** The block uses the computed per-target cost (2 for HM) and is
   conditioned on `target`, no hardcoded amount.
7. **Fleet Logistics fighters.** A fighter is never a move option (the text does not let it move
   on its own); test with a fighter + carrier.
8. **Official ballot payload.** `predictive.votes` stays the constant 3 for an official game (the
   toggle is gated by `ready`); server-side payload test with an exhausted official PI.
9. **Activity facts.** `tests/test_activity.py` asserts `tech_exhausted` and `tech_readied` for
   this batch's windows.

QA (this round):

- Ticket batch + `tests/test_activity.py` -> **242 passed, 2 failed**; both failures are the
  literal guard seeing other lanes' in-progress files (`relics_actions.py` stale entry).
- `tests/factions -k "naaz or l1z1x"` -> **108 passed**.
- Official neighbours (`test_exploration`, `test_exploration_api`, `test_production`,
  `test_agenda_phase`, `test_agenda_effects`, `test_legendary_planets`) -> **142 passed**.
- Self-contained worktree at `29a3d2f1`: `test_pax_tech_generic_b`, `test_activity`,
  `test_legendary_planets`, `test_production`, `test_agenda_phase` -> **183 passed**.
- Full non-engine suite -> **8300 passed, 18 failed, 112 skipped**. All failures are other lanes:
  T-0120 (`explores:dmz`, `relics:titanprototype`, `test_pax_relics_a`), T-0118
  (`test_pax_gate_leaders`, `test_pax_leaders_b`), T-0126 (`artifact_disaster`), the literal guard
  on their files, and `test_settle_label_classification`.
- `ruff` / `mypy` on every changed file -> clean; the repo-wide runs show only the foreign
  `test_pax_leaders_b.py` / `test_pax_relics_a.py` / `test_pax_agendas_1.py` errors.
