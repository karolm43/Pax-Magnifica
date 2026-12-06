---
id: T-0118
title: Code 11 PAX leaders (Creuss, Mentak, Muaat, Winnu, Sardakk N'orr, Argent)
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game these 11 Black Spectrum leaders work by their PAX text, offers popping up for the player and the
bot, while an official game is unchanged: Creuss agent Emissary Taivra and commander Sai Seravus, Mentak agent
Suffi An, commander S'ula Mentarion and hero Ipswitch, Loose Cannon, Muaat commander Magmus, Winnu commander
Rickar Rickani and hero Mathis Mathinus, Sardakk N'orr agent T'ro and hero Sh'val, Harbinger, Argent commander
Trrakan Aun Zulok.

## Context

- Depends on T-0117 (PAX unlocks, incl. the Muaat and Creuss predicates). Read its `## Context` and `## Result`.
- Cards: bsp_ghostagent, bsp_ghostcommander, bsp_mentakagent, bsp_mentakcommander, bsp_mentakhero,
  bsp_muaatcommander, bsp_winnucommander, bsp_winnuhero, bsp_sardakkagent, bsp_sardakkhero, bsp_argentcommander.
  Text `assets/data/leaders/black_spectrum.json` vs `pok.json`.
- Rulings report (2026-12-05), reuse per card (`src/core/hooks/factions/`): ghostagent `ghost.py:612-626`,
  `board_graph.py:257` (per-wormhole-type include/exclude in the active system); ghostcommander `ghost.py:734-750`
  (+ flagship passage ban; fighter per non-fighter ship through a wormhole); mentakagent `mentak.py:472-489`
  (+ optional explore); mentakcommander `mentak.py:512-521` (+ 1 action card); mentakhero `mentak.py:572-577,
  692-742` (+ opponent cannot resolve ship-moving abilities); muaatcommander `muaat.py:510-520` (+ war-sun capacity
  per war sun/flagship/supernova); winnucommander `winnu.py:487-506` (+ flagship +2 vs the Custodians holder);
  winnuhero `winnu.py:524-541` (inverted: after a secondary, purge to perform the primary); sardakkagent
  `sardakk.py:304-345` (+ alternative: remove infantry = fleet tokens to remove command tokens); sardakkhero
  `sardakk.py:528-535` (+ others cannot play action cards; 1 hit per ship removed); argentcommander
  `argent.py:453-471` (+ units in systems with your command tokens adjacent to the active system may roll unit
  abilities). Note: PAX Plasma Scoring has the same text as Trrakan (`F_argent.md:44-48`) — share one engine path
  with T-0110's work.
- Rules `docs/rules/R67.md` §67.8, `R61.md`; rulings `R_leaders.md`, `F_creuss.md`, `F_mentak.md`, `F_muaat.md`,
  `F_winnu.md`, `F_norr.md`, `F_argent.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's fallbacks: ghostcommander capacity checked, fighters one at a time (`F_creuss.md:84-86`);
  mentakcommander opponent chooses the note, not a transaction (`F_mentak.md:60-61`); winnucommander +2 only once
  (`F_winnu.md:46-47`); sardakkhero several defenders (`F_norr.md:55-58`). A card with no reasonable analogue stays
  `text-only`.
- Kit `tests/pax_kit.py`; Activity; flows `tests/factions/test_flows_<faction>.py`.

## Steps

1. Faction hooks — PAX registrations for the 11 leaders.
2. `tests/test_pax_leaders_b.py` (new) — one `PaxCardCase` per leader; flows.
3. R62 / R67 PAX entries where needed.

## Done when

- The 11 leaders `coded`; official leader tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/factions -k "ghost or creuss or mentak or muaat or winnu or sardakk or argent" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117 (shared faction files: leave files with foreign hunks uncommitted, list them). Never push.

## Out of scope

- T-0117 leaders, faction techs, mechs, frontend.

## Decisions for review

- **ghostagent (Emissary Taivra).** Per wormhole type present on the board the active system is
  marked as containing it (`system.action_wormholes` + `movement.extra_adjacent`) or as not
  containing it (a `-TYPE` entry read by `board_graph.wormhole_list`, plus a layer-4 cut only when
  two systems are adjacent ONLY through that excluded type - geometry, linked types and other
  wormholes keep them adjacent). F_creuss discusses the adjacency outcome; "as if it did not
  contain" also changes the "contains a wormhole" readers through the same list.
- **ghostcommander (Sai Seravus).** "Unless you allow it" is a consent offer shown when another
  player activates; the approval lasts that tactical action. The fighter clause still checks
  capacity and places fighters one at a time (F_creuss seravus 84-86); a destroyer cannot carry
  one, so the limit is the unused capacity in the active system.
- **mentakagent (Suffi An).** One decision names both the allowed player and their planet; the
  card is silent on who chooses the planet, so the Mentak's single offer names the pair.
- **mentakcommander (S'ula Mentarion).** "If able" per piece: the ability is offered when the
  opponent has a note OR an action card; the victim chooses the note (F_mentak 60-61) and the
  action card.
- **mentakhero (Ipswitch).** The lock covers abilities that would move ships
  (`movement.ship_abilities_locked`), not retreats: the card names abilities and F_mentak keeps
  the opponent's retreat.
- **muaatcommander (Magmus).** The capacity bonus is a new central point `capacity.bonus` read
  by `capacity.capacity_report` and `movement._capacity_provided`; supernovas include the
  Prototype War Sun II action supernova and count once each, war suns/flagships count per unit.
- **winnucommander (Rickar Rickani).** The Custodians clause is a new condition; F_winnu 46-47
  applies Rickar only once when several conditions hold, so the location clause and the
  Custodians clause are capped at +2 (one hook, not +4). The Custodians holder is the player in
  `objectives.scored["custodians"]`.
- **winnuhero (Mathis Mathinus).** The PAX data still carries `abilityWindow: ACTION:`; a variant
  blocker refuses the ACTION button. The effect is an offer after `STRATEGIC_ACTION`/AFTER with
  `ability = secondary`, performing that card's primary without the secondary window
  (`begin_hero_primary`).
- **sardakkagent (T'ro).** With 0 fleet-pool tokens the literal "remove 0 infantry" allows the
  command token to be removed for free. Infantry may be removed from space or from planets in
  the active system.
- **sardakkhero (Sh'val).** One target planet is chosen when the card is played; the hits are
  start-of-combat hits assigned by the defender in that ground combat (`battle.add_start_hits`),
  not an immediate removal. "Skip to Commit" reuses the official skip-bombardment path.
- **argentcommander (Trrakan).** "Unit abilities" at range means SPACE CANNON (the only unit
  ability that can fire from an adjacent system); the shooter list and the range lens
  (`space_cannon.coverage`) share `space_cannon.fires_remotely`.

## Result

- Changed: `src/core/hooks/factions/{ghost,mentak,muaat,winnu,sardakk,argent}.py` (PAX
  registrations for the 11 leaders), `src/core/{rules_hooks,board_graph,capacity,movement,retreat,space_cannon}.py`
  (new points `movement.ship_abilities_locked`, `capacity.bonus`, `space_cannon.remote`; the
  signed `system.action_wormholes` entry), `docs/rules/R61.md` §61.9.
- Tests: new `tests/test_pax_leaders_b.py` (11 `PaxCardCase`s, clause tests, unlocks); PAX flow
  scenarios in `tests/factions/test_flows_{ghost,mentak,muaat,winnu,sardakk}.py`; updated the
  gate/catalogue guards for the now-coded leaders; literal-guard allowlist counts.
- QA in this session: batch command **365 passed**; `tests/factions/test_flow_coverage.py` +
  `tests/test_pax_catalogue_guard.py` **1223 passed**; full non-engine
  `8336 passed, 1 failed, 112 skipped` - the one failure is
  `tests/test_settle_label_classification.py` (`reaction_settings.py`, another lane);
  `uv run ruff check src tests` clean; `uv run mypy src tests` clean;
  `uv run python -m src.audit.pax_coverage --write` ran (report not committed).
- Not run: `tests/engine/` (untouched; slow simulation suite).
- Open: none for the 11 cards; the `--write` report needs the orchestrator's regeneration after
  the other lanes' commits.

### Review fixes

- **Sh'val PAX hits are immediate.** No "No hits" option when a defender is present. The defender
  gets a mandatory assignment offer (Sustain Damage / destroy counts, `battle.plan_losses` +
  `apply_losses`); the hits are applied at the moment the card resolves, not deferred to a later
  ground combat. Tested (destroy 1 infantry, no combat started).
- **`capacity.bonus` is read by `movement.ship_capacity`** (optional `state`/`player_id`) and by
  the bot planner (`legal_tactical._unit_capacity` via `loss_plans` state/player), so the movement
  limit, Ahk Ravin (`crimson._capacity`) and the bot agree.
- **Taivra offer source = trigger source.** Types come from `board_graph.wormholes_at` (printed,
  token, unit and action wormholes, Hil Colish); a missing answer leaves that type unchanged
  instead of raising (tested).
- **Trrakan remote needs a grid** and uses `board_graph.neighbors_for_player`; without a grid the
  shooter list is empty (tested in the PaxCardCase and the Space Cannon flow).
- **Sai Seravus consent only when the mover can pass** foreign ships through a reachable flagship
  system (`movement.pass_foreign_ships`, Light/Wave Deflector in the flow); no offer otherwise
  (tested).
- **Dead helper removed** (`mentak._pax_opponent`).
- **Flows drive the effects:** the Argent flow fires the remote PDS shot through the real Space
  Cannon endpoints; the Winnu flow plays a real Politics secondary (primary steps, secondary
  window) and shows the Mathis offer after the window closes; `_argent_commander_act` rolls the
  remote shot (RNG counter behind the outcome).
- **Mathis inside the secondary window:** the real state machine is tested; the offer is accepted
  after the secondary window closes (`pending_window` is None, `pending_strategy` opens).
- QA after fixes: batch command **367 passed**; `test_flow_coverage.py` + `test_capacity.py` +
  `test_space_cannon.py` + `test_retreat.py` green; full non-engine **8370 passed, 8 failed, 112
  skipped** (all 8 are other lanes: `test_pax_relics_a` T-0120, five `test_pax_agendas_2` and
  the literal guard's `agendas_pax_2` entries T-0124, one `test_settle_label_classification`);
  `ruff` clean; `mypy` shows only `tests/test_pax_agendas_2.py` (T-0124).
