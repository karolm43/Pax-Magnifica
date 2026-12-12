---
id: T-0391
title: PAX rulings W3-TE-5: C_technology lazax-gate-folding ... archon-s-gift get tests (31 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_technology.md`, headings `lazax-gate-folding` ... `archon-s-gift`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 31 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-TE-5 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_technology/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_technology.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: serial with UN-1 and UN-3 (same file).

## Steps

1. `tests/test_pax_unit_upgrades.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_unit_upgrades.py
uv run mypy tests/test_pax_unit_upgrades.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: 31 `todo` points in range (`valkyrie-particle-weave/2` was already `covered-by-flow`).

Changed files: `tests/test_pax_unit_upgrades.py` (tests only, no production change), this ticket.
`tests/pax_rulings_status.json` untouched, per instructions.

| point id | test | new/existing | notes |
|---|---|---|---|
| C_technology/lazax-gate-folding/2 | tests.test_pax_unit_upgrades::test_pax_lazax_mecatol_adjacent_to_structure_systems | new | real SYSTEM_ACTIVATED offer, then `action_adjacency` neighbours both ways |
| C_technology/lazax-gate-folding/3 | tests.test_pax_unit_upgrades::test_pax_lazax_action_needs_no_mecatol_control_but_removes_the_token | new | p2 owns Mecatol; token removed + scored before 3 infantry land; 6-influence gate asserted for the landing player p1 (`removal_cost(p1)`, TG drop by 6, 5-influence attempt raises) |
| C_technology/lazax-gate-folding/4 | tests.test_pax_tech_faction::test_lgf_extra_infantry_unless_the_winnu_hold_the_custodians_token | existing, propose covered-by-flow | asserts board=3, other holder=3, Winnu holder=2 |
| C_technology/hegemonic-trade-policy/1 | tests.test_pax_unit_upgrades::test_pax_hegemonic_swap_changes_production_without_exhausting | new | Wellon dock PRODUCTION delta +1 after the swap |
| C_technology/hegemonic-trade-policy/2 | same test | new | no exhaust (twice usable), tactical-action scope in-tactical, turn scope on a standalone grant |
| C_technology/valkyrie-particle-weave/1 | tests.test_pax_unit_upgrades::test_pax_valkyrie_hit_mandatory_before_assignment | new | real ground-combat roll: VPW present pre-assignment with 0 own dice hits; absent when opponent rolled 0 |
| C_technology/magmus-reactor/1 | tests.test_pax_unit_upgrades::test_pax_magmus_commodity_after_placement_cannot_pay_for_it | new | unfunded production raises before any commodity exists; funded one gains it only via the post-placement offer |
| C_technology/magmus-reactor/2 | tests.test_pax_unit_upgrades::test_pax_magmus_commodity_once_per_turn_outside_tactical_action | new | turn-scope half: outside a tactical action the marker scope is TURN, a second placement gains nothing, next turn gains again (tactical-action half already in `test_magmus_commodity_is_once_per_action`) |
| C_technology/magmus-reactor/3 | tests.test_pax_unit_upgrades::test_pax_magmus_supernova_produces_but_is_not_a_dock | new | producers [(space, 5)], Sarween-discounted cruiser via `produce`, 6 fighters rejected, home-dock count 0 |
| C_technology/dimensional-splicer/1 | tests.test_pax_unit_upgrades::test_pax_splicer_any_wormhole_including_hil_colish | new | printed alpha and Hil Colish flagship both open the offer |
| C_technology/dimensional-splicer/2 | tests.test_pax_tech_faction::test_splicer_shields_cancel_both | existing, propose covered-by-flow | Shields Holding cancels both PAX hits, empty plan legal |
| C_technology/dimensional-splicer/3 | tests.test_pax_unit_upgrades::test_pax_splicer_chosen_ship_sustains_then_direct_hit | new | flagship sustain rejected (per-type), chosen dreadnought sustains, Direct Hit then playable and destroys it |
| C_technology/dimensional-splicer/4 | tests.test_pax_tech_faction::test_dimensional_splicer_pax_creuss_assigns_every_hit | existing, propose covered-by-flow | `chooser == "p1"` for every hit |
| C_technology/dimensional-splicer/5 | same test as /4 | existing, propose covered-by-flow | 82b (3 wormholes) -> exactly `target1`, `target2` inputs and 2 start hits |
| C_technology/dimensional-splicer/6 | tests.test_pax_tech_faction::test_pax_dimensional_splicer_keeps_each_hit_on_its_named_ship | existing, propose covered-by-flow | `per_type == {"cruiser": 1, "destroyer": 1}` |
| C_technology/aerie-hololattice/1 | tests.test_pax_unit_upgrades::test_pax_hololattice_blocks_lwd_mover_until_allowed | new | route_error through the structure system with Light/Wave Deflector |
| C_technology/aerie-hololattice/2 | tests.test_pax_unit_upgrades::test_pax_hololattice_production_one_on_exhausted_planet | new | producers + allowed ground zones on the exhausted planet |
| C_technology/aerie-hololattice/3 | same test as /1 | new | decline keeps the route blocked; accept records mover + tactical-action scope |
| C_technology/aerie-hololattice/4 | tests.test_pax_unit_upgrades::test_pax_hololattice_move_out_needs_structure_and_token | new | offer after activation; permit only for structure+token system |
| C_technology/aerie-hololattice/5 | same test as /2 | new | Sarween covers the infantry's cost (TG unchanged), home-dock count stays 0 |
| C_technology/breakthroughs/1 | tests.test_pax_unit_upgrades::test_pax_breakthrough_is_a_faction_card_nekro_has_no_synergy | new | coded abilities (`covered_components`), Sol pair synergy, Nekro `["NONE"]` -> `synergy()` None |
| C_technology/breakthroughs/2 | tests.test_pax_unit_upgrades::test_pax_breakthrough_passive_stays_while_exhausted | new | Crimson: 3-hop cruiser move stays legal exhausted; ACTION blocked with the exhausted reason |
| C_technology/breakthroughs/3 | tests.test_pax_tech_generic_a::test_pax_breakthrough_is_not_a_technology | existing, propose covered-by-flow | owned colours 0, prerequisite still missing, objective colour count 0 |
| C_technology/the-sowing/1 | tests.test_pax_mechs_breakthroughs::test_the_sowing_adds_trade_goods_at_the_end_of_the_status_phase | existing, propose covered-by-flow | 2 shared secrets from supply + 3 own placed |
| C_technology/the-sowing/2 | tests.test_pax_unit_upgrades::test_pax_sowing_has_no_gain_clause | new | gain offer present official, absent PAX (via `breakthrough.unlock_breakthrough`) |
| C_technology/the-sowing/3 | tests.test_pax_unit_upgrades::test_pax_sowing_trade_goods_transfer_on_flip | new | `breakthrough_tg == 2` survives the flip onto `obsidianbt` |
| C_technology/the-reaping/1 | tests.test_pax_unit_upgrades::test_pax_reaping_win_per_token_then_harvest | new | win -> 2 on card (2 p2 tokens); status start -> TG +4, card 0 |
| C_technology/archon-s-gift/1 | tests.test_pax_unit_upgrades::test_pax_archon_swap_uses_larger_value_for_spending_and_votes | new | Maaluuk pays 2 / votes 2, Druaa pays 3 / votes 3 |
| C_technology/archon-s-gift/2 | tests.test_pax_unit_upgrades::test_pax_archon_secondary_without_token_stays_optional | new | real Diplomacy window: pass accepted, execute with 0 strategy CC |
| C_technology/archon-s-gift/3 | tests.test_pax_unit_upgrades::test_pax_archon_only_the_token_is_waived | new | foreign planet rejected despite the waiver; own exhausted planet readied token-free |

Orchestrator status-file edit: delete the `todo` entry for every `@pax_ruling`-cited point above
(including the xfailed /1 below); change the seven covered-by-flow proposals to
`{"status": "covered-by-flow", "test": "<ref above>", "reason": ...}`.

### Findings

- `C_technology/lazax-gate-folding/1` is **xfail(strict=True)** (`test_pax_lazax_wormhole_clause_for_other_players`):
  the point asserts the official wormhole clause (Deep Space Cannon / retreat / Splicer in Mecatol
  during the Winnu action), but the PAX card text (`bsp_lgf`) replaces that clause with the
  structures adjacency of point 2, and the engine registers the wormhole hooks for the official
  card only - under the PAX registry all three paths are empty. The corpus point and the card
  disagree; per the ticket, no assertion was weakened and no engine change was made. Director
  decision needed: drop/reclassify the point (like the other "Official rulings dropped" notes in
  this file) rather than change the card. Note the known implementation gap already recorded in
  `C_technology.md` (the ACTION skips Space Cannon Defense) is separate and untouched.

### Anti-vacuity

Test-only change (no production hunk to revert), so the three representative hooks were disabled
temporarily with the edit tool, the tests run, and the hunks restored exactly:

- `lazax_gate_pax_link` early return in `src/core/hooks/factions/winnu.py` ->
  `test_pax_lazax_mecatol_adjacent_to_structure_systems` FAILED; restored.
- `dimensional_splicer_pax` early return in `src/core/hooks/factions/ghost.py` ->
  `test_pax_splicer_chosen_ship_sustains_then_direct_hit` FAILED; restored.
- `hololattice_blocks_pax` returning False in `src/core/hooks/factions/argent.py` ->
  `test_pax_hololattice_blocks_lwd_mover_until_allowed` FAILED at
  `assert movement.route_error(...) is not None` (got None); restored.

After restoration: `uv run pytest -q tests/test_pax_unit_upgrades.py
tests/test_pax_ruling_coverage.py` -> 44 passed, 1 xfailed. The remaining `git diff` in
`ghost.py` is a parallel builder's T-0375 hunk, not this ticket's.

QA: `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py` ->
44 passed, 1 xfailed; `uv run ruff check tests/test_pax_unit_upgrades.py` -> clean;
`uv run mypy tests/test_pax_unit_upgrades.py` -> clean. The seven proposed covered-by-flow tests
were also run individually: 7 passed. No skipped checks.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (tests + this ticket only; `tests/pax_rulings_status.json`
untouched; status stays `review`):

1. `lazax-gate-folding/3` (`test_pax_lazax_action_needs_no_mecatol_control_but_removes_the_token`):
   the removal cost is now asserted for the landing player p1 (`removal_cost(state, "p1") == 6`),
   p1's trade goods drop by 6 after the effect (`== 0` from 6), and a 5-influence attempt raises
   `ValueError` ("costs 6 influence") leaving the token on board. The landing player is
   deliberately non-Winnu (Nekro with an assimilated `lgf`): a Winnu's removal is free under
   Blood Ties (`assets/data/abilities/base.json` `blood_ties`; `removal_cost` for a Winnu is 0),
   which would mask the 6-influence clause /3 asserts - so the clause is only provable through a
   non-Winnu landing player. Table row and this note say so.
2. `magmus-reactor/2`: chose the "add the assertion" option - **withdrawn** as a covered-by-flow
   proposal. New test `test_pax_magmus_commodity_once_per_turn_outside_tactical_action` in this
   file cites `/2` and proves the turn half (marker `technologies:mr:commodity` with
   `Duration.TURN` scope outside a tactical action, second placement in the same turn gains
   nothing, next turn gains again); the tactical-action half stays proven by
   `test_magmus_commodity_is_once_per_action`. Orchestrator: delete the `/2` todo like the other
   `@pax_ruling`-cited points; the covered-by-flow proposals are now seven.
3. Cheap NITs: `aerie-hololattice/4` gains the token-only negative case (system 103 refused);
   `archon-s-gift/2` gains the no-coexistence refusal (`_r39_archon_window(coexist=False)`,
   token-less execute raises "strategy pool").

Anti-vacuity (attempt 2): the new Magmus turn-scope test was run against a temporarily edited
`src/core/hooks/factions/muaat.py` (`Duration.TURN` -> `Duration.TACTICAL_ACTION` for the
outside-tactical branch, via the edit tool only): it FAILED at
`assert marker.scope == Duration.TURN.value` (`'tactical_action' == 'turn'`); the hunk was
restored exactly (`git diff` on that file empty) and the test passed again. The Lazax/Archon/Aerie
strengthenings assert on paths already hook-verified in the first attempt's Anti-vacuity above.

QA (attempt 2): `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py`
-> 79 passed, 1 xfailed (count includes the parallel same-file T-0392 tests);
`uv run ruff check tests/test_pax_unit_upgrades.py` -> clean;
`uv run mypy tests/test_pax_unit_upgrades.py` -> clean. No skipped checks. Status left `review`.
