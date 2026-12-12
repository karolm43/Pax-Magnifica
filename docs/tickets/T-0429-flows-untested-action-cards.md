---
id: T-0429
title: API flow scenarios for every untested action card (official + PAX)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every action card the release gate lists as "untested" (21 official, 24 PAX) is proven playable in a normal
game: a scenario reaches the card's timing window through the real API, shows the card playable for its holder,
plays it and checks one visible effect and its Activity entry. A card that cannot be reached or played is not
fixed here; it is recorded for the director.

## Context

- User request 2026-12-12: "every card, decision window and component works and can be played in a normal game".
- List: `uv run python -m src.audit.compliance_sweep` (set `PYTHONIOENCODING=utf-8` until T-0428 lands),
  section `## Untested` -> `### action_cards` of BOTH content sets. Official today: blackmarketdealing, blitz,
  counterstroke, crashlanding, cripple, f_prototype, fsb, insub, lieinwait, overrule, piratecontract1-4,
  piratefleet, probe, rally, salvage, scuttle, seize, unexpected (+3 PAX-only ids - take them from the PAX list).
- Pattern to copy: `tests/factions/test_flows_action_cards.py` (T-0293) - `_give`, `_row`, `_usable`
  (`flow.offers(seat)` at the usable moment so the card lab save is right), `@covers("action_cards:<id>")`
  from `tests/factions/flow_harness.py`. One scenario per card; copies of one card (piratecontract1-4) may share
  one parametrized scenario with one `@covers` per id.
- Card text and numbers: `assets/` via the registry only. Rulings: `docs/rules_tirules/C_action_cards.md`
  (official), `docs/rules_pax/C_action_cards.md` (PAX). Never assert from memory.
- Guards: `tests/factions/test_flow_coverage.py` (reads every `test_flows_*.py`), `tests/test_activity.py`.
- If a card cannot be reached, is not offered as playable, or its effect is wrong: write the scenario anyway with
  `pytest.mark.xfail(strict=True, reason="<what fails>")`, do NOT change `src/`, and list it in `## Result`.

## Steps

1. `tests/factions/test_flows_action_cards.py` - one scenario per untested card (official ids), each asserting:
   playable row at the window, successful play via player routes, one state effect, one Activity entry.
2. Same file - PAX-only ids under the PAX content set (use the harness's content-set switch; look at how
   `tests/factions/test_flows_*` PAX scenarios select it).
3. Re-run the sweep and gate (`--write`) and paste the new row-B counts into `## Result`.

## Done when

- `### action_cards` disappears from `## Untested` in both content sets, or every remaining id has a strict xfail
  with its reason listed in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions/test_flows_action_cards.py
uv run mypy tests/factions/test_flows_action_cards.py
```

## Out of scope

- Any change under `src/` (bugs found become director follow-ups). Other categories (T-0430..T-0432).

## Result

All 24 ids are now proven playable through the real API; no `src/` change, no xfail needed - no card
failed to reach its window or misbehaved. New scenarios in `tests/factions/test_flows_action_cards.py`
(+`_assert_activity` helper, `pax_registry` fixture, `_pds_shot_at` helper). Every scenario asserts the
playable row at its window (`_usable`), a successful play via `/action-card/play`, one visible state
effect and an Activity-feed `action_card`/`action_card_discarded` fact for the card.

- ACTION cards: `cripple` (both PDS on wellon destroyed), `insub` (other's tactic token returned),
  `unexpected` (my board token removed), `scuttle` (destroyer+cruiser returned, TG gained),
  `piratecontract1-4` (one parametrized scenario, one `@covers` per id, neutral destroyer placed),
  `piratefleet` (3 TG spent, neutral carrier/cruiser/destroyer/2 fighters placed), `seize` (neighbor
  co-located in one system; `hrf1` taken), `probe` (frontier token adjacent to my ship explored,
  frontier deck opens).
- Activation-window reactions: `rally` (2 tokens to my fleet pool), `counterstroke` and `fsb`
  (the other player is made active and activates; my token / my units are the trigger; token returned,
  3 TG to me + 1 TG to the chosen player).
- Invasion/combat: `blitz` (invasion-start window via `invade_own_home`; BOMBARDMENT phase reopens),
  `f_prototype` (Start-of-combat pause, round effect present), `salvage` (official text: fight won
  through `flow.fight()`, loser's commodities transferred; asserted relative to the commodities held
  at the play, since the setup value is clamped to the faction limit at combat start),
  `crashlanding` (PDS shot with a hit pending that will destroy my last ship - a carrier so the
  orbiting infantry survives capacity; 1 infantry lands on wellon).
- Transactions/strategy: `blackmarketdealing` (played at an open transaction table; lasting effect
  present), `lieinwait` (3-player game; the two neighbors transact with the active player at the
  table, then I take `spy` and `plague` from their hands), `overrule` (Leadership primary resolved
  through `/strategy/primary-step`, +3 tactical tokens, `pending_strategy` cleared, strategy card
  not exhausted).
- PAX-only ids `dh2`, `dh3`, `dh4`: one parametrized scenario under the PAX content set
  (`Flow(..., pax=True)`), mirroring the official `dh1` scenario - the sustaining dreadnought is
  destroyed. (PAX variants of `salvage`/`overrule` share the official ids, already covered by the
  official scenarios above; the sweep keys on the id.)

Sweep/gate (run with `--write`, then the regenerated `docs/audit/**` restored uncommitted per
orchestrator instruction): `action_cards` untested **21 -> 0** (official) and **24 -> 0** (PAX) -
`### action_cards` no longer appears under `## Untested` in either content set. Gate row B at
measurement time: official `broken 0, untested 47`, PAX `broken 0, untested 69` (the drop beyond
the 21/24 action cards is parallel tickets' test additions in the same tree).

### Anti-vacuity

Test-only ticket (no production change to revert), so the play calls of two representative new
scenarios were temporarily commented out in this file and the tests run red, then restored green:

- `test_cripple_defenses_destroys_each_pds_on_the_chosen_planet` without the play:
  `assert {'pds': 2, 'infantry': 1} == {'infantry': 1}` (line 822) - FAILED as expected.
- `test_salvage_after_winning_takes_the_losers_commodities` without the play:
  `assert 2 == 0` on the loser's commodities (line 1126) - FAILED as expected.
- Restored: `2 passed` for the pair (-k cripple/salvage), then the full file green below.

### QA

- `uv run pytest -q tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
  tests/test_activity.py` - 186 passed (this run was before two docstring-only line wraps).
- `uv run pytest -q tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py`
  (final, after the wraps) - 48 passed.
- `uv run ruff check tests/factions/test_flows_action_cards.py` - no issues.
- `uv run mypy tests/factions/test_flows_action_cards.py` - no issues.
- `uv run python -m src.audit.compliance_sweep --write` and `uv run python -m src.audit.gate --write`
  - run for the counts above; regenerated reports restored with `git checkout` (not committed).

Changed files: `tests/factions/test_flows_action_cards.py`, this ticket. No findings for the
director: every card reached its window, played through the player route and produced its effect
and Activity entry; nothing needed a strict xfail.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (no `src/` touched; the counterstroke `na` status entry in
`tests/rulings_status.json` is untouched):

1. **BLOCKER fixed** - `tests/test_compliance_sweep.py::test_a_ruling_status_is_not_a_test` used
   `action_cards:counterstroke` as its ruling-status-only example, which the new counterstroke
   flow scenario legitimately covers. Replaced that key with `technologies:md_c1`, verified
   first: no `@covers` flow (`scenario_covers()`), sweep row `rulings_tested=False`,
   `severity=untested` - still only an `na` status, no test.
2. **Scuttle exact amount** - the `trade_goods > 0` assertion now asserts exactly 3 TG
   (Destroyer I cost 1 + Cruiser I cost 2 from assets `units`, per the card text).
3. **NITs** -
   - Black Market Dealings now completes a real transaction: partners are made neighbors
     (co-located ships), my side offers the `spy` action card, both sides ready; asserted the
     card changes hands and the blackmarket effect is consumed by the resolved deal.
   - Crash Landing now asserts the trigger state before the play (1 pending Space Cannon hit,
     target = me, covering my only ship, the carrier), lands the infantry, then resolves the
     pending hit via `/tactical/space-cannon/assign` (carrier destroyed, pending cleared,
     landed infantry remains).
   - `_pds_shot_at` deduplicated: `_pds_shot(flow, mine=None)` is parametrized (default the
     dreadnought for dh1/mjets1/dh2-4; crash landing passes carrier+2 infantry); the duplicate
     helper is deleted.

#### Anti-vacuity (attempt 2)

The three reworked plays were temporarily commented out in this file; all three tests failed at
their new assertions, then were restored green: scuttle `assert {'destroyer': 1, 'cruiser': 1}
== {}` (line 887), crash landing `assert 0 == 1` on the landed infantry (line 1152),
black market `assert 'action_cards:blackmarketdealing' in set()` (line 1192).

#### QA (attempt 2)

- `uv run pytest -q tests/factions/test_flows_action_cards.py tests/test_compliance_sweep.py`
  - 90 passed.
- `uv run ruff check tests/factions/test_flows_action_cards.py tests/test_compliance_sweep.py`
  - no issues.
- `uv run mypy tests/factions/test_flows_action_cards.py tests/test_compliance_sweep.py`
  - no issues.
- The `test_flow_coverage` failure about `agendas:absol_*` ids is the parallel T-0430 file, per
  the reviewer note - not touched here.

Changed files in attempt 2: `tests/factions/test_flows_action_cards.py`,
`tests/test_compliance_sweep.py` (one line), this ticket.
