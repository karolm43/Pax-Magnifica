---
id: T-0241
title: PAX The Silver Flame and Metali Void Armaments - the user's new texts
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game: The Silver Flame is purged only on a 10; on a failure its owner's home system is purged, the card
lies next to the game board (nobody owns it, it cannot be traded or used again), the player cannot score public
objectives except while they control a planet in a player's home system. Metali Void Armaments gets a second
ability: at the start of a round of space combat its owner may purge it to roll 1 die per system with no planets and
no frontier token; each 3-10 is a hit the opponent assigns to their non-fighter ships, and hits the opponent cannot
assign go to the owner's non-fighter ships.

## Context

- User decisions (final): `docs/rules_pax/audit_2026-12-08/DECISIONS.md` section "New PAX relic texts" (exact card
  texts). Further answers 2026-12-08: excess hits = hits the opponent cannot assign because none of their non-fighter
  ships is left to take them (they assign normally, SUSTAIN DAMAGE allowed); if they have none at the start, every
  hit goes to the owner's non-fighter ships. "A player's home system" = any player's; coexistence counts as control
  like the existing scoring rule (`src/core/objectives.py:338-344`). The permission lasts the rest of the game;
  secret objectives are unaffected.
- Rulings report (2026-12-08): variant wiring `assets/config/pax.json:5-12, 195-218, 337-339, 393-397`
  (`inherit_official` keeps official hooks and registers only a delta), `src/core/variants.py`; precedent for a TE
  relic errata: `assets/data/relics/black_spectrum.json:26-49` (`bsp_heartofixth`, `bsp_lightrailordnance`). Put
  the two entries there (`source: black_spectrum`), text = the user's full text, map them to `thesilverflame` /
  `metalivoidarmaments`. Silver Flame keeps the official hooks only where they still hold (its ACTION changes: purge
  only on 10).
- Rulings: `docs/rules_tirules/C_relics.md:64-65, 115-119` (Saar/Nomadic exception, The Fracture always enters play,
  0 = 10), `C_objectives.md:29-36` (Become a Martyr), `R_purge.md:8-12`, `R_space_combat.md:12-13, 40-42, 48-49`
  (round 1 shares the start-of-combat window; start-of-round abilities resolve before AFB).
- Engine: Silver Flame `src/core/hooks/relics_actions.py:591-627`, public-objective block `src/core/objectives.py:316-335,
  439-440, 652-656`, `rules_hooks.py:463-464`, Saar permit `hooks/factions/saar.py:298-303`. Armaments
  `src/core/hooks/relics_combat.py:85-119`; round-start window `src/core/battle.py:2550-2570`,
  `add_round_start_hits` `battle.py:301-316`, precedent `hooks/factions/bastion.py:446-476`. System count: reuse
  `empyrean.planetless_systems` (`hooks/factions/empyrean.py:149-154`) + `not system.frontier_token`; real tiles only
  (no hyperlanes); destroyed planets count as absent.
- "Next to the game board": a new place for the card (not hand, not purged deck) - a state field or deck zone the
  web-data shows; the blocked player is visible in the UI (component chip next to the board or on the player panel).
- Points: append `C_relics/the-silver-flame/3` and `C_relics/metali-void-armaments/3` (`[U]`, `src: card relics/<id>;
  user 2026-12-08`) to `docs/rules_pax/C_relics.md`; statuses in `tests/pax_rulings_status.json`.

## Steps

1. Asset entries + `pax.json` mapping (`inherit_official` where right).
2. Silver Flame PAX ACTION: 10 → VP + purge; else home purge, Fracture, card next to the board, public scoring
   allowed while controlling a planet in a player's home system.
3. Armaments PAX: optional round-start offer (generic offer window), roll count, hits to opponent's non-fighter ships,
   excess to owner's non-fighter ships; dice on the 3D stage via the existing roll recipe (`dice.record_table_roll` or
   the combat roll path); Activity line.
4. Tests: Silver Flame 10 / non-10 / scoring with and without a planet in another home system / official card
   unchanged; Armaments count with frontier tokens, hits, excess, opponent with no non-fighter ships, decline; API
   flows; bot answers the offer (`tests/engine/test_legal_windows.py`).

## Done when

- Both cards behave as the user's texts in a PAX game; official games unchanged.

## QA

```bash
uv run pytest -q tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_objective_rulings.py tests/test_battle.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run python -m src.audit
uv run ruff check src/core
uv run mypy src/core
```

## Out of scope

- Metali Void Shielding (T-0242), `frontend/**` beyond the generic offer window and existing chips.

## Result

Status: review. Both PAX texts are coded, the official game is unchanged. The review findings of
2026-12-08 are fixed (round-1 timing, the central home rule, the three extra tests, §59.6), and a
purged relic now withdraws its pending offers at the central purge point.

### Changed files

- `assets/data/relics/black_spectrum.json` — `bsp_thesilverflame`, `bsp_metalivoidarmaments`
  (`homebrewReplacesID`, user text).
- `assets/config/pax.json` — both entries in `cards.relics`; `bsp_metalivoidarmaments` in
  `inherit_official.relics` (official AFB kept, the new barrage as the delta).
- `src/core/hooks/relics_pax_b.py` — Silver Flame PAX tradable hook + ACTION (purge only on 10;
  else home purge, `relics.place_out_of_play` next to the board, permanent scoring effect) and
  the conditional `objectives.ignore_home_control` PERMIT; Metali Void Armaments: the offer is
  registered twice with disjoint conditions - `COMBAT/START` in round 1 (the start-of-combat
  window, BEFORE ANTI-FIGHTER BARRAGE, R_space_combat 11-12/48) and `COMBAT_ROUND/START` from
  round 2 on. One body: die per planetless, frontier-free real system, 3-10 hits, excess to the
  owner.
- `src/core/objectives.py` — `controls_planet_in_players_home` now uses the CENTRAL home rule
  (`board_graph.home_positions`: seat slot or faction home tile, eliminated players included)
  and every planet of such a system (`system_planets.planets_of_system`, added planets too);
  off-board homes (Ghost/Crimson) contribute their faction home planets through
  `GameState.offboard_planets`. `controls_home_planets` docstring.
- `src/core/battle.py` — `add_round_start_hits(..., only=, label=)` so round-start hits can be
  directed at non-fighter ships ("if able").
- `src/core/triggers.py` — new `withdraw_component_offers(state, component_key, *, existing)`:
  removes pending offers whose hook belongs to a component that left the play area (matched by
  `hook_component_key`, so `relics:<id>` covers both the PAX purge and the kept official AFB
  offer), advances the REACTION queue of a responder whose last offer went away, and keeps the
  offers the caller's own action creates (``existing`` = the ids pending before it).
- `src/core/relics.py` — `purge_relic` withdraws the purged card's pending offers through that
  central point (snapshot before the loss effects, so The Obsidian's loss-discard offer survives).
- `docs/rules_pax/C_relics.md` — `[U]` points `/3` for both sections (off-board homes, any
  planet of a home system).
- `docs/rules/R59.md` — §59.6 stale "not implemented" sentence replaced (all three items are
  coded); §59.11 with the engine readings, the round-1 window and the central home rule; §59.10
  intro notes the `inherit_official` exception.
- `docs/PAX_LORE_AUDIT.md` — regenerated (`scripts/gen_lore_template.py --write --pax`).
- `tests/test_relics.py` — PAX unit tests (10 / non-10 / placed card not tradable and not
  usable via `relic_actions.usable` / scoring with and without a planet in a home system /
  any planet of a home system (added planet) / off-board Ghost home / destroyed planet counts as
  absent / frontier token excluded / excess / no opponent non-fighter ships / excess lost
  without owner non-fighter ships / SUSTAIN DAMAGE capacity + a legal dreadnought assignment /
  decline / official card unchanged / round 1 before AFB, both Armaments offers present and none
  left after the purge / round 1 with a fatal AFB), the PAX
  relic API flow (`placedRelics` in web-data) and the `POST /offers/accept` scenario for the
  Armaments start-of-combat offer (also asserting `/offers` is empty after the purge).
- `tests/engine/test_legal_windows.py` — the bot has an accepted answer to the round-1 offer.
- `tests/test_pax_literal_guard.py` — classified the new replaced-id reads (two registrations).
- `tests/test_pax_coverage.py`, `tests/test_pax_errata_inherit.py` — two relics moved from
  "official row" to errata (row count unchanged), the inherit list gained the relic entry.
- `tests/pax_rulings_status.json` — `covered-by-flow` for `the-silver-flame/3` and
  `metali-void-armaments/3`.
- `tests/test_relics.py` import line: `CombatStep` added for the new round-1 assertions (the
  file also carries hunks from parallel tickets, which are left untouched).

The "next to the board" place is the existing `player.placed_relics` (web-data `placedRelics`,
the Luxarch Treatise mechanism) — no new API field was needed.

### QA (run in this session, final state)

- `uv run pytest -q tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_objective_rulings.py tests/test_battle.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py tests/engine/test_legal_windows.py` — **364 passed, 1 failed**: `test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count` on T-0240's `technologies_pax.py:<module> 'x89c4'` (expected x3, found x2) - a parallel ticket's in-flight count. Both of this ticket's ids match their entries (`[]` mismatched); re-run when T-0240 lands.
- `uv run pytest -q tests/test_relics.py` (alone) — all green, including the Obsidian loss-effect
  tests; `tests/test_triggers.py`, `tests/test_offers.py`, `tests/test_pax_relics_b.py` and
  `tests/factions/test_flows_absol.py` re-run after the `existing` snapshot fix — **297 passed**
  (one T-0246 test failed once while that session edited it, then passed).
- `uv run python -m src.audit` — `Wynik: OK`.
- `uv run ruff check src/core` — clean.
- `uv run mypy src/core` — clean.
- Targeted `ruff`/`mypy` on `tests/test_relics.py`, `tests/engine/test_legal_windows.py`,
  `tests/test_pax_literal_guard.py`, `src/core/objectives.py`,
  `src/core/hooks/relics_pax_b.py`, `src/core/battle.py` — clean.
- Extra (manifest guards + lore sync): `pytest tests/test_pax_coverage.py
  tests/test_pax_errata_inherit.py tests/test_pax_catalogue_guard.py tests/test_pax_relics_b.py
  tests/test_gen_lore_template.py` — 1654+ passed.
- Broad run `pytest -q -n auto --dist worksteal --ignore=tests/engine` — **9217 passed, 7 failed,
  112 skipped**, taken BEFORE the `existing` snapshot fix: the four Obsidian/X-89 flow failures in
  it exposed that the first version also withdrew the loss effect's own offer (The Obsidian's
  discard choice); `existing` (ids pending before the purge) fixed it and the targeted re-run of
  those files is green. The remaining failures are parallel tickets' work:
  `sigma_forgotten` card-text sync (T-0246, twice), and T-0239's
  `C_agendas/anti-intellectual-revolution/4` in the ruling guard. None touches this ticket's
  files; re-run when the parallel blocks land.

### Anti-vacuity

1. Silver Flame variant disabled (`_SILVER_FLAME = "disabled-for-anti-vacuity"`):
   `test_silver_flame_pax_ten_purges_the_card_and_gives_a_point` failed at
   `assert implemented` (`assert False`); `test_silver_flame_pax_failure_places_the_card_next_to_the_board`
   failed at `assert transaction.tradable_relics(...) == []`; the game-data endpoint test failed too.
   Restored → all green.
2. Scoring PERMIT disabled (hook registered with a dead variant):
   `test_silver_flame_pax_scoring_needs_a_planet_in_a_home_system` failed at
   `assert objectives.controls_home_planets(...) is True` (`assert False is True`). Restored → green.
3. Armaments delta disabled (`_ARMAMENTS = "disabled-for-anti-vacuity"`): the round-start tests
   failed at `assert [offer.player_id for offer in state.pending_offers] == ["p1"]`
   (`assert [] == ['p1']`). Restored → green.
4. Excess-to-owner forced to 0: `test_armaments_pax_rolls_one_die_per_planetless_system` failed at
   `assert accepted.active_combat.pending_hits == {"p2": 1, "p1": 2}`
   (`assert {'p2': 1} == {'p2': 1, 'p1': 2}`). Restored → green.
5. Frontier filter dropped: `test_armaments_pax_skips_a_system_with_a_frontier_token` failed at
   `assert accepted.table_roll["dice"] == [3, 3]` (`assert [3, 3, 3] == [3, 3]`). Restored → green.
6. Round-1 condition forced to `False`: both `test_armaments_pax_round_one_*` tests, the
   `/offers/accept` API test and the engine bot test failed (no "purge" offer at all:
   `StopIteration` in `_purge_offer`; the engine test found no accepted action). Restored → green.
7. Off-board-home branch disabled: `test_silver_flame_pax_scoring_counts_an_off_board_home` failed
   at `assert objectives.controls_home_planets(...) is True` (`assert False is True`).
   Restored → green.
8. SUSTAIN DAMAGE ignored in the capacity (`sum(unit.count)`): 
   `test_armaments_pax_sustain_damage_is_counted_for_the_opponent` failed at
   `assert combat.pending_hits == {"p2": 2, "p1": 1}` (`assert {'p2': 1, 'p1': 2} == ...`).
   Restored → green.
9. Home-system planets dropped from the helper: `test_silver_flame_pax_scoring_needs_a_planet_in_a_home_system`
   and `test_silver_flame_pax_scoring_accepts_any_planet_of_a_home_system` both failed at the
   permission assertion. Restored → green.
10. The purge withdrawal disabled (`purge_relic` without `withdraw_component_offers`):
    `test_armaments_pax_round_one_offer_comes_before_afb` failed at
    `assert accepted.pending_offers == []` (the AFB `PendingOffer` stayed) and the
    `/offers/accept` API test failed at `assert offers_after == []`. Restored → green.
    The broad run then caught the opposite over-reach (The Obsidian's loss-discard offer was
    withdrawn too); the `existing` snapshot fix keeps it, and
    `tests/test_pax_relics_b.py::test_obsidian_*` + `tests/factions/test_flows_absol.py::test_obsidian_*`
    are green.

### Skipped

- Full `tests/engine/` simulation suite (slow multi-round fuzz) — untouched by the targeted run;
  the required engine file passed.
- Frontend QA — no `frontend/**` production file changed (the generated `paxLore.ts` came out
  byte-identical; only `docs/PAX_LORE_AUDIT.md` changed).

### Open questions

- None. The only judgement call: the Armaments offer is announced in every round of space combat
  the owner takes part in, even when no planetless system exists (accepting then purges for no
  dice — rules-legal, the bot is free to decline). In round 1 both Armaments abilities are offered
  in the same window; purging the card withdraws its still-pending official AFB offer at the
  central relic purge (a purged card leaves no live offer), so the combat cannot stall on it.


