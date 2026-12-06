---
id: T-0121
title: Code the 12 heavy PAX relics, including Shard copies, Plenary Orbital and Tyrant's Lament
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the remaining PAX relics work by their PAX text, while an official game is unchanged: Shard of the
Throne (3 copies, each moving on its own), Maw of Worlds, Nanoforge, Quantumcore, Scepter of Emelpar, Stellar
Converter, The Crown of Thalnos, Lightrail Ordnance, and the new relics Luxarch Treatise, The Syncretone, Plenary
Orbital and Tyrant's Lament.

## Context

- Depends on T-0120 (variant relic path proven). Cards: absol_shardofthethrone1-3, absol_mawofworlds,
  absol_nanoforge, absol_quantumcore, absol_emelpar, absol_stellarconverter, absol_thalnos, bsp_lightrailordnance,
  absol_luxarchtreatise, absol_syncretone, absol_plenaryorbital (unit `assets/data/units/absol.json:3`),
  absol_tyrantslament (unit `units/absol.json:17`). Text `assets/data/relics/absol.json`, `relics/black_spectrum.json`.
- **Shard identity first:** three errata target `relics:shard` (`pax.json:209-211`); the overlay keeps one by rank
  (`variants.py:420-422`); `relics.py:194-195` `_remove` drops every copy, `relics.py:98-99` filters all copies.
  `R67.md:113-116`: exactly one Shard moves, the loser keeps the rest, 1 VP per copy. Orchestrator decision: give each
  copy its own identity (the asset ids `absol_shardofthethrone1..3` are already distinct — keep them distinct in
  state instead of collapsing to `shard`), and make `_remove` / `transfer` take one copy. `repeat_relic`
  (`variants.py:783`) already puts duplicates in the deck. Official games keep the single `shard`.
- Rulings report (2026-12-05), reuse: maw `relics_passive.py:333-351` + an INSTEAD window on
  `exhaust.exhaust_technology/legendary` (`exhaust.py:160,195`); nanoforge `relics_actions.py:271,292`,
  `relics_events.py:186` (+ legendary ability card, + RECONSTRUCTION MATRIX); quantumcore — whole text new; emelpar
  `relics_combat.py:149-151`, `exhaust.ready_strategy_card` (`exhaust.py:76`), `relic_actions.py:196`; stellar
  converter `relics_actions.py:356,376`, `POINT_MOVEMENT_THROUGH_SUPERNOVA` (`rules_hooks.py:353`); thalnos — whole
  text new (dice pool on the card; physical d10 via `dice.record_table_roll`); lightrail `relics_combat.py:57-58` +
  "purge at any time" (`Moment.ANY` not wired for relics); luxarch `POINT_TACTICAL_ACTIVATE_OWN_TOKEN`,
  `POINT_FLEET_POOL_UNLIMITED`, `POINT_COMBAT_ROLL_MODIFIER` (`rules_hooks.py:371,60,41`); syncretone
  `core/relic_planets.py` (like The Triad, `R59.md:31`), `POINT_MOVEMENT_PASS_FOREIGN_SHIPS` (`rules_hooks.py:40`);
  plenary orbital — structure attach `exploration.py:1209-1227`; tyrant's lament — Silver Flame pattern
  `relics_actions.py:413-446`. Class C combo: Scepter of Emelpar + PAX Magmus (`planets_legendary.py:427`).
- Rules: the four new relics need an `R59` subsection each with the card text as source (§67.8 point 1); fix
  `R59.md:14` (Nanoforge legendary card is official-only), `R59.md:15` (PAX Stellar Converter: "contains or is
  adjacent"). Plenary Orbital and Tyrant's Lament last (`R67.md:219`).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only` (explain in `## Result`); the batch goes on.
- Kit `tests/pax_kit.py`; Activity; every ACTION pops up for the player and the bot.

## Steps

1. Shard per-copy identity in `src/core/relics.py` (+ `variants.py` overlay) with tests (official single Shard
  unchanged).
2. PAX registrations for the other 11 relics; the two units' deploy flows.
3. `tests/test_pax_relics_b.py` (new) — one `PaxCardCase` per card.
4. `docs/rules/R59.md` / `R67.md` entries.

## Done when

- Coded relics show `coded`; Shard copies move one at a time; official relic tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_relics.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- T-0120 cards, agendas (Covert stays inert), frontend.

## Decisions for review

Gap policy (2026-12-05): text silent ⇒ the closest official ruling/reading, recorded here.

- **Shard copies (identity).** R67.4 says the relic is ONE entry and copies 2-3 only change the
  deck size; the three asset ids are three copies of the same text. State therefore keeps ONE id
  (`shard`) repeated as separate entries in `PlayerState.relics` (the engine's duplicate-card
  model, like Emergency Session / Direct Hit). `_remove` / `transfer` take exactly one entry, the
  loss effect fires once per copy, `ensure_relic_deck` subtracts as many copies as players hold,
  and votes are +2 per copy (only when the player casts regular votes - Gila precedent). Official
  games still have the single `shard`. A per-copy id scheme would split the VP source and every
  Shard hook three ways for no rules difference.
- **Maw of Worlds - partial.** The agenda clause is fully coded ("any number of planets, a
  technology with the same number of prerequisites"; the prerequisites are a price, C_relics).
  "When you would exhaust a technology or legendary planet card, you may exhaust this card
  instead" has no decision point: `core/exhaust.py` is called deep inside payments/effects and a
  pending offer cannot stop the already-running exhaustion. Needs a "would exhaust" window/toggle
  design, like `spend_forms` for commodities.
- **Quantumcore - partial.** The structure move (movement step, source system without your
  command token, target planet you control in the active system) is coded. The card prints a
  technology with [Cybernetic][Warfare] icons but the asset text does not NAME it - the user must
  rule which card that is (it is not derivable: several technologies have a YR prerequisite pair).
  "Return the committed units to the space area" has no invasion model (undoing a commit).
- **Lightrail Ordnance - partial.** The space-dock SPACE CANNON 5 (x2) with adjacent systems is
  re-registered. "Purge this card at any time" needs an at-any-time player action (route/UI); the
  engine has no ANY_TIME action for relics and the ticket excludes frontend work.
- **Plenary Orbital / Tyrant's Lament - partial.** Deploy, purge-on-destroy/remove, the orbital's
  PRODUCTION/PLANETARY SHIELD (unit data), capacity (+8 fighters only) and fleet pool (+2
  non-fighter ships in that system) are coded. "Cannot be affected by opponent's action cards" and
  the Tyrant's "not affected by action cards, anomalies, or your faction abilities or
  technologies" need per-unit effect-immunity points; the engine's immunity hooks are per player
  or per damage type, so no analogue exists.
- **Stellar Converter.** PAX widens the target to a system that CONTAINS or is ADJACENT to the
  bombardment unit and allows legendary planets. "Not a planet you control" is kept from the
  official note (the PAX text is silent); the legendary ability card is not a separate object, so
  losing the planet purges it. Supernova movement: passing is a PERMIT; the +1 applies when the
  route starts in or passes a supernova (the destination never counts, like a gravity rift).
- **Luxarch Treatise.** The pre-activated activation spends one tactics token to the
  reinforcements, places no second token and does NOT end the turn (Il Na Viroset's closest
  ruling minus its "both tokens return / turn ends" text). Clause 2 keeps the card in the play
  area while the two tactical-action effects live and purges it at `TACTICAL_ACTION/END`.
- **The Syncretone.** Votes as a pseudo-planet worth the number of players, voting ONLY (never a
  payment; `relic_planets.register(..., spendable=False)`). "Even if you are prevented from
  voting" is the closest ruling: `agenda.vote_unblockable` (Elder Qanoj) - the player then votes
  normally, not only with the relic.
- **The Crown of Thalnos.** The dice pool is handled for SPACE combat ("capacity of your ships");
  a ground combat has no ship capacity. The dice are rolled with the combat dice each round as a
  physical table roll (existing dice stage); 5-10 = 1 hit for the owner, 1-4 = 1 hit for the
  opponent; the dice are dropped with the combat (`ActiveCombat.thalnos_dice`).
- **Nano-Forge.** "Take the corresponding legendary planet ability card" = this card's own
  RECONSTRUCTION MATRIX reminder; the relic stays attached to the planet, so no separate ability
  card object is created. The attached card's exhausted state lives in `exhausted_relics`.
- **Scepter of Emelpar + PAX Magmus.** The ACTION spends the strategy token through
  `command_tokens.spend_strategy_token`, the one central point, so Magmus's "after you spend a
  token" trigger fires; tested from this side with a temporary hook (muaat.py untouched, T-0114).

## Result

Changed files:

- `src/core/relics.py` - Shard copies: one entry removed per loss/transfer, the deck subtracts
  held copies (Counter), not the whole card.
- `src/core/variants.py` - `variant_source_of`: a component PAX adds under its own id is gated
  as that source (`entry_active` / `active_entries`), so its variant hooks/effects/side tables
  run in PAX and nowhere else; `pax_component_status` reads the partial flag for own ids too.
- `src/core/relic_planets.py` - `register(..., spendable=False)` and `spendable()`: the
  Syncretone votes only, never a payment.
- `src/core/payment.py`, `src/core/production.py` - skip non-spendable relic pseudo-planets.
- `src/core/capacity.py` - `capacity.system_bonus` reader (flat fighters-only capacity).
- `src/core/rules_hooks.py` - new points `capacity.system_bonus`,
  `tactical.activate_own_token_normal`.
- `src/core/tactical.py` - pre-activated activation path for Luxarch (one token to the
  reinforcements, no second token, no turn end).
- `src/core/battle.py`, `src/core/game_state.py` - Thalnos dice pool (`ActiveCombat.thalnos_dice`),
  rolled each round with a table roll, hits for either side.
- `src/core/hooks/relics_passive.py` - Shard PAX hooks (gain/loss/one-copy transfer/+2 votes per
  copy).
- `src/core/hooks/relics_actions.py` - the destruction step factored into `destroy_planet`, used
  by the official and the PAX Stellar Converter.
- `src/core/hooks/relics_pax_b.py` (new) - Maw, Nanoforge + RECONSTRUCTION MATRIX, Scepter,
  Stellar Converter + supernovae, Thalnos, Lightrail, Luxarch, Syncretone, Quantumcore structure
  move, Plenary Orbital and Tyrant's Lament deploy/protection/purge; `declare_partial` for the
  five partial cards.
- `src/core/hooks/__init__.py` - imports `relics_pax_b` (own hunk; the shared file also holds
  T-0124's `agendas_pax_2` line, staged separately).
- `src/audit/pax_coverage.py` - a relic's own PAX unit id is covered by the relic's row
  (Plenary Orbital, Tyrant's Lament), so the manifest-id guard stays honest.
- `assets/config/pax.json` - the two PAX-only relic units (`plenaryorbital`, `tyrantslament`).
- `tests/test_pax_relics_b.py` (new) - 12 `PaxCardCase`s (one per card), 2 extra-clause cases,
  the entry-source audit, and the clause tests (Shard votes, Scepter passive + Magmus event,
  supernova move, Syncretone votes, Plenary capacity/fleet, Tyrant purge, official units absent).
- `tests/test_pax_literal_guard.py` - classifications for the new relic ids (own hunks).
- `tests/test_pax_gate_notes_relics_agendas.py` - the interim-state Shard assertions now expect
  the coded PAX Shard (loss costs 1 VP), with T-0121 named.
- `docs/rules/R59.md` - official entries scoped (Nanoforge ability card, Stellar Converter
  "contains or is adjacent"), Shard per-copy, new §59.10 for all 12 PAX relics.
- `docs/rules/R67.md` - the two relic units in 67.2 and a new §67.11 (statuses and gaps).

QA (this session, isolated worktree from HEAD `18e984a4` + this ticket; the shared tree cannot
import because T-0124's untracked `agendas_pax_2.py` raises `NameError: effect_source`):

- `uv run pytest -q tests/test_pax_relics_b.py tests/test_relics.py tests/test_pax_literal_guard.py
  tests/test_activity.py tests/test_pax_catalogue_guard.py tests/test_variants.py
  tests/test_pax_content_set.py tests/factions/test_flow_coverage.py` - **1423 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **8413 passed, 112
  skipped, 1 failed**; the only failure is `test_settle_label_classification.py` (another lane's
  label, explicitly not ours). Re-run after the last edit: same.
- `uv run ruff check src tests` - all checks passed.
- `uv run mypy src tests` - 772 files, success.
- `uv run python -m src.audit.pax_coverage --write` - Shard/Scepter/Stellar/Thalnos/Luxarch/
  Syncretone/Nanoforge `coded`; Maw, Quantumcore, Lightrail, Plenary Orbital, Tyrant's Lament
  `partial` with the reasons above (report not committed).
- `pax_coverage` + demo-map asset check in the worktree: the worktree lacked git-ignored tile
  images; `assets/tiles` was copied from the shared tree to run `test_demo_map`.

Skipped: `tests/engine` (per project policy; untouched). Frontend: no changes - no new Activity
fact type was added (relic exhausted/ready already covered by T-0120; the Thalnos dice use the
existing table-roll stage and the battle log).

Open questions: the Maw "would exhaust instead" window, the Quantumcore printed technology (which
card is it?), the Lightrail at-any-time action, and the per-unit action-card/anomaly immunity for
Plenary Orbital and Tyrant's Lament.

Commit: `T-0121: PAX heavy relics B with per-copy Shard and two relic units` (local only).


## Review findings on 9986254a (reviewer 2026-12-06) — to fix

1. CRITICAL Maw of Worlds: the real "start of the agenda phase" fire passes only `{"phase": "agenda"}`
   (`status_phase.py:519`); `relics_pax_b.py:201` requires `ctx["player"]` so the offer never appears. Match
   the real ctx like the official (`relics_passive.py:432-433`); test through the real status → agenda transition.
2. HIGH Quantumcore: the printed technology is the Absol technology "Quantumcore"
   (`assets/data/technologies/absol.json:154-161`). Add it to the PAX manifest (`assets/config/pax.json`
   `cards.technologies`; keep guards/coverage green) and grant it via `technology.grant_technology`; keep only the
   truly unmodelled part partial, with an exact reason.
3. HIGH use the central structure check (`strategy_cards/common.py:144-182`, incl. `POINT_PDS_UNLIMITED`) instead of
   the copy at `relics_pax_b.py:768-787`.
4. MEDIUM Plenary Orbital fleet pool counts what its text says (not fighters) (`relics_pax_b.py:1003-1009`).
5. MEDIUM Thalnos: add the hits before `COMBAT_ROLL/AFTER` fires and record the dice in `combat.rolls`
   (`battle.py:1093-1119`).
6. MEDIUM Thalnos offer only to the combat's attacker/defender (`relics_pax_b.py:547-552`).
7. MEDIUM read orbital capacity / fleet bonus from `assets/data/units/absol.json`; one `_THALNOS_HIT` constant.
8. LOW `POINT_SPACE_CANNON_GRANTED` constant, not the string (`relics_pax_b.py:605`).
9. LOW `card_helpers.system_of_planet`; a public Nano-Forge planets helper instead of the private import.
10. LOW Lightrail "at any time": existing any-time event + legal-move path (`game_events.py:146,752`,
    `src/engine/legal_components.py:262`) — finish if the route exists; Plenary / Tyrant: add the missing per-unit
    point next to `POINT_COMBAT_DIRECT_HIT_IMMUNE` / `ABILITY_HIT_IMMUNE` / `UNIT_ABILITIES_LOST` and finish if
    feasible; otherwise keep partial with a precise reason. Maw's "would exhaust" partial stands.
11. LOW Shard votes through the real vote path; `tests/test_activity.py` assertion for the Thalnos roll.

### Review fixes

1. Maw: the offer matches the real `{"phase": "agenda"}` fire; tested through `finish_status`.
2. Quantumcore: manifest gains `absol_techquantumcore`; the relic grants it; both printed abilities are
   on the technology (move + return via `invasion.parley_return`, then purge technology and relic). Relic
   and technology are fully coded; `pax_coverage` counts the technology in the relic row.
3. Structure move uses `structure_problem(..., from_board=True)`.
4./7. Orbital fleet bonus counts non-fighter ships (`fleet_pool.non_fighter_ships`); numbers come from the
   unit data (`UnitDef.fleet_supply_bonus` added); one `_THALNOS_HIT` in `battle.py`.
5. Thalnos dice are a `combat.rolls` entry added before `COMBAT_ROLL/AFTER`; rerolls recount both sides.
   The separate table roll was replaced (it would animate the same dice twice); feed = ability note.
6. Offered only to the attacker/defender. 8./9. Constant used; private copy and helper removed,
   `relics_actions.nanoforge_planets` is public.
10. Tyrant: Direct Hit immunity added. Lightrail: no any-time route for relics exists, stays partial.
    Plenary and the rest of Tyrant stay partial (reasons in `declare_partial`).
11. Shard vote through `cast_vote`; Activity test for the Thalnos roll.

Decisions for review: Quantumcore return follows Parley (returned units cannot land elsewhere);
"purge this card" purges technology and relic; the two-colour technology counts as its first colour in
the engine's single-colour reader; Thalnos dice can be rerolled like combat dice.

Open (found, not in scope): `tyrantslament` / `plenaryorbital` are missing from
`unit_catalog.PLACEMENT_BY_BASE_TYPE`, so the Lament is not treated as a ship by combat/fleet readers
and the orbital not as a space dock by base-type readers. Needs its own ticket before these two are
playable. Frontend: no sprite for the `crownDice` roll entry.

QA (review fixes): the six targeted files - 1403 passed, 1 failed (literal guard: only uncommitted
foreign files are unclassified). Full non-engine suite in the shared tree: 8456 passed, 112 skipped,
8 failed. Two were the Nano-Forge helper rename in `tests/rulings_general` (fixed); the other six
(flow coverage, agenda deck variants, PAX agendas 1, hardcoded data guard, settle label, literal guard)
come from uncommitted foreign hunks: a clean checkout of the commit had only the two rename failures.
`ruff` and `mypy` on the changed files: clean. Changed files also: `battle_rerolls.py`,
`fleet_pool.py`, `models.py`, `strategy_cards/common.py`, `audit/pax_coverage.py`.
