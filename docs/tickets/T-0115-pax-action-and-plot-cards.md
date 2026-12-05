---
id: T-0115
title: Code 9 PAX action cards and 4 PAX plot cards
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game these Black Spectrum action cards are playable from hand by their PAX text at the right window,
and the four Firmament plot cards resolve by their PAX text, while an official game is unchanged: Bribery,
Confusing Legal Text, Construction Rider, Direct Hit (4 copies), Ghost Squad, Hack Election, Overrule, Tactical
Bombardment; plots Assail, Enervate, Extract, Siphon.

## Context

- Cards: bsp_bribery, bsp_confusing_legal, bsp_construction_rider, bsp_direct_hit1..4 (one effect), bsp_ghost_squad,
  bsp_hack_election, bsp_overrule, bsp_tactical_bombardment; plots bsp_assail, bsp_enervate, bsp_extract,
  bsp_siphon. Text: `assets/data/action_cards/black_spectrum.json`,
  `assets/data/genericcards/black_spectrum_firmament_plots.json`.
- Rules `docs/rules/R67.md` §67.8 (and ~128-134 "code exactly as written", ~177-178 speaker breaks ties);
  `R53.md` (action cards), `R62.md` (Firmament). Rulings `docs/rules_tirules/C_action_cards.md`,
  `R_action_cards.md`, `F_firmament.md`, `R_bombardment.md`, `R_technology.md`.
- **Shared mechanic first:** reaction overrides are not variant-aware (`reaction_cards.py:99,114`
  `declare_reaction` / `_OVERRIDES` have no `variant`) — add `variant=` so a PAX override never changes the
  official game. Gate test for action cards in the style of `tests/test_pax_gate_plots.py:37-47`.
- Rulings report (2026-12-05), reuse per card: bribery `reactions_agenda.py:893,897,909`, `agenda_phase.add_votes`
  (~1296, recount at COUNTED ~1318; PAX window "after votes tallied", 2 votes per TG); confusing_legal
  `reactions_agenda.py:955,962`, `replace_elected` (~1324) + proponent/dissenter clause; construction_rider rider row
  `reactions_agenda.py:551`, `_const_inputs` (~338), `_const_reward` (~362) — the BSP entry lost `playTiming`, use
  the official one; direct_hit `reactions_combat.py:93,1165,1002` (+ ground force, "unit"); ghost_squad
  `reactions_invasion.py:452,547,579` (+ place 1 infantry); hack_election COUNTED window `reactions_agenda.py:169`,
  `AgendaVote.votes` (`game_state.py:282-288`) — PAX: switch the votes of 2 other players; overrule
  `action_cards_board.py:445,422`, inputs `action_card_inputs_board.py:228`; tactical_bombardment
  `action_cards_economy.py:262`, `card_targets_economy.py:218`, rolls `invasion_bombard.py:111,224` (needs a roll
  outside an `InvasionState` — physical d10 via `dice.record_table_roll`). Plots: `firmament.py:406-637`,
  `strategic_action.py:525`, `technology.return_technology` (~764) + `grant_technology`, `relics.transfer` (~200).
- Stale R text to fix: `R62.md:488` (BSP plots are replaced in place, not a client setting — `pax.json:117-123`,
  `tests/test_pax_gate_plots.py:3-7`); `R53.md:225` (Argent speaker ruling exists, `C:29`); `R55.md:30` (Direct Hit
  is implemented). `R53.md:210` Hack Election Ω vs non-Ω id: record what the official code does; do not change the
  official behaviour here, map bsp_hack_election by its own PAX text.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Decided: direct_hit — PAX text wins (a ground force with SUSTAIN DAMAGE can be the target); construction
  rider — the player picks any one structure from reinforcements that the official placement rules allow on a planet
  they control; ties for "most votes" → speaker decides (`R67.md:177-178`); overrule — "any" includes exhausted or
  chosen cards (code as written), secondary still skipped; tactical bombardment — the planet owner assigns hits, as
  for bombardment; plot "unit ability rolls" = AFB / Space Cannon / Bombardment (`R62.md:496`). A card with no
  reasonable analogue stays `text-only` (explain in `## Result`); the batch goes on.
- Cards are played by dragging from hand; legality via `action_cards.playability`; every play → Activity; bot uses
  the same playability. Kit `tests/pax_kit.py`.

## Steps

1. `src/core/reaction_cards.py` — variant-aware overrides + gate test.
2. Reactions / action-card modules above — PAX registrations; `firmament.py` / `plots.py` — PAX plot clauses.
3. `tests/test_pax_action_cards.py` (new) — one `PaxCardCase` per card (Direct Hit once, all 4 ids mapped).
4. R fixes above.

## Done when

- Coded cards show `coded`; official action-card and Firmament tests green; gate test proves official games unchanged.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/rulings_general -k "action or agenda_riders or combat_move" tests/test_action_cards_board.py tests/test_action_cards_economy.py tests/factions/test_firmament.py tests/test_pax_gate_plots.py tests/test_pax_literal_guard.py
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

- Salvage (T-0112), Seethe (T-0112), objectives, Absol agendas, frontend.

## Decisions for review

- **Statuses:** 10 unique cards `coded` (Bribery, Construction Rider, Direct Hit — one effect on 4 ids, Ghost Squad, Hack Election, Overrule, Tactical Bombardment, Enervate, Extract, Siphon); 2 `partial`: Confusing Legal Text, Assail.
- **Confusing Legal Text (partial):** only the elected-player clause is automated (`agenda_phase.replace_elected` at the "outcome would be resolved" window). "Treated as the dissenter/proponent" (R67 D7) has no consumer in `core/` yet — no Absol agenda reads proponent/dissenter (T-0122+). No role offer is shown, so no dead offer.
- **Assail (partial):** reveal (choose a non-fighter ship type; the puppet destroys half, rounded up) and the +1 reuse the official hook. "Treat your flagship as if it had the text ability of a puppeted flagship" has no unit-ability proxy in `core/`; no offer is shown.
- **Bribery:** "after the votes cast are tallied" = the COUNTED pause (`AGENDA_OUTCOME_RESOLVED/DURING`, the same window Deadly Plot uses); 2 votes per TG; a player without a vote cannot add to "your total" (official ruling kept); Representative Government still blocks additional votes; the recount can reopen the speaker's tie choice.
- **Construction Rider:** "any one structure" = PDS or space dock taken from the reinforcements, limited by the official placement rules (`strategy_cards.common.placeable_structures`). Per the ticket, no structure is taken from the board when the reinforcements are empty.
- **Direct Hit:** PAX names a ship OR ground force (mech included). `battle._note_sustains` records a ground force's own SUSTAIN DAMAGE **only while a PAX Direct Hit is the version in play**, so the official game keeps "mech is not a ship".
- **Ghost Squad:** the infantry goes on the landed-on planet (a choice only when that landing hit several planets the player controls); with an empty infantry pool nothing is placed and the move clause still resolves.
- **Hack Election:** the number of votes switches, the outcome each voter chose stays; the tally is counted again (a tie may appear — the speaker then decides). Representative Government is not consulted: the card casts no additional votes.
- **Overrule:** "any strategy card" = every card of the set (`strategy_phase.available_initiatives`), chosen or exhausted included; the 2-VP lead gates the form (no legal choice without it) and the effect; the primary and "no secondary" are the official `begin_overrule_primary`.
- **Tactical Bombardment:** the planet owner assigns the hits, as in bombardment (user decision): one offer per owner in seating order, each exhausting up to the hits still left; no roll modifiers (Bunker/Assail apply to a bombardment against a named planet, this card has none); no capacity/fleet check (no combat, no destruction).
- **Enervate:** reveal once per puppeted player (62.30 assumption), except the borrowed strategic action — only the first puppet with a READY card is offered, because two primaries cannot be open at once; the primary + the secondary window for every other player come from the new `strategic_action.begin_borrowed_primary`.
- **Extract:** "non-unit-upgrade" = a technology with a colour in data (`types`); "gain it, if able" = skipped when the Obsidian already owns or purged it; the puppet returns the card to its deck BEFORE the gain.
- **Siphon:** the Obsidian picks the relic; one relic = automatic.
- **New code points:** `agenda_phase.swap_votes` (the one place that switches vote counts), `strategic_action.begin_borrowed_primary`, `card_targets_economy.tactical_bombardment_systems` / `battle_ready_planets` / `bombardment_groups_in`, `reaction_cards.declare_reaction(variant=...)` + `card_version`.

## Result

**Status:** 10 unique cards `coded`, 2 `partial` (Confusing Legal Text, Assail — see Decisions). All 4 Direct Hit ids share one effect and are `coded`. The four plots (Assail, Enervate, Extract, Siphon) are `coded`/`partial` in the PAX coverage report; Seethe stays with T-0112.

**Changed files**

- `src/core/reaction_cards.py` — `declare_reaction(..., variant=)`; the override table is keyed by `(version, card id)`; `card_version()`; docstring.
- `src/core/battle.py` — a ground force's own SUSTAIN DAMAGE is recorded for Direct Hit only while a PAX Direct Hit is the version in play.
- `src/core/agenda_phase.py` — `swap_votes` (Hack Election).
- `src/core/strategic_action.py` — `begin_borrowed_primary` (Enervate).
- `src/core/hooks/reactions_agenda.py` — PAX Bribery, Confusing Legal Text (`declare_partial`), Hack Election, Construction Rider (variant rider: effect + inputs + `agenda_riders` settlement).
- `src/core/hooks/reactions_combat.py` — PAX Direct Hit (`variant` effect + inputs, variant-aware override).
- `src/core/hooks/reactions_invasion.py` — PAX Ghost Squad (place 1 infantry + the official move, own inputs/condition).
- `src/core/hooks/action_cards_board.py` — PAX Overrule effect (`overrule_pax_vp_ok`, `any_strategy_initiatives`).
- `src/core/hooks/action_card_inputs_board.py` — PAX Overrule form (any card, VP gate).
- `src/core/hooks/action_cards_economy.py` — PAX Tactical Bombardment (roll, table roll, owner-assignment offer hook + inputs).
- `src/core/hooks/card_targets_economy.py` — `tactical_bombardment_systems`, `battle_ready_planets`, `bombardment_groups_in`.
- `src/core/hooks/firmament_pax.py` (new) — PAX plots Assail/Enervate/Extract/Siphon (reveal triggers + decisions, shared clauses re-registered, Assail `declare_partial`).
- `src/core/hooks/__init__.py` — imports `firmament_pax` (it is not a faction module, so `tests/factions/test_flow_coverage` does not treat it as a faction).
- Docs: `docs/rules/R53.md` (new 53.5.f + Hack/Argent fixes), `R55.md` (Direct Hit is implemented), `R62.md` (PAX plots replace in place; PAX clause list).
- Tests: `tests/test_pax_action_cards.py` (new: 12 `PaxCardCase`s, gate tests, extra clause tests), `tests/test_pax_gate_plots.py` (gate now expects the coded PAX plots + a `firmament_pax` covers guard), `tests/test_pax_gate_notes_relics_agendas.py` (Construction Rider is coded), `tests/test_pax_catalogue_guard.py` (agenda-rider probe compares the settler identity, PAX's own card id may stay; `battle.py` added as a gate caller).

**QA**

- Batch command (ticket): `uv run pytest -q tests/test_pax_action_cards.py tests/rulings_general -k "action or agenda_riders or combat_move" tests/test_action_cards_board.py tests/test_action_cards_economy.py tests/factions/test_firmament.py tests/test_pax_gate_plots.py tests/test_pax_literal_guard.py` → **422 passed, 1236 deselected**.
- Extra targeted: `tests/test_reactions_agenda.py tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_battle.py tests/test_agenda_phase.py tests/test_strategic_action.py` → 188 passed.
- `uv run ruff check src tests` → **fails only in other lanes' files** (l1z1x.py E501 ×3, muaat.py F821 `Duration` ×3 — T-0114 in flight). My files: clean.
- `uv run mypy src tests` → **fails only in other lanes' files** (`board_graph.py` `UnitDef.is_space_only` ×2 — T-0113; `muaat.py` `Duration` — T-0114). My files: clean.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → **8088 passed, 112 skipped, 9 failed**; the 9 are other lanes' + the named one: `tests/test_pax_unit_upgrades.py` ×6 (T-0113), `tests/factions/test_flow_coverage.py` (`technologies:sdn2`/`pws2`, T-0114), `tests/test_settle_label_classification.py` (`reaction-settings:strategy-window:`, declared not mine).
- `uv run python -m src.audit.pax_coverage --write` → wrote the report (241 unique cards; `partial` 3).

**Committed but incomplete on purpose**

- `tests/test_pax_literal_guard.py` has another lane's uncommitted hunks (T-0112..T-0114), so it is **not committed**; the committed tree needs it together with this ticket's `_ALLOWED` entries (reactions_agenda x2/x1, reactions_invasion, ghost_squad_pax).
- `tests/pax_kit.py` adds `PaxCardCase.partial`; already committed by the T-0110 follow-up (0d3a9d5b), which `tests/test_pax_action_cards.py` uses.
- `docs/PAX_COVERAGE.md` regenerated, **not committed** (orchestrator owns it).

**Open questions**

1. Tactical Bombardment with several other players' ready planets in the system: the hit budget is consumed by owners in seating order (each may exhaust up to the hits left). Is that the intended reading of "the owner assigns hits"?
2. Should Tactical Bombardment apply Assail's +1 (a unit-ability roll against the puppeted player) to its dice? The engine has no per-planet target for these dice; currently unmodified.
3. Ghost Squad's "any number of ground forces from any planet … to any other planet" keeps the official single-source-planet assumption (R53 53.5.d). Is a multi-planet move expected in PAX?


