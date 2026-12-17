---
id: T-0654
title: PAX 1.1 faction cards - Impulse Core (Yin), Lazax Gate Folding (Winnu, coexistence), Valkyrie Particle Weave, Reclaimer, Archon's Gift
status: done
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game five faction components follow their Black Spectrum Beta 0.1 texts: Impulse Core must destroy 1-3
ships (no zero-ship stall), Lazax Gate Folding sends 1 infantry (2 without the Custodians token) into coexistence
on Mecatol Rex when it can, Valkyrie Particle Weave commits its extra ground forces in the commit step, Reclaimer's
infantry option needs a legendary planet (Mecatol Rex only if legendary), and Archon's Gift waives tokens for every
strategy card of the player you coexist with.

## Context

- Rules: `docs/rules/R62.md:527,530,532`, `docs/rules/R67.md:457-458,487-492`, `docs/rules_pax/C_technology.md`,
  `C_units.md` after T-0648 (P10, P11, P12, P16, P17).
- Passive clauses keep working while exhausted (`docs/rules_tirules/R_exhausted.md:14`, `F_winnu.md:29`): the LGF
  adjacency clause and Archon's Gift swap must not check the exhausted state.
- New texts:
  - `bsp_ic` (technologies): "ACTION: Exhaust this card to destroy 1, 2, or 3 of your cruisers or destroyers in 1 system; for each ship destroyed, produce 1 hit against another player's units in 1 adjacent system. That player must assign those hits to their non-fighter ships, if able. Then, you may produce 1 infantry in your home system for each of your ships destroyed."
  - `bsp_lgf`: "After you activate a system, you may exhaust this card; during this tactical action, the Mecatol Rex system is adjacent to each system that contains your structures.\n\nACTION: Exhaust this card to commit 1 infantry from your reinforcements to Mecatol Rex, or 2 if you don't own the custodians token. Place those units into coexistence, if able; otherwise, resolve an invasion."
  - `bsp_vpw`: "When you commit 1 or more ground forces to a planet, you can commit up to 1 ground force from each planet in the active system and in adjacent systems that do not contain 1 of your command tokens.\n\nAfter making combat rolls during a round of ground combat, if your opponent produced 1 or more hits, you produce 1 additional hit."
  - `bsp_winnu_mech` (units) ability: "After you resolve a tactical action during which you gained control of this planet, you may place 1 PDS or 1 space dock on this planet; if it is a legendary planet, you may place 1 infantry instead."
  - `bsp_xxchabt` (breakthroughs): "When you exhaust a planet, you may swap its resource and influence values for that exhaustion.\n\nWhile you have units coexisting on a planet another player controls, you can perform the secondary abilities of that player's strategy cards without spending command tokens."
- Code:
  - IC `src/core/hooks/factions/yin.py:561-899` (`_ic_max_ships` 572-576, min 1 now; infantry cap 664);
    amount `src/core/card_amounts.py:490`.
  - LGF `src/core/hooks/factions/winnu.py:420-544` (action 504-544; amounts `card_amounts.py:491-492` change
    2/+1 -> 1/+1); coexistence: TE coexistence helpers (`src/core/coexistence.py`, tests `tests/test_coexistence.py`).
  - VPW `src/core/hooks/factions/sardakk.py:175-186,730-775`.
  - Reclaimer `src/core/hooks/factions/winnu.py:271-356` (`_infantry_instead` 276-283 drops Mecatol Rex unless legendary).
  - Archon's Gift `src/core/hooks/factions/xxcha.py:918-951`.
- Tests: `tests/test_pax_tech_faction.py:298-365,506-603,1013-1040,1229`, `tests/test_pax_mechs_breakthroughs.py:815-880,1478-1585,2259-2330`,
  `tests/factions/test_flows_yin.py`, `tests/factions/test_flows_winnu.py`, `tests/factions/test_flows_sardakk.py`,
  `tests/factions/test_flows_xxcha.py`, `tests/engine/test_legal_windows.py:933`.
- Guards: flow coverage, activity, ruling coverage.
- Depends on T-0648 and T-0653 (`card_amounts.py` / `technologies/black_spectrum.json` shared).
- T-0648 dropped `C_technology/impulse-core/1` and `/2` in PAX 1.1; remove or rewrite their citations at `tests/factions/test_flows_pax_tech.py:1407,1464`.

## Steps

1. Data texts above.
2. IC: 1-3 ships, one system; hits to one chosen adjacent system and player; 0..N free infantry on home planets.
3. LGF: ACTION commits 1 (2 without holding the Custodians token) from reinforcements; coexistence when Mecatol Rex
   is controlled by another player, otherwise landing + invasion; Custodians token removal rule unchanged (P11).
4. VPW: extra commits inside the same Commit Ground Forces step (P12); clause 2 unchanged.
5. Reclaimer: infantry option only on a legendary planet (P16).
6. Archon's Gift: every strategy card of the coexisted-with player (P17).
7. Tests per card + wording-vs-code table in `## Result` (`card | clause | code | matches? | test`).
8. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each card behaves per its new text in PAX; official versions unchanged.
- LGF: with Mecatol Rex held by another player the infantry coexist (no combat); with it uncontrolled an invasion
  resolves; the adjacency clause still works while LGF is exhausted.
- IC cannot be used to destroy 0 ships.
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/test_pax_mechs_breakthroughs.py tests/test_coexistence.py tests/factions/test_flows_yin.py tests/factions/test_flows_winnu.py tests/factions/test_flows_sardakk.py tests/factions/test_flows_xxcha.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src tests
uv run mypy src/core
```

## Out of scope

- General technologies (T-0653); leaders and notes (T-0655).

## Result

status: done. No commit made.

### Changed files

- `assets/data/technologies/black_spectrum.json` — `bsp_ic`, `bsp_lgf`, `bsp_vpw` texts from the ticket.
- `assets/data/units/black_spectrum.json` — `bsp_winnu_mech` ability text (legendary planet only).
- `assets/data/breakthroughs/black_spectrum.json` — `bsp_xxchabt` text (plural strategy cards).
- `src/core/card_amounts.py` — IC `ships` pattern (`1, 2, or 3`), LGF `base`/`extra` patterns (`1` / `2`).
- `src/core/hooks/factions/yin.py` — IC inputs: bot-default `sum_group` for at least 1 ship, infantry
  cap read from the card; docstrings/comments follow the 1.1 text.
- `src/core/hooks/factions/winnu.py` — LGF ACTION commits 1/2, clamps to available reinforcements,
  places into coexistence when another player controls Mecatol Rex (else invasion); Reclaimer
  `_infantry_instead` uses `is_legendary` only (Mecatol counts only while legendary).
- `src/core/hooks/factions/sardakk.py` — VPW docstrings/comments synced to P12 wording (logic already
  matched the text; clause 2 untouched).
- `src/core/hooks/factions/xxcha.py` — Archon's Gift docstrings only (both hooks already implemented
  every strategy card of the coexisted-with player and stayed passive; no behaviour change).
- `docs/PAX_COVERAGE.md` — regenerated with `uv run python -m src.audit.pax_coverage --write` (Archon's Gift
  heuristic class `mostly new`; counts updated).
- `tests/pax_rulings_status.json` — removed the six T-0654 `todo` entries now cited by tests; updated the
  Reclaimer carry-over note.
- `tests/test_pax_tech_faction.py` — LGF counts/coexistence/invasion tests, IC 0/4 refusal + IC/Gift tests,
  bot-default IC test.
- `tests/test_pax_mechs_breakthroughs.py` — Reclaimer ordinary-Mecatol (no infantry) and legendary-Mecatol
  (Nano-Forge) tests, legendary setup for the Reclaimer ruling tests, Archon's Gift multi-card-secondary and
  exhausted-swap tests.
- `tests/test_pax_unit_upgrades.py` — LGF ACTION ruling test now expects 2 infantry + coexistence; LGF
  adjacency test also cites `/5`.
- `tests/factions/test_flows_winnu.py` — LGF land count 2, new LGF coexistence flow, Reclaimer flow moved to a
  non-explorable legendary planet.
- `tests/factions/test_flows_yin.py` — IC zero-ship API refusal (422) before the valid flow.
- `tests/factions/test_flows_pax_tech.py` — removed the dropped `/1` AFB test and the `/2` citation; added
  `/7`/zero-ship checks.

Note: `tests/test_pax_unit_upgrades.py` and `tests/factions/test_flows_pax_tech.py` were updated because they
held existing T-0114/T-0393 ruling tests/citations that the new texts and the ticket's dropped-ruling note
touch; QA requires them green. No frontend/e2e files were touched. No activity/literal-guard code changes were
needed (guards green; `test_activity.py` green).

### Wording vs code

| card | clause | code | matches? | test |
|---|---|---|---|---|
| `bsp_ic` | ACTION destroys 1, 2, or 3 of your cruisers/destroyers in 1 system; 0 not allowed; bot default is not 0 | `card_amounts.py` `("ic","ships")`; `yin.py` `impulse_pax_inputs` (`sum_group`) + `impulse_core_pax` | yes | `tests/test_pax_tech_faction.py::test_impulse_core_pax_refuses_fourth_and_zero_ships`, `::test_impulse_core_pax_bot_default_destroys_at_least_one_ship` |
| `bsp_ic` | 1 hit per destroyed ship into 1 chosen adjacent system and 1 other player; non-fighter assignment if able; 0..N free home infantry | `yin.py` `_ic_targets`/`impulse_core_pax`/`impulse_pax_hits`; infantry cap also read from `card_amounts` | yes | `tests/factions/test_flows_pax_tech.py::test_pax_impulse_core_hits_one_adjacent_system_assigned_by_its_owner`, `tests/factions/test_flows_yin.py::test_pax_impulse_core_hits_an_adjacent_system` |
| `bsp_lgf` | adjacency after activation for this tactical action, also while exhausted | `winnu.py` `lazax_gate_pax_link` / `lazax_gate_pax_adjacency` (no exhausted check on the passive) | yes | `tests/test_pax_unit_upgrades.py::test_pax_lazax_mecatol_adjacent_to_structure_systems` |
| `bsp_lgf` | ACTION commits 1, or 2 without holding the Custodians token; token still removed first; places what reinforcements allow | `card_amounts.py` `lgf` base/extra; `winnu.py` `lazax_gate_pax_action` | yes | `tests/test_pax_tech_faction.py::test_lgf_extra_infantry_unless_the_winnu_hold_the_custodians_token`, `tests/test_pax_unit_upgrades.py::test_pax_lazax_action_needs_no_mecatol_control_but_removes_the_token` |
| `bsp_lgf` | place into coexistence if able (another player controls Mecatol Rex), else resolve an invasion | `winnu.py` `lazax_gate_pax_action` + `coexistence.choose`; uncontrolled branch `invasion.start_component_invasion` | yes | `tests/test_pax_tech_faction.py::test_lgf_coexists_when_another_player_controls_mecatol_else_invades`, `::test_pax_faction_technology[technologies:lgf]`, `tests/factions/test_flows_winnu.py::test_pax_lazax_gate_folding_coexists_on_mecatol_held_by_another_player`, `::test_pax_lazax_gate_folding_action_lands_on_mecatol` |
| `bsp_vpw` | commit up to 1 ground force from each active/adjacent planet without your command token in the same Commit step, optional, no exhaust | `sardakk.py` `_vpw_commit_window` / `valkyrie_commit_pax` + `commander_inputs` / `_commander_sources` (already P12; wording-only ticket update) | yes | `tests/test_pax_tech_faction.py::test_pax_faction_technology[technologies:vpw]`, `tests/factions/test_flows_sardakk.py::test_pax_valkyrie_commits_from_planets` |
| `bsp_vpw` | clause 2 extra hit unchanged | `sardakk.py` `valkyrie_particle_weave` | yes | `tests/test_pax_unit_upgrades.py::test_pax_valkyrie_hit_mandatory_before_assignment` |
| `bsp_winnu_mech` | PDS or dock; infantry instead only on a legendary planet (Mecatol only while legendary) | `winnu.py` `_infantry_instead` (`is_legendary` only) / `reclaimer` | yes | `tests/test_pax_mechs_breakthroughs.py::test_reclaimer_no_infantry_on_ordinary_mecatol_rex`, `::test_reclaimer_infantry_on_mecatol_only_while_legendary`, `::test_reclaimer_infantry_on_a_legendary_planet`, `tests/factions/test_flows_winnu.py::test_pax_reclaimer_places_an_infantry_on_a_legendary_planet` |
| `bsp_xxchabt` | swap values for that exhaustion; passive while exhausted | `xxcha.py` `archons_gift_swap`; `payment.planet_swap` | yes | `tests/test_pax_unit_upgrades.py::test_pax_archon_swap_uses_larger_value_for_spending_and_votes`, `tests/test_pax_mechs_breakthroughs.py::test_archons_gift_swap_stays_while_exhausted` |
| `bsp_xxchabt` | secondary abilities of every strategy card of the coexisted-with player without a command token, still optional | `xxcha.py` `archons_gift_secondary`; `strategic_action.secondary_without_token` | yes | `tests/test_pax_mechs_breakthroughs.py::test_archons_gift_secondary_without_a_token_while_coexisting`, `tests/test_pax_unit_upgrades.py::test_pax_archon_secondary_without_token_stays_optional`, `::test_pax_archon_only_the_token_is_waived` |

### Anti-vacuity

All temporary reverts were done with the edit tool only (no git stash/checkout/restore/reset); each was
restored before the final green run.

1. **IC bot default** — reverted `yin.py` `impulse_pax_inputs` `sum_group` to plain 0..N number fields:
   `tests/test_pax_tech_faction.py::test_impulse_core_pax_bot_default_destroys_at_least_one_ship` failed at
   `tests/test_pax_tech_faction.py:1304` → `yin.py:699: ValueError: Destroy 1 to 3 of your cruisers or destroyers.`
   Restored → **1 passed**.
2. **IC amount pattern** — reverted `card_amounts.py` `("ic","ships")` to the old `up to (\d+)` regex:
   `test_impulse_core_pax_refuses_fourth_and_zero_ships` failed at `tests/test_pax_tech_faction.py:1282`
   (`Regex pattern did not match ... Actual message: "Cannot read the ships of card 'ic' from its text."`).
   Restored → **passed**.
3. **IC data text** — reverted `bsp_ic` text to the old wording while keeping the new regex:
   same test failed at `tests/test_pax_tech_faction.py:1282` with the same `Cannot read the ships ...`
   message. Restored → **passed**.
4. **LGF production** — temporarily restored the old `bsp_lgf` text, old `card_amounts` patterns, `count +=
   extra`, and removed the coexistence branch:
   - `test_lgf_extra_infantry_unless_the_winnu_hold_the_custodians_token` failed at `tests/test_pax_tech_faction.py:1045` (`assert 3 == 2`)
   - `test_lgf_coexists_when_another_player_controls_mecatol_else_invades` failed at line 1066 (`{'infantry': 3} != {'infantry': 2}`)
   - `test_pax_faction_technology[technologies:lgf]` failed at line 72 (`assert False`)
   - `test_pax_lazax_gate_folding_action_lands_on_mecatol` failed at `tests/factions/test_flows_winnu.py:200` (`assert 3 == 2`)
   - `test_pax_lazax_gate_folding_coexists_on_mecatol_held_by_another_player` failed at line 220 (`assert state["invasion"] is None` with an invasion dict)
   Restored → **5 passed**.
5. **Reclaimer legendary restriction** — restored the old `(planet in MECATOL_PLANETS or is_legendary(...))`
   check: `test_reclaimer_no_infantry_on_ordinary_mecatol_rex` failed at
   `tests/test_pax_mechs_breakthroughs.py:844` (`assert 'infantry' not in ['skip','pds','spacedock','infantry']`).
   Restored → **passed**.
6. **Archon's Gift hooks** — `xxcha.py` has no behavioural change (docstrings only; it already satisfied P17 and
   passivity), so the hooks were temporarily disabled (`archons_gift_swap` and `archons_gift_secondary`
   returning `False`):
   - `test_archons_gift_secondary_without_a_token_while_coexisting` failed at
     `tests/test_pax_mechs_breakthroughs.py:150` (`AssertionError: PAX: free for each strategy card p2 holds`)
   - `test_archons_gift_swap_stays_while_exhausted` failed at line 1631 (`assert 0 == 2`)
   Restored → **passed**.
7. **Wording-only/baseline-compliant pieces** — VPW clause 1 (P12), LGF passive adjacency while exhausted,
   and Archon's Gift P17 were already implemented identically in the baseline; this ticket updates their data
   texts/docstrings and adds/locks tests (existing P12/P17 tests green). No behavioural revert applies there.

### QA

Executed in this session; all green:

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/test_pax_mechs_breakthroughs.py tests/test_coexistence.py \
  tests/factions/test_flows_yin.py tests/factions/test_flows_winnu.py tests/factions/test_flows_sardakk.py \
  tests/factions/test_flows_xxcha.py tests/test_activity.py tests/factions/test_flow_coverage.py \
  tests/test_ruling_coverage.py tests/test_pax_coverage.py tests/test_pax_literal_guard.py \
  tests/test_pax_catalogue_guard.py tests/test_pax_ruling_coverage.py tests/test_pax_unit_upgrades.py \
  tests/factions/test_flows_pax_tech.py
# 1827 passed in 140.78s

uv run pytest -q tests/engine/test_legal_windows.py
# 47 passed in 4.75s

uv run ruff check src tests
# No issues found

uv run mypy src/core
# No issues found
```

Skipped: full backend suite, engine simulation/fuzz (`tests/engine` other than `test_legal_windows.py`) and
frontend/e2e (backend-only ticket; parallel frontend work in this tree; no frontend files changed).

Open questions: none.
