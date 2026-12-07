---
id: T-0116
title: Code the 8 PAX mechs and 3 PAX breakthroughs
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Black Spectrum mechs and breakthroughs work by their PAX text, offers popping up for the player
and the bot, while an official game is unchanged: Ember Colossus (Muaat), Letani Behemoth (Arborec), Moll Terminus
(Mentak), Moyin's Ashes (Yin), Reclaimer (Winnu), Valkyrie Exoskeleton (Sardakk N'orr), Viper EX-23 (Firmament),
Viper Hollow (Obsidian); breakthroughs Archon's Gift (Xxcha), The Reaping (Obsidian), The Sowing (Firmament).

## Context

- Cards: bsp_muaat_mech, bsp_arborec_mech, bsp_mentak_mech, bsp_yin_mech, bsp_winnu_mech, bsp_sardakk_mech,
  bsp_firmament_mech, bsp_obsidian_mech; bsp_xxchabt, bsp_obsidianbt, bsp_firmamentbt. Mapping
  `assets/config/pax.json:289-306` (units), `:103-105` (breakthroughs); text in `assets/data/units/black_spectrum.json`
  and the PAX breakthroughs file vs `pok.json`, `te_units.json`, `te_breakthroughs.json`.
- Baseline: PAX hooks off until re-registered with `variant=` (`R67.md:197-204`, `pax.json:390`). Reuse official
  code through the variant registration.
- Rules `docs/rules/R67.md` §67.8 (write each card's PAX rule entry, point 1), `R62.md`. Rulings `C_units.md`,
  `R_mechs.md`, `R_breakthroughs.md`, `R_coexistence.md`, `F_muaat.md`, `F_arborec.md`, `F_mentak.md`, `F_yin.md`,
  `F_winnu.md`, `F_norr.md`/sardakk, `F_firmament.md`, `F_xxcha.md`, `F_ul.md:42-46` (template for a ground force
  that is also a structure).
- Rulings report (2026-12-05), reuse per card: Ember `muaat.py:381-400` (only on `STAR_FORGE_KEY`), `:343-378`
  (+ "or your flagship's ability"); Letani `arborec.py:170-201` (DEPLOY already PAX-gated `:114-131`), dock FORBID
  `:101` — PAX drops DEPLOY/Mitosis, unit is a structure + ground force, no dock, no transport (new gates;
  `units.structure_ground_forces` `ship_roles.py:182` runs the opposite direction); Moll `mentak.py:796-808`
  (planet → system scope, + "destroy structures → 2 TG"; `INVASION/END` ctx carries no destroyed structures,
  `invasion.py:202-205,700-746`); Moyin `yin.py:148-158,200-236`; Reclaimer `winnu.py:264-300`; Valkyrie
  `sardakk.py:144-153` (+ capacity exemption after space combat, + hit when destroyed, +1 infantry roll; no
  capacity hook point in `capacity.py`); Viper EX-23 `firmament.py:1009-1045` (+ DEPLOY at status end, player with
  no scored secrets, `game_state.py:804`); Viper Hollow `firmament.py:1052-1069` (text identical ⇒ inherit, empty
  delta); Archon's Gift `xxcha.py:636-639` (PAX: swap resource/influence of a planet when exhausting + free
  secondary while coexisting, `firmament.py:406`); The Reaping `firmament.py:1128-1148` (TG per control token on a
  plot); The Sowing `firmament.py:1106-1112` (timing start → end of status phase, new first sentence).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's fallbacks: Ember "flagship's ability" read with `F_muaat.md:84`, each mech places one
  (`F_muaat.md:67`); Moll "in this system" = space + every planet, one Pillage-style gain of 2 (`F_mentak.md:26,85`);
  Moyin "1 less influence" once per use (`F_yin.md:127-128`); Reclaimer infantry per Reclaimer (`F_winnu.md:59`);
  Viper DEPLOY coexistence (`R_coexistence.md:14,17`); The Reaping / The Sowing — no ruling: code the literal text
  and record the reading. A card with no reasonable analogue stays `text-only` (explain in `## Result`).
- Kit `tests/pax_kit.py`; Activity entries; flow scenarios per faction (`tests/factions/test_flows_<faction>.py`,
  guard `test_flow_coverage.py`).

## Steps

1. Faction hooks above - PAX registrations; new gates (Letani structure/ground force, Valkyrie capacity, Moll
   destroyed structures in the invasion ctx) as central points, not `if faction ==`.
2. `tests/test_pax_mechs_breakthroughs.py` (new) - one `PaxCardCase` per card; flow scenarios.
3. R62 / R67 PAX entries.

## Done when

- Coded cards show `coded`; official faction tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_mechs_breakthroughs.py tests/factions -k "muaat or arborec or mentak or yin or winnu or sardakk or firmament or obsidian or xxcha" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Unit upgrades (T-0112/T-0113), faction techs (T-0114), leaders, frontend.

## Result

Reworked from the Beam draft (`98c3eee6`, `d9c6161a`, `d30230e9`) by a Sonnet builder. Commits:
`1ab6ae9f` (code + tests + literal guard), `d47fea17` (API flows + R67 ?67.12), `b399f469` (catalogue
guard + a map-binding fix in a test). Nothing pushed.

### Per card: all 11 are `coded` (none `partial`)

| Card | Status | What the PAX version does (all numbers from the card text) |
|---|---|---|
| Ember Colossus | coded | Star Forge clause re-registered; the flagship's ACTION (The Inferno) now fires `FACTION_ABILITY_USED` and also triggers it |
| Letani Behemoth | coded | no space-dock production (any producer that counts as a dock), structure + ground force (`units.ground_force_structures`, read by capture), no transport off a planet (`movement.planet_cargo_forbidden`: pickup, route preview, retreat), never a structure for objectives |
| Moll Terminus | coded | sustain denial in the whole system; `INVASION/END` ctx built by `invasion.destroyed_structures` from the Establish Control results; 2 TG per qualifying planet |
| Moyin's Ashes | coded | discount on the combat planet, mech-for-infantry and mech-for-mech options, the official mech DEPLOY gated off under PAX |
| Reclaimer | coded | official trigger + infantry on legendary / Mecatol Rex |
| Valkyrie Exoskeleton | coded | capacity window after a space combat (`capacity.cargo_exempt`), hit on sustain and on destruction in ground combat, +1 to one infantry for the active player |
| Viper EX-23 | coded | official coexistence choice + DEPLOY at the end of the status phase (non-home planet, owner with no scored secret) |
| Viper Hollow | coded | official clause + readies the planet (the PAX text is NOT identical to the official one: "and ready it") |
| The Sowing | coded | end of the status phase: supply TG per shared scored secret, then up to 3 own TG; no "when you gain" clause |
| The Reaping | coded | 1 TG per control token of the defeated puppeted player on plot cards; harvest clause re-registered |
| Archon's Gift | coded | planet swap for spending and agenda votes (`payment.planet_swap`), free secondary while coexisting on that player's planet |

Defects of the draft fixed: Moll TG hardcoded -> `card_amounts`; `getattr(new_state, "control_changes")`
-> `invasion.destroyed_structures(inv)` (Establish Control results of this invasion only); whole-board
mech scan -> the planets of the invaded system; The Reaping used `len(plots.in_play)` -> `plots.token_count`;
The Sowing timing re-registered only moved the official hook -> the real PAX sentences; Viper Hollow was
declared "identical" but the PAX text adds "ready it"; Letani registered `structure_ground_forces`
(the opposite direction) -> new `units.ground_force_structures`; Valkyrie capacity predicate had no window
(now: space combat in the system, ships left, until the invasion/production step); Archon's Gift re-used the
spend-only flex for a text that says "when you exhaust a planet".

### Tests (all green)

- `tests/test_pax_mechs_breakthroughs.py` - 43 tests, each a `PaxCardCase` run in an official and a PAX
  game (or a plain assertion over the same run): `test_ember_colossus_flagship_ability`,
  `test_ember_colossus_star_forge_adjacent`, `test_letani_cannot_be_produced_by_a_space_dock`,
  `test_letani_cannot_be_transported_off_a_planet`, `test_letani_is_a_structure_and_a_ground_force`,
  `test_letani_is_not_a_structure_for_scoring_objectives`,
  `test_moll_terminus_trade_goods_for_destroyed_structures`,
  `test_moll_terminus_needs_a_destroyed_structure_on_its_planet`,
  `test_moll_terminus_denies_sustain_damage_in_the_whole_system`, five `test_moyin_ashes_*`,
  `test_reclaimer_infantry_on_mecatol_rex`, `..._on_a_legendary_planet`,
  `..._offers_no_infantry_on_an_ordinary_planet`, `test_valkyrie_hit_when_destroyed`,
  `test_valkyrie_hit_after_sustain_damage`, `test_valkyrie_gives_the_active_player_an_infantry_bonus`,
  `test_valkyrie_does_not_count_against_capacity_after_space_combat`,
  `test_viper_ex23_deploys_into_coexistence_at_the_end_of_the_status_phase`,
  `test_viper_ex23_deploy_targets_exclude_home_planets_and_players_with_secrets`,
  `test_viper_hollow_readies_the_planet_it_takes`, `test_the_sowing_*` (2), `test_the_reaping_*` (3),
  `test_archons_gift_*` (4), and `test_no_card_of_the_batch_is_partial[11 keys]`. Acts drive
  `faction_components.play`, `production.produce`, `movement.move_fleet`, the invasion steps +
  `clear_invasion`, `battle.start_combat`, `tactical.end_tactical_action`, `turn_flow.next_round`, `_fight`
  and `unit_ops.remove_units`; the Valkyrie sustain / space-combat-end clauses and the Reaping win
  fire the combat events the engine fires (the convention of `tests/factions`).
- API flows (`tests/factions/test_flows_<faction>.py`): `test_pax_ember_colossus_answers_the_flagship_ability`,
  `test_pax_moyin_ashes_discount_and_deploy_options`, `test_pax_moyin_ashes_replaces_a_mech_with_a_mech`,
  `test_pax_reclaimer_places_an_infantry_on_mecatol_rex`,
  `test_pax_status_phase_end_viper_deploy_and_sowing`, `test_pax_moll_terminus_pays_for_destroyed_structures`,
  `test_pax_letani_behemoth_cannot_be_transported`, `test_pax_valkyrie_stays_on_the_ships_after_the_space_combat`.
  Only `units:muaat_mech`, `units:winnu_mech`, `units:firmament_mech`, `breakthroughs:firmamentbt` are
  `@covers` (the guard accepts only components that are interactive in the official game).
- Guards: `tests/test_pax_literal_guard.py` (`_T0116` table), `tests/test_pax_catalogue_guard.py`
  (winnu / yin listed as direct gate callers).

### QA (run in this session)

- `uv run pytest -q -n auto tests/test_pax_mechs_breakthroughs.py tests/factions tests/test_pax_literal_guard.py
  tests/test_activity.py tests/test_no_hardcoded_data_guard.py -k "muaat or ... or coverage"` - 644 passed
  after the Yin helper fix.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **8579 passed, 112 skipped** (twice;
  the first run found the catalogue guard and an adjacency-binding flake in my own test, both fixed).
- `uv run ruff check src tests` - clean. `uv run mypy src tests` - clean (778 files).
- Skipped: `tests/engine` (slow, out of the ticket QA); `src.audit.pax_coverage --write` (the ticket
  forbids committing `docs/PAX_COVERAGE.md`; the orchestrator regenerates it). The coverage status of the
  11 cards is pinned by `test_no_card_of_the_batch_is_partial`.
- Guards on a clean checkout of `b399f469` (git worktree): literal guard, flow coverage, catalogue guard, `test_pax_mechs_breakthroughs`, activity, hardcoded-data guard, `test_tickets` - 1369 passed.

### Other builders' commits swept up hunks of this ticket

`ec4376df` (T-0125) committed my `card_amounts.py` block and `57432178` (T-0128 re-review) committed my
`movement.py` / `retreat`-side gate hunk before `rules_hooks.py` had the new points, so those two HEADs
referenced `POINT_MOVEMENT_PLANET_CARGO_FORBIDDEN` before it existed (a code path only reached by a
mech move; no guard saw it). `1ab6ae9f` completes them; nothing was rewritten.

### Open questions

None blocking. See `## Decisions for review`.

## Decisions for review

1. **Moll Terminus "destroy structures on this planet"** counts structures removed when the attacker
   takes the planet (Establish Control, R_invasion 5.1). A Letani Behemoth (a structure too) killed in
   the ground combat is NOT counted: ground-combat losses are not tracked per planet and no ruling
   treats a destroyed ground-force structure there. One gain of 2 per planet whose Moll qualifies
   (F_mentak.md:26).
2. **Moyin's Ashes "1 less influence"** is applied once per use when the Yin has a Moyin's Ashes ON the
   combat planet ("on this planet"); the mech-for-mech option makes Indoctrination possible against an
   opponent with only mechs (the official F_yin.md:10 ruling belongs to the official card).
3. **Valkyrie +1 to "1 infantry in this system"**: one infantry per system, several Valkyries do not
   add a second infantry (the card names one; `POINT_COMBAT_SINGLE_UNIT_BONUS` is per unit type).
4. **Valkyrie capacity window** ends when the invasion step is closed or the production step starts, and
   it needs ships of the owner in the system. A system with no invasion keeps the mech until the action
   leaves the combat step (the next capacity check removes it).
5. **Valkyrie hit when destroyed** is added only while a hit assignment is running
   (`battle.add_combat_hits` needs the ASSIGN step); a Valkyrie destroyed by an effect outside the
   assignment (e.g. an action card) produces no hit.
6. **Archon's Gift swap**: the larger of the two values is used automatically for spending and votes
   (the swap can only help; "Auto" is allowed for spending, and the vote value is a derived number, not a
   decision). Other readers of a planet's values (effects that count influence without exhausting) are
   unchanged.
7. **The Sowing "another player has also scored"** = the same secret objective card in the scored list
   of another player (cards can be scored twice only through the Firmament/Obsidian effects).
8. **Letani Behemoth "cannot be produced by Space Docks"** is a FORBID on every producer that counts as a
   space dock (`unit_catalog.is_space_dock`); the Letani's own PRODUCTION 2 and every other producer can
   still produce it. The card's data PRODUCTION/PLANETARY SHIELD values are used as printed.
9. Yin `_indoctrination_types(state, player)` keeps working without a combat (official tests); the cost
   and the targets are exact only with the combat.

## Review (2026-12-07, independent `reviewer`)

No blockers; PAX gating, central points and the INVASION/END ctx hold up (1853 targeted tests green at `b399f469`).
**User decision 2026-12-07 (overrides decision 1 above):** a Letani Behemoth (a structure) destroyed in the ground
combat on that planet counts for Moll Terminus — any structure the Mentak player destroys on the planet during
that invasion, ground combat included; still one gain of 2 TG per planet.

Fix round:

1. Should-fix: `hooks/factions/mentak.py` ~1160 — PAX Moll sustain denial scans only planets; a Moll in the space
   area must count too (scan space + planets like `sardakk.py` `_valkyries_in` / `muaat.py` `_colossi`).
   Update the `battle_units.py` ~449 docstring and R67 §67.12 wording; add a test with the Moll in space.
2. Should-fix: the user decision above — count Letani Behemoths destroyed in the ground combat on that planet
   (`ship_roles.ground_force_structures`); test with a real ground combat; rewrite decision 1 in R67 §67.12.
3. Should-fix: `tests/test_pax_mechs_breakthroughs.py` ~1034 — the Viper Hollow "ready it" test uses an illegal
   state (p1 exhausted marker on a planet p2 owns). Use a legal state; if control transfer already readies the
   planet, say so in R67 §67.12 and keep the call only if it changes something.
4. Nit: `tests/test_pax_literal_guard.py` — the T-0116 bumps in `_ALLOWED` (arborec, firmament, mentak, winnu,
   xxchabt, yin) contradict `_T0116`; keep one correct number per key. Also fix the pre-existing red
   `winnu.py 'lgf'` x3→x4 (from `cc733d9b`).
5. Nit: `ship_roles.py` ~194 stale docstring (only `capture.capturable` reads it).
6. Nit: `"black_spectrum"` literals in `firmament.py` ~1144 and `muaat.py` ~974 → `variants.BLACK_SPECTRUM`.
7. Nit: note at `game_events.FACTION_ABILITY_USED` that a flagship/unit ACTION also emits it (The Inferno), so
   listeners filter by `ability`.
8. Nit: R67 §67.12 decision 2 — justify by the explicit PAX text, not by `F_yin.md:10`.
9. Follow-up, not in this round: end-to-end ground-combat test for the Valkyrie "destroyed ⇒ hit" clause.

### Attempt 2 — fix round

Status: `review`. Items 1–8 done; item 9 stays a follow-up. Not committed.

Changed files:

- `src/core/hooks/factions/mentak.py` — PAX Moll deny scans the space area too; docstring says so.
- `src/core/battle.py` — `close_combat` now stores the ground combat's per-type `losses` in
  `invasion.combat_results[planet]` (the only place a closed combat's log is still readable; a
  neighbour of `invasion.py`, not in the original list — item 2 needed it).
- `src/core/invasion.py` — `destroyed_structures(state, inv)` also merges the ground-combat losses
  that are structures (`ship_roles.ground_force_structures`), so a Letani Behemoth killed in the
  combat counts for the `INVASION/END` ctx.
- `src/core/hooks/factions/firmament.py` — Viper Hollow PAX drops the redundant `ready_planets`;
  `"black_spectrum"` → `variants.BLACK_SPECTRUM` (The Reaping).
- `src/core/hooks/factions/muaat.py` — `"black_spectrum"` → `variants.BLACK_SPECTRUM`.
- `src/core/ship_roles.py` — `ground_force_structures` docstring: the two real readers
  (`capture.capturable`, `invasion.destroyed_structures`).
- `src/core/battle_units.py` — `sustain_denied` docstring: Moll denies in the whole system, also
  from the space area.
- `src/core/game_events.py` — comment at `FACTION_ABILITY_USED`: a flagship/unit ACTION (The
  Inferno) emits it too, so listeners filter by `ability`; the catalog text is unchanged.
- `tests/test_pax_mechs_breakthroughs.py` — new `test_moll_terminus_in_space_denies_sustain_damage_in_the_system`
  and `test_moll_terminus_counts_a_letani_destroyed_in_ground_combat` (real ground combat, p2
  Arborec, the Moll is never hit); Viper Hollow test rebuilt on a legal state (p2 owns and has
  exhausted lodor) and asserts both games ready the planet.
- `tests/test_pax_literal_guard.py` — removed the six `_ALLOWED` entries superseded by `_T0116`
  (arborec, firmament, mentak, winnu, xxchabt, yin), one number per key; `winnu.py
  lazax_gate_folding_action lgf` 3 → 4.
- `docs/rules/R67.md` §67.12 — Moll (space Moll + ground-combat Letani, user decision
  2026-12-07), Moyin's Ashes (justified by the PAX text, no official ruling), Viper Hollow (control
  transfer already readies).

QA (run in this session):

- `uv run pytest -q tests/test_pax_mechs_breakthroughs.py tests/factions/test_mentak.py
  tests/factions/test_flows_mentak.py tests/factions/test_arborec.py` — **102 passed**.
- Neighbour sweep: `tests/test_invasion.py tests/test_coexistence.py
  tests/factions/test_firmament.py tests/rulings_general/test_rulings_r_abilities_coex.py
  tests/factions/test_rulings_titans.py tests/test_activity.py` — **198 passed**.
- `uv run ruff check <changed files>` — clean; `uv run mypy <changed files>` — clean.
- `tests/test_pax_literal_guard.py` — 11 passed, 1 failed only on other lanes' uncommitted work
  (`agendas_pax_4.py` T-0126, `mentak.py:_place_sleepers` T-0172). Every T-0116 entry and the
  winnu `lgf` count match.

Skipped: full suite / `tests/engine` / the full `ruff src tests` + `mypy src tests` — the
orchestrator runs them at the end.

Open question (not blocking): the ground-combat merge reads the combat log, i.e. units destroyed
by hit assignment. A ground-force structure removed by a bespoke effect outside that assignment
would not be counted; no such effect exists in the batch, so it is not coded.

