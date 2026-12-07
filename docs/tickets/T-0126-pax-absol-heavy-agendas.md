---
id: T-0126
title: Code the heavy Absol agendas, including Emergency Session and Pax Magnifica Bellum Gloriosum
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the remaining Absol agendas work by their Absol text, while an official game is unchanged:
Anti-Intellectual Revolution, Affirmation of Divine Right, Discretionary Spending, Emergency Session (4 copies),
Hyperlane Development Program, Pax Magnifica Bellum Gloriosum, Preservation of Historical Sites, Homeland Defense
Act, Rearmament Agreement. Covert Legislation stays inert (user decision).

## Context

- Depends on T-0122..T-0125. Read T-0122 `## Context` and the earlier `## Result` sections.
- M6 extra agenda (new): `AGENDAS_PER_PHASE = 2` (`agenda_phase.py:61`, `:1040`). Gap reading: each Emergency
  Session in play adds one more agenda after the phase's agendas; several stack, one each.
- Cards (official id or none → Absol core): revolution (return the tech with the most prerequisites, double all
  prerequisites; Against destroy units worth 6 — combo with PAX tech requirements, plan ch. 11); absol_affirmation
  (Mecatol legendary, notes each strategy phase; Against custodians token on the law, −1 VP, no Imperial VP for
  Mecatol); absol_spending (TG by planet count, then a paid menu: production / research / structure / action card /
  explore); absol_emergency1-4 (M6); absol_hyperlane (propulsion tech; empty non-anomaly systems cost no movement
  and may be passed through — `R67.md:135-136`); absol_pax (For: exhaust Warfare, tokens, Ceasefires revealed /
  given; Against: exhaust Diplomacy, fleet tokens, all may PRODUCE, skip to Ready Planets — `R_agenda_phase.md:16`
  ⇒ the second agenda is skipped); absol_sites (2 TG per legendary or attachment; 1-2 influence to explore by
  trait); defense_act (2 PDS per placement; Against 1 PDS each + notes to "For" voters); rearmament (1 mech home;
  top "For" +1 mech and fleet token; Against mechs → infantry).
- Rules `docs/rules/R67.md` §67.8 and ~219 order; `R51.md`; rulings `C_agendas.md`, `R_agenda_phase.md`. The
  Absol-only cards have no ruling — the card text in `assets/` is the source; write each one into R67/R51 (§67.8
  point 1).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only` (explain in `## Result`); the batch goes on.
- Kit `tests/pax_kit.py`; Activity; bot uses the same offers; production / research menus reuse the existing
  windows.

## Steps

1. M6 in `agenda_phase.py` with tests.
2. `src/core/hooks/agendas_*.py` — `variant=` registrations, Absol-only cards registered under their `absol_*` ids.
3. `tests/test_pax_agendas_4.py` (new) — one `PaxCardCase` per card, every outcome.
4. R67 / R51 entries for the Absol-only cards.

## Done when

- The coded cards show `coded`; official agenda tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_pax_literal_guard.py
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

- Covert Legislation, earlier Absol batches, frontend.

## Decisions for review

1. **M6 state lives in `active_effects`, not in `AgendaPhaseState`.** `game_state.py` belongs to the
   parallel T-0119 builder, so an Emergency Session in the common play area is a `Duration.PHASE`
   effect keyed `agenda:emergency_session` with `data["card"]` (one per copy).
   `agenda_phase.agendas_this_phase` = `AGENDAS_PER_PHASE` + copies. The cards are discarded at the
   Ready Planets step (`_complete_agenda_phase`) and by `skip_agenda`; a session drawn by **Executive
   Order** grants nothing and is discarded at once. `src/api/web_agenda.py` still reports
   `totalAgendas = 2` (API is out of this batch) - the frontend shows the third agenda as another
   reveal. A server restart is not needed (no route/state field added).
2. **Several Emergency Sessions stack, one agenda each** (ticket reading; card text says each copy
   grants 1 additional agenda after all others). When Pax Magnifica "Against" skips the phase, the
   extras are skipped too and the cards are still discarded.
3. **Anti-Intellectual Revolution For — return clause.** The candidate set is the owned technologies
   with the **highest printed prerequisite count** (read from the registry, so PAX technologies
   count with their PAX requirements); one candidate is returned automatically, several are the
   player's choice. The **doubling** is `partial`: the research gate (`core/technology`) is owned by
   the other builder this batch, and a multiplier would have to live there.
4. **Anti-Intellectual Revolution Against — 6 resources.** "A number of their units ... with a
   combined cost of at least 6 resources" = the player picks units on the form (multi-select) and the
   engine destroys the cheapest remaining ones until 6 are gone (the bot must answer the same form;
   its "Auto" takes the minimum). Everything is destroyed when the total is below 6.
5. **Affirmation of Divine Right.** "Mecatol Rex is a legendary planet" is `partial` (the check is
   `core/planet_stats.is_legendary`) and so is "no Imperial VP for Mecatol"
   (`core/strategy_cards/imperial.py`). The Against branch keeps the card: it is re-placed in
   `decks.agenda_laws` with value `"against"` and taken back from the discard, so `_law_for` stays
   false. "The player who had the Custodians token" = the last scorer of the `custodians` point.
   "If this law is discarded ... gains the Custodians token" = `custodians_removed = False` (the
   token is back on Mecatol Rex) + 1 VP; the custodian point is not scored again.
6. **Discretionary Spending.** The trade goods by planet count, the top "For" replenish and the
   Against halving (`ceil(tg / 2)` for everyone except the top "Against" voter) are coded. The paid
   menu is `partial` (PRODUCTION / research / structure / action card / exploration windows inside
   the agenda phase belong to `core.production` / `core.exploration`, out of this batch). "Lose"
   trade goods go through `economy.spend_trade_goods(taken=True)` (a loss, not a spend: no Pillage).
7. **Hyperlane Development Program.**
   - "may research 1 propulsion technology" with no printed cost = **gained free, prerequisites
     ignored** (the Research Grant reading of "research" in R51 §51.7).
   - "Non-anomaly systems that contain no planets do not cost movement ... to move through" =
     `movement.route_bonus` +1 per intermediate route node whose tile has no planets and no anomaly
     (the source and the destination are not counted - they are not "passed through").
   - "may allow other players' ships to move through their ships in those systems" =
     `movement.pass_foreign_ships` for those nodes (players sorted, first PERMIT wins, the existing
     order).
   - Against: the top "Against" voter picks cruiser or destroyer, then gets 1 in **every** eligible
     system (empty systems with their ships), stopping when the reinforcements run out.
8. **Pax Magnifica, Bellum Gloriosum.**
   - Ceasefires are "revealed" through the Activity feed (there is no face-up promissory-note
     state); the hand-over happens in vote order, the giver picks the receiver, each note goes once.
   - The transaction ban is `promissory.cannot_receive` and `can_receive` is the ONE gate used by
     every hand-over, so the ban also covers agenda gifts, not only deals. The FORBID is keyed to the
     note's own colour (`ctx["owner"] == player_id`) so it blocks only the receiver's own Ceasefire.
   - Every player PRODUCING is `partial` (one production window per player inside the phase would be
     needed; `core.production` is out of this batch).
   - The skip to Ready Planets is `agenda_phase.skip_to_ready_planets`; the speaker's "next" lands
     there after the riders / card decisions finish.
9. **Preservation of Historical Sites.** "Legendary planet or planet with attachments" counts a
   planet once when both apply; attachments are `state.planet_attachments`. The exploration influence
   cost is `partial` (`core/exploration` owns the gate). Against: one system chosen, every explorable
   planet the voter controls there queued in ONE exploration window (the 51.7 pattern).
10. **Homeland Defense Act.** The extra PDS on every placement is `partial` (the placement gate is
    `core.production`). The top "For" PDS goes on a controlled, non-DMZ planet. The Against notes:
    the giver picks a "For" voter who can receive a note; the engine hands over the first giveable
    note (the existing note form is one note per decision).
11. **Rearmament Agreement.** The official mech clause (both outcomes) is re-registered as the PAX
    version with the official form/effect (`C_agendas` rearmament 1 kept). The top "For" extra mech
    goes on any controlled, non-DMZ planet and is followed by 1 fleet token from reinforcements (only
    when the mech was really placed). The top "Against" tokens = `planets without ground forces // 2`
    (floor; infantry and mechs count as ground forces).
12. **"Most votes" and ties** are M1 (`core.agenda_tally`, the speaker breaks ties, R67 67.7); every
    card that reads the count declares it (`declare_top_voter(..., variant=absol)`), so an official
    game is never asked.
13. **Statuses after the follow-up** (`docs/PAX_COVERAGE.md`, regenerated): **all nine names /
    twelve deck entries are `coded`** — the clauses this batch first declared `partial` went to
    their central points (Decision 14).
14. **Follow-up: the five clauses coded at their central points** (T-0119's file lock lifted).
    - **Prerequisite doubling:** new hook MODIFY `technology.prerequisite_multiplier`, read by
      `technology.required_prerequisites` (used by `missing_prerequisites`, `plan_research`,
      `plan_with_skips`, `tree_view`); the printed card value never changes.
    - **Imperial Mecatol VP:** new FORBID `imperial.mecatol_vp` read by
      `strategy_cards/imperial.py`; when blocked nothing is awarded in its place (the text blocks
      the point, it does not grant a secret objective); `_options` reports `mecatolVPBlocked`.
    - **Legendary Mecatol:** new PERMIT `planet.legendary` read by `planet_stats.is_legendary`
      (Mecatol's planet id aliases come from `legendary_planets.MECATOL_PLANETS`).
    - **Extra PDS:** an optional `UNIT_PLACED/AFTER` hook for `base_type = pds` offers one more PDS
      on the same planet; the nested placement cannot re-trigger it (the hook is still resolving).
    - **Exploration cost:** new MODIFY `exploration.planet_cost`, read by
      `exploration.exploration_cost`/`pay_exploration_cost` in `start_exploration`; amounts come
      from the card text (`card_amounts.law_exploration_costs`). Auto-payment: smallest ready
      influence planets first, then trade goods; unpayable planets are not explored.
    - **Discretionary Spending's paid menu:** one decision per purchase (`menu_a/menu_b` alternate
      so the chain never re-fires a resolving hook), "done" finishes the player and moves to the
      next voter; prices from `card_amounts.law_spending_menu`; used systems/planets are recorded
      on the effect. Production opens the ordinary window (`agendas:absol_spending` source).
    - **Pax Magnifica production:** one offer per player in voting order (`production_a/b`), the
      ordinary production window in a chosen system; a player's window finishing advances the
      chain. `continue_agenda` refuses to leave the phase while a card-granted standalone
      production window is open (generic rule). New PERSISTENT point `production.finished` fired by
      `production.produce` (grant consumed) and `production.skip_grant`.
    - **M6 count in the API:** `web_agenda` reports `agenda_phase.agendas_this_phase(state)`.
    Nothing stays `partial`; Covert Legislation remains text-only by the earlier decision.
15. **Review fix B1 — "research" meets prerequisites.** Hyperlane's propulsion pick and the paid
    menu's research both call `agendas_directives.research_chosen` (the ONE research path:
    `plan_research`/`plan_with_skips`), offering only a legal technology and a `skips` field when
    the player has specialty planets/AIDA (R_technology notes/58: a game effect that says "research"
    must meet the prerequisites). The earlier "Research Grant reading" wording in R51/R67 is
    corrected.
16. **Review fix B2 — the Custodians point is scored once per game.** `custodians.remove_token`
    awards its victory point only when `objectives.scored["custodians"]` is empty; the token may
    return to Mecatol Rex (Affirmation discarded) and be removed again, but never scores again.
17. **Review fixes S1-S4 and nits.** Every structure placement passes
    `strategy_cards.common.structure_problem` (paid menu, Homeland Defense top-For PDS and the extra
    PDS). The Homeland Defense note is chosen in two steps (receiver, then the note, like
    Affirmation's note). API scenarios live in `tests/test_flows_agenda.py` (paid menu + production
    window, Pax per-player production, extra PDS, Ceasefire gift). Hyperlane's "players may allow"
    is a standing per-player permission: each player gets an optional offer when the For resolves
    (`agendas:absol_hyperlane:pass`, removed with the law), and `movement.pass_foreign_ships` opens
    the system only when every other player with ships there granted it — the engine has no
    mid-route owner query, so the permission is standing rather than asked per move; a dedicated
    prompt is a frontend follow-up. Card numbers read from text; `GROUND_FORCES`,
    `imperial.controls_mecatol`, `promissory_generic.CEASEFIRE`/`game_setup` note ids,
    `rearm_extra`'s empty-reinforcement board source, Hyperlane's reinforcement check,
    `effects_for` in the chain helpers and `on_laws_changed` after the Affirmation re-insert are in.
    The agenda guard is `require_no_open_decisions` first, then the production-window check.

## Result

### Changed files
- New: `src/core/hooks/agendas_pax_4.py` (the nine names / twelve deck entries, `variant=absol`
  registrations plus the three Absol-only ids).
- `src/core/hooks/__init__.py` (module registration).
- `src/core/agenda_phase.py` (M6: `emergency_session`, `agendas_this_phase`,
  `_place_emergency_session`, `_discard_emergency_sessions`, the reveal loop, `_complete_agenda_phase`,
  `skip_to_ready_planets`; `continue_agenda` and `skip_agenda` use them).
- New: `tests/test_pax_agendas_4.py` (22 tests: one `PaxCardCase` for each official-id card, direct
  tests for the Absol-only cards, M6 on the real phase, the skip, the transaction ban, the statuses).
- `tests/test_pax_literal_guard.py` (`_T0126` block for the batch's replaced-id reads; no other
  entry touched).
- Docs: `docs/rules/R51.md` (§51.6 map sentence; new §51.11), `docs/rules/R67.md` (new §67.14; the
  other builder's 67.13 left intact), `docs/PAX_COVERAGE.md` regenerated.

### QA (run in this session)
- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_pax_literal_guard.py`
  - **67 passed, 1 failed**: `test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count`
    lists ONLY other lanes' files: `factions/mentak.py` (`mentakhero`, modified in the working tree),
    `factions/winnu.py` (`lgf` x3→x4, known red at HEAD) and `promissory_pax.py` (`spynet`); no
    `agendas_pax_4` / `agenda_phase` entry appears.
- `uv run pytest -q tests/test_agenda_effects.py tests/test_agendas_smoke.py tests/test_agenda_deck_variants.py tests/test_reactions_agenda.py`
  - **149 passed** (official agenda behaviour unchanged); with `tests/test_central_points.py` added:
  **154 passed**.
- `uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py tests/test_official_cards_engine.py`
  - **28 passed**.
- `uv run pytest -q tests/test_central_points.py tests/test_pax_agendas_4.py` - **27 passed** after the
  one central-point violation found and fixed (the Ceasefire queue no longer iterates
  `state.active_effects` to write).
- `uv run pytest -q tests/test_pax_catalogue_guard.py tests/test_no_hardcoded_data_guard.py tests/test_activity.py tests/test_actor_guard.py`
  - **1636 passed, 1 failed**: `promissory_pax.py` (the parallel T-0119 builder's new file, an
    `assets/data` glob). Nothing from this batch.
- `uv run ruff check src/core/agenda_phase.py src/core/hooks/agendas_pax_4.py src/core/hooks/__init__.py tests/test_pax_agendas_4.py tests/test_pax_literal_guard.py`
  - clean.
- `uv run python -m src.audit.pax_coverage --write` - `docs/PAX_COVERAGE.md` regenerated; the batch's
  rows show the statuses in Decision 13.

### Skipped checks
- Full suite, full `mypy src tests` and `tests/engine` were not run: the tickets says the orchestrator
  does the long run at the end. `mypy` on the new module is therefore unverified.
- Frontend QA: out of scope (backend only). `src/api/web_agenda.py` still reports 2 agendas per phase
  (Decision 1): not touched, API owned outside this batch.

### Open questions
- Is the growing count of `partial` cards acceptable for the batch, or should the missing central
  points (technology prerequisites multiplier, exploration influence cost, production menu/window,
  extra PDS on placement, Imperial Mecatol VP) get their own tickets? They are all in files the
  parallel builder owns this round.
- Should `agendaPhase.totalAgendas` become `agenda_phase.agendas_this_phase(state)` in the API (a
  one-line change outside this batch's files)?

### Review notes (fixes made before the hand-off)
- Affirmation's strategy-phase hand-over no longer uses `agenda_tally.queue_notes`: that helper
  refuses a state without an `AgendaPhaseState`, and the real end of the strategy phase has none. It
  now fires one internal note decision per giver through the batch's own rule source (tested with
  `state.agenda = None`).
- "Exhaust the Technology strategy card" is its own `once` hook, not part of the per-player
  destruction hook (it ran once per affected player before).
- Pax Magnifica reveals **every** Ceasefire in hand (any colour) but hands over only the ones
  matching the giver's colour.
- All Ceasefire `data["queue"]` writes go through `active_effects.effects_for` (central point).

### Result — follow-up (the five clauses, T-0119 lock lifted)

#### Changed files
- `src/core/hooks/agendas_pax_4.py` — the coded clauses: prerequisite doubling, legendary Mecatol,
  Imperial VP block, extra PDS, exploration cost, the paid menu chain, the Pax production chain; all
  `declare_partial` calls for these cards removed.
- Central points: `src/core/rules_hooks.py` (4 new points + `production.finished`),
  `src/core/technology.py` (multiplier, doubled requirement, skip cap), `src/core/planet_stats.py`
  (legendary PERMIT), `src/core/strategy_cards/imperial.py` (VP block + option flag),
  `src/core/exploration.py` (cost + auto-payment in `start_exploration`),
  `src/core/production.py` (persistent `production.finished` on produce/skip),
  `src/core/card_amounts.py` (exploration costs and the spending-menu prices from card text).
- `src/core/agenda_phase.py` — the pending standalone production window blocks `continue_agenda`.
- `src/api/web_agenda.py` — `totalAgendas` follows the M6 extra agendas.
- Tests: `tests/test_pax_agendas_4.py` (30 tests; new clause tests use the real research gate,
  the real Imperial card step, the real placement event, `start_exploration`, the real menu
  decisions and the real production window), `tests/test_pax_literal_guard.py` (`_T0126` counts).
- Docs: `R51.md` §51.11, `R67.md` §67.14, `docs/PAX_COVERAGE.md` regenerated (all batch rows
  `coded`).

#### QA (run in this session)
- Batch: `uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_agendas_0.py
  tests/test_agenda_phase.py tests/test_pax_literal_guard.py` — **74 passed, 2 failed**; both
  failures are `test_pax_literal_guard.py` entries for the parallel builder's
  `src/core/hooks/promissory_pax.py` and `factions/mentak.py` (their working-tree changes); no
  `agendas_pax_4`, `agenda_phase` or touched central point appears in either list.
- Touched modules: `uv run pytest -q tests/test_technology.py tests/test_exploration.py
  tests/test_exploration_api.py tests/test_production.py tests/test_web_data.py
  tests/test_strategy_diplomacy_politics_imperial.py tests/test_pax_gate_notes_relics_agendas.py`
  — **178 passed**.
- `uv run ruff check` on every changed backend file — clean.
- `uv run pytest -q tests/test_central_points.py tests/test_pax_catalogue_guard.py
  tests/test_no_hardcoded_data_guard.py` — **1228 passed, 1 failed**: the `promissory_pax.py`
  data-read guard (the parallel builder's file).
- `uv run python -m src.audit.pax_coverage --write` — all nine batch names show `coded`
  (`docs/PAX_COVERAGE.md` regenerated).

#### Still partial / skipped
- Nothing in this batch stays `partial`; Covert Legislation remains text-only by the user's earlier
  decision.
- Full suite, full `mypy`, `tests/engine` and frontend QA were not run (orchestrator's end run;
  frontend out of scope). The Imperial window's preview line in the frontend does not yet read
  `mecatolVPBlocked` (backend flag is provided; no frontend file was touched).

### Result (fix round — the review's blockers and should-fix items)

#### Changed files
- `src/core/hooks/agendas_pax_4.py` — B1 (research through `research_chosen`, prerequisites apply,
  skip fields), B2's Affirmation note-path effects, S1 (`structure_problem` on every placement),
  S2 (two-step note choice), S4 (standing per-player Hyperlane permission + all-consent route),
  nits (card numbers from `card_amounts`, `GROUND_FORCES`, `imperial.controls_mecatol`,
  `promissory_generic.CEASEFIRE`/`game_setup` ids, `rearm_extra` board source, Hyperlane
  reinforcement check, `effects_for` in the chains, `on_laws_changed`, descriptive offer labels).
- `src/core/custodians.py` — the Custodians victory point is scored once per game (B2).
- `src/core/card_amounts.py` — four new text parsers (unit value, Pax tokens, Hyperlane trade
  goods, Sites trade goods).
- `src/core/agenda_phase.py` — the production-window guard now runs after
  `require_no_open_decisions` (nit).
- Tests: `tests/test_pax_agendas_4.py` (36 tests: B1/B2, structure gate, note choice, consent,
  Executive Order + Emergency Session), `tests/test_pax_agendas_0.py` (`_answer_all_single` obeys
  the reaction-window responder), `tests/test_flows_agenda.py` (4 new API scenarios),
  `tests/test_pax_literal_guard.py` (`_T0126` counts).
- Docs: `R51.md` §51.11, `R67.md` §67.14 (research wording, consent, custodian point, structure
  gate), `docs/PAX_COVERAGE.md` unchanged status (still all `coded`).

#### QA (run in this session)
- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_agendas_0.py
  tests/test_agenda_phase.py tests/test_pax_literal_guard.py tests/test_flows_agenda.py
  tests/test_custodians_invasion.py` — **100 passed, 1 failed**: the literal guard's
  `factions/mentak.py` (`mentakhero`, the parallel builder's working-tree change); no batch or
  touched-module entry.
- `uv run pytest -q tests/test_technology.py tests/test_exploration.py tests/test_exploration_api.py
  tests/test_production.py tests/test_web_data.py
  tests/test_strategy_diplomacy_politics_imperial.py` — **153 passed**.
- `uv run pytest -q tests/test_pax_agendas_1.py tests/test_pax_agendas_2.py
  tests/test_pax_agendas_3.py tests/test_central_points.py tests/test_pax_catalogue_guard.py
  tests/test_no_hardcoded_data_guard.py` — **1324 passed, 1 failed**: `promissory_pax.py`'s
  `assets/data` glob (the parallel builder's file).
- `uv run ruff check` on every changed file — clean.

#### Still partial / skipped
- Nothing in the batch stays `partial`. S4's permission is backend-only: the prompt is the ordinary
  offer; a dedicated movement-window prompt would be a frontend follow-up (no frontend touched).
  The movement route prefilter cap (`movement_paths._RIFT_SEARCH_CAP`) is documented in R51, not
  raised (the file is another lane's).
- Full suite, full `mypy` and `tests/engine` remain the orchestrator's end run.
