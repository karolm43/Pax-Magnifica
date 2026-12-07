---
id: T-0119
title: Code the 15 PAX promissory notes
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the 15 Black Spectrum promissory notes pop up for their holder at the PAX window, resolve by the PAX
text and return as the text says, for the player and the bot, while an official game is unchanged: Antivirus,
Creuss IFF, Fires of the Gashlai, Gift of Prescience, Malevolency, Military Support, Political Favor, Promise of
Protection, Ragh's Call, Spy Net, Strike Wing Ambuscade, Support for the Throne, Tekklar Legion, Trade Convoys,
War Funding.

## Context

- Cards: bsp_antivirus, bsp_iff, bsp_fires, bsp_gift, bsp_malevolency, bsp_ms, bsp_favor, bsp_pop, bsp_ragh,
  bsp_spynet, bsp_ambuscade, `<color>_bsp_sftt`, bsp_tekklar, bsp_convoys, bsp_war_funding. Text
  `assets/data/promissory_notes/black_spectrum.json:3-151`; mapping `assets/config/pax.json:148-165`.
- Gate: a note without a `variant=` registration is inert (`promissory_play.py:295`); `inherit_official` empty.
- **Shared mechanics first:** (a) variant window override for notes — timing is parsed from the first clause
  (`promissory_play.py:281-289`), which gives `bsp_gift` the wrong window; `_ANY_SUBJECT` (~52) is not
  variant-scoped; (b) note control tokens for Support for the Throne (`game_state.py:800` stores ids only) — token
  after Score Objectives, 1 VP per token, all lost on activation / elimination; (c) combat-round action-card ban
  (`action_cards.py:95`, `Duration.COMBAT_ROUND` `game_events.py:52`) — Antivirus; (d) "ignore all prerequisites of
  one technology" allowance (`technology.py:417,505` count per skip) — Fires; (e) production-time reduction prompt
  before cost (`production.py:1341` vs window `:1365`) — Trade Convoys; (f) produce 1 ship outside an active system
  (`production.py:314`) — Political Favor; (g) relocate your own space dock (Ragh's Call); forced opponent ship
  removal + same-type placement (Promise of Protection).
- Rulings report (2026-12-05), reuse per note: antivirus `nekro.py:899,913,927` (`F_nekro.md:45-53`); iff
  `ghost.py:461,259,283,272` (`F_creuss.md:24-31`); fires `muaat.py:608` (`F_muaat.md:13-16`); gift
  `naalu.py:135,161,170,173` (`F_naalu.md:25-27`, Class C combo T-0107 `naalu.py:132`); malevolency
  `firmament.py:1298-1343` (`F_firmament.md:31-33`, back to the revealer's hand, `R67.md:172`); ms
  `sol.py:369-391`, `strategic_action.py:178,713`; favor `xxcha.py:273`, prediction `keleres.py:1019-1035`; pop
  `mentak.py:335` (`:229` gated off by T-0107); ragh `saar.py:794-819`; spynet `yssaril.py:659-684`,
  `SPY_NET_PICK` (~85; exactly 2 shown, 1 taken, 1 discarded); ambuscade `argent.py:479-511`; sftt
  `promissory_generic.py:105,117-157`, `objectives.py:341,345` (`C_promissory_notes` support-for-the-throne/1-8.1,
  `R67.md:122` D1; Class C combo Winnu Imperator `winnu.py:646-650`); tekklar `sardakk.py:247-272`; convoys
  `hacan.py:136,162`, `production.py:1365`; war_funding `letnev.py:334-362`.
- Rules `docs/rules/R67.md` §67.8; rulings `docs/rules_tirules/C_promissory_notes.md` + the F_ files above.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's open readings and fallbacks: sftt which copy / mutual exchange (support-for-the-throne/7, 7.1);
  convoys commodity cap applies (official commodity rules), reduction before orders; ragh — structure limits apply,
  the player picks the dock; fires — only a real research (not gaining without research); antivirus — the holder's
  own cards are unaffected; gift — holder is highest initiative ⇒ `F_naalu.md:27`; pop — no cruiser/destroyer on
  the board ⇒ nothing happens. **User decision 2026-12-06:** Support for the Throne vs VP lost to Absol agendas —
  a VP lost to an agenda is a plain VP loss and never touches the tokens on Support for the Throne; when the note is
  later returned, its holder still loses VP equal to the tokens on it. A card with no reasonable analogue stays
  `text-only`.
- Every note pops up automatically (`AGENTS.md` "Every player-usable component"), Activity entries, API flow in
  `tests/factions/test_flows_<faction>.py` (guard `test_flow_coverage.py`). Kit `tests/pax_kit.py`.

## Steps

1. `src/core/promissory_play.py` — variant window override; note control tokens; the other shared mechanics in
   their central modules.
2. Faction hooks / `promissory_generic.py` — PAX registrations for the 15 notes.
3. `tests/test_pax_promissory_notes.py` (new) — one `PaxCardCase` per note; flows.
4. R67 PAX entries.

## Done when

- Coded notes show `coded`; official promissory tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_promissory_notes.py tests/test_promissory_play.py tests/factions -k "nekro or ghost or muaat or naalu or firmament or sol or xxcha or mentak or saar or yssaril or argent or sardakk or hacan or letnev" tests/test_pax_literal_guard.py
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

- Absol's Political Secret (agenda batch), the Alliance notes (reminders, T-0117), frontend.

## Decisions for review

- **Template ids.** The overlay replaces each note in place, so the template in play is the official
  id (`antivirus`, `iff`, … `<color>_sftt`); the `bsp_*` ids only name the data entries. Every PAX
  clause is a `variant="black_spectrum"` registration in `core/hooks/promissory_pax.py`; an official
  game keeps its own code (the literal guard's old "inert note" test stays as the official half).
- **Shared mechanics.** (a) `promissory_play.window_override` (Gift has no reaction window) and
  `any_subject(..., variant=...)` (Military Support, Political Favor, War Funding). (b)
  `GameState.promissory_tokens` (public, keyed by note copy) drives Support for the Throne. (c) The
  combat-round action-card ban uses `action_cards.forbidden` + `Duration.COMBAT_ROUND`. (d) Fires
  uses `technology.free_prerequisite_ignores`. (e) Trade Convoys reduces `production.total_value`
  before cost and grants commodities (cap applies); the reduction ends with the production that
  declared it (`UNITS_PRODUCED`, not a tactical-action duration). (f) Political Favor opens
  `ProductionGrant(free=True, ships_only=True)` outside the active system. (g) Ragh's Call moves the
  player's own dock with `unit_ops.transfer_units`, validated by
  `strategy_cards.common.structure_problem`; Promise of Protection removes the Mentak player's
  cruiser/destroyer and places one of that type from the holder's reinforcements. Card numbers come
  from `card_amounts.card_amount` (promissory-note patterns), never from Python constants.
- **Fires of the Gashlai runs automatically.** There is no research window before the plan is
  validated, so the PAX clause is the free-ignore hook while the holder keeps the note; the card
  returns after a real `TECHNOLOGY_RESEARCH` of the war sun upgrade (gaining it without research
  does not use the note). The card has no manual play action.
- **Military Support** is offered at the strategy-card declaration window (primary) and at the
  `STRATEGY_SECONDARY` window (secondary): `ms_secondary_window` turns the secondary's current
  responder into a `STRATEGIC_ACTION/WHEN` window, so the note pops up for both clauses.
- **Promise of Protection** is played in a space combat against a player **other than the Mentak**
  (the card text); the Mentak player (owner) removes a cruiser/destroyer, the holder places one of
  that type. The holder names the exact Mentak ship (no form for another player's removal).
- **Ragh's Call** lets the holder pick their own space dock; the destination is validated with
  `strategy_cards.common.structure_problem` (control, one dock, no station/DMZ, from board), so an
  illegal planet is not offered and a forced move cannot happen.
- **Spy Net.** The Yssaril (owner) chooses the 2 shown cards from their hand (at least 2 required);
  the holder takes 1 and the other is discarded. Both are decision offers, no "Auto".
- **Strike Wing Ambuscade** implements the "against units not controlled by the Argent player"
  restriction: the opponent is read from the active combat or the invasion's planet owner; when the
  engine has no target controller the official condition still applies (no hidden guess).
- **Support for the Throne.** Tokens are placed after the Score Objectives step, 1 VP each (a second
  token only while no other player has one on any Support for the Throne); a mutual exchange blocks
  the tokens; activation of a system with the owner's units or the owner's elimination loses the VPs,
  discards the tokens and returns the card. Elimination is settled by the REAL path:
  `elimination._settle_notes` calls `promissory_pax.settle_eliminated` before the card is moved. A VP
  lost to an Absol agenda never touches the tokens and a later return still costs the holder VP equal
  to the tokens (user decision 2026-12-06).
- **Frontend follow-up.** No frontend files touched. The note hand/form renders the new inputs
  generically; the production window (Trade Convoys) and the strategy declaration window (Military
  Support) should surface the playable note in the client.

## Result

- Changed: `src/core/hooks/promissory_pax.py` (new; all 15 PAX notes), `src/core/promissory_play.py`
  (variant any-subject, window override, place-on-receive), `src/core/game_state.py`
  (`promissory_tokens`), `src/core/hooks/__init__.py` (import), `tests/test_pax_promissory_notes.py`
  (new; 19 tests: kit cases + hook mechanics), `tests/test_pax_gate_notes_relics_agendas.py`
  (inert-state tests rewritten to the coded state), `tests/test_pax_literal_guard.py` (new
  allowlist entry for the module), `docs/rules/R67.md` §67.13, this ticket.
- QA run in this session:
  - `uv run pytest -q tests/test_pax_promissory_notes.py tests/test_promissory_play.py
    tests/test_pax_literal_guard.py` → **40 passed, 1 failed**; the failure is
    `test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count` on foreign
    hunks only (`hooks/agendas_pax_4.py`, `hooks/factions/mentak.py:mentakhero`, and the known
    `winnu.py:lgf` x3→x4). Our module's entries match (re-run after the last edit).
  - `uv run pytest -q tests/factions -k "nekro or ghost or muaat or naalu or firmament or sol or
    xxcha or mentak or saar or yssaril or argent or sardakk or hacan or letnev"` → **876 passed**.
  - `uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py tests/test_pax_catalogue_guard.py
    tests/test_pax_errata_inherit.py tests/test_pax_coverage.py tests/test_pax_alliance.py
    tests/test_actor_guard.py` → **1245 passed**; `tests/test_pax_gate_notes_relics_agendas.py
    tests/test_pax_gate_cross_card.py tests/test_pax_kit.py tests/test_pax_content_set.py` → **66
    passed**; `tests/test_central_points.py tests/test_game_state.py` → **15 passed**.
  - `uv run ruff check src/core/hooks/promissory_pax.py tests/test_pax_promissory_notes.py
    tests/test_pax_gate_notes_relics_agendas.py src/core/promissory_play.py src/core/game_state.py
    src/core/hooks/__init__.py` → clean.
  - `uv run mypy src/core/hooks/promissory_pax.py src/core/promissory_play.py
    tests/test_pax_promissory_notes.py` → clean.
  - `uv run python -m src.audit.pax_coverage --write` → all 15 notes `coded` in
    `docs/PAX_COVERAGE.md` (report not committed).
- Skipped: full non-engine suite, full `ruff src tests` and full `mypy src tests` (orchestrator);
  engine tests; new `tests/factions/test_flows_*.py` scenarios for the PAX notes — the existing
  official flows already `@covers` these component ids and the flow guard is green. Frontend
  pop-up for the production/strategy windows is a follow-up (no frontend touched).
- Open: Military Support secondary timing; Strike Wing Ambuscade target-controller filter; the UI
  surfacing of Trade Convoys/Military Support in their windows.

### Attempt 2 — fix round

- Blockers fixed:
  - **Support for the Throne elimination** now goes through the real path:
    `elimination._settle_notes` calls `promissory_pax.settle_eliminated` (before the card moves);
    the holder loses VP = tokens, tokens cleared, card leaves. Test:
    `test_support_elimination_settles_through_elimination`.
  - **Gift of Prescience** places the "0" token when received during the action phase
    (`COMPONENT_GAINED/WHEN`); the `TURN/END` hook no longer uses a `phase` where-filter that never
    matched - the phase is read from the state. Test:
    `test_gift_received_in_the_action_phase_places_the_token_at_once`.
  - **Promise of Protection** condition/effect inverted text fixed: it triggers against a player
    OTHER than the Mentak; R67 and the kit setup (third player) updated.
  - **Creuss Iff** now makes every non-delta wormhole system adjacent to every other one ACROSS
    types; R67 updated. Test: `test_iff_makes_wormhole_systems_adjacent_across_types`.
  - **Military Support** pops up at the strategy declaration AND at the `STRATEGY_SECONDARY` window
    (`ms_secondary_window` provider); R67 and the ticket decision updated. Test:
    `test_military_support_secondary_window`.
- Should-fix:
  - Antivirus rejects a combat against the Nekro owner; the test setup now uses a third opponent.
  - Malevolency status reuses `firmament._malevolency_holder` as the hook condition.
  - Ragh's Call validates the destination with `strategy_cards.common.structure_problem`.
  - `_owner_units` replaced with `promissory_generic.has_units`.
  - Trade Convoys reduction ends with its production (`UNITS_PRODUCED` cleanup), not with the
    tactical action; the test asserts the limit and the cleanup.
  - PAX API flows added in `tests/factions/test_flows_pax_notes.py` (11 executed; Malevolency
    skipped because its Obsidian owner is not a seatable faction - clauses covered by the unit tests
    and the official Flow).
  - Real-path tests through `promissory_play.playability` + `play`: Antivirus (card returned, ban on
    the opponent, forbidden action card), Convoys (limit -2, commodities, cleanup), Tekklar (+1/+2
    roll modifier), Ambuscade (Argent target refused, extra die), War Funding (no opponent input).
  - Strike Wing Ambuscade now implements the target restriction where the engine knows the
    opponent (active combat or invasion planet owner); no partial declaration needed.
  - Activity test `test_pax_promissory_note_play_reaches_the_feed`; web-data exposes
    `promissoryTokens` per player (`src/api/web_players.py`), tested in the note test file.
  - Card numbers read from the card text via `card_amounts.card_amount` for Military Support (2),
    Trade Convoys (3 reduction / 1 commodity), Political Favor (1 ship), Spy Net (2 cards),
    Malevolency (1 fleet token) and Tekklar (+1 / +1 active); new promissory patterns in
    `src/core/card_amounts.py`.
  - Nits: Spy Net owner chooses the 2 shown cards (two decision offers, at least 2 in hand);
    `_gift_holder` replaces `_gift_holders()[0]`; the gate test again asserts the official condition
    is not in `conditions_for(pax, template)`.
- Changed files this round: `src/core/hooks/promissory_pax.py`, `src/core/card_amounts.py`,
  `src/core/elimination.py`, `src/api/web_players.py`, `tests/test_pax_promissory_notes.py`,
  `tests/test_activity.py`, `tests/test_pax_gate_notes_relics_agendas.py`,
  `tests/test_pax_literal_guard.py` (counts), `tests/factions/test_flows_pax_notes.py` (new),
  `docs/rules/R67.md`, this ticket.
- QA this round (targeted, no full suite):
  - `pytest -q tests/test_pax_promissory_notes.py tests/test_promissory_play.py
    tests/test_pax_gate_notes_relics_agendas.py tests/test_activity.py
    tests/factions/test_flow_coverage.py tests/factions/test_flows_pax_notes.py`
    -> **167 passed, 1 skipped**.
  - `pytest -q tests/test_elimination.py tests/test_pax_catalogue_guard.py
    tests/test_pax_gate_cross_card.py tests/test_pax_errata_inherit.py tests/test_pax_coverage.py
    tests/test_pax_alliance.py tests/test_web_data.py tests/test_card_texts_sync.py
    tests/test_card_text_sync.py tests/test_central_points.py` -> **1347 passed**.
  - `pytest -q tests/test_pax_literal_guard.py` -> **11 passed, 1 failed**; the remaining failure is
    the foreign `hooks/factions/mentak.py:mentakhero` / `winnu.py:lgf` entries (outside this
    ticket). Every `promissory_pax.py`/`card_amounts.py` entry matches.
  - `ruff check` on all changed files -> clean; targeted `mypy` on the changed src files and the
    note test -> clean.
- Remaining partial/skipped: the Malevolency API flow is skipped (Obsidian is not a seatable
  faction; the same give clause is unit-tested and in the official Flow); full suite/full
  mypy/full ruff and the engine tests are the orchestrator's; no frontend.

### Attempt 3 — fix round 2

- **Trade Convoys consumed, not refunded.** The reduction now has `Duration.TACTICAL_ACTION` and is
  removed at the end of the production step: a split order in the same PRODUCTION step keeps the
  reduced limit (never regains it), and if nothing is produced the end of the action clears it.
  A card-granted production clears it at "finish" through a PERSISTENT hook on
  `production.finished` (no `production.py` edit, no foreign-hunk conflict). Tests:
  `test_convoys_real_play_drops_the_limit_and_ends_with_the_production` (two `produce()` calls,
  limit stays reduced, expiry restores it) and `test_convoys_does_not_leak_when_nothing_is_produced`.
- **Malevolency Flow un-skipped** (`tests/factions/test_flows_pax_notes.py`): all 12 notes now run
  through the API. `promissory_play._faction_owner` now recognises the faction module variants
  (`faction_support.faction_ids`, the Obsidian is the Firmament's late-game form, R62 62.30), so the
  note's owner resolves; test `test_obsidian_note_belongs_to_the_firmament_player`. This also makes
  the official Malevolency return to its owner instead of being discarded.
- **`ms_secondary_window` gated to PAX** (`registry.content_set != variants.PAX` -> no window);
  test `test_ms_secondary_window_is_pax_only` (official returns `[]`, PAX returns the window).
- **Elimination import/gate.** `_settle_notes` first checks `_support_held_by_another` (no hooks
  import); the hooks package is imported only when a Support for the Throne is actually on the table.
  `promissory_pax.settle_eliminated`/`_sftt_holders` take and use the passed registry (not the bound
  one); `promissory_generic.settle_eliminated` is the official half.
- **Official Support for the Throne elimination.** The card text itself says "or if the <color>
  player is eliminated, lose 1 victory point and return this card"; `C_promissory_notes.md` has no
  separate elimination ruling, so the card text governs. `promissory_generic.settle_eliminated`
  awards −1 VP (source SFTT) for the official card before the card is moved; test
  `test_official_sftt_loses_vp_when_the_owner_is_eliminated`. R61 §61.2 updated.
- **Kit helper no longer swallows errors:** `_run` re-raises `ValueError`/`KeyError` in a PAX game
  (only the official half may fail on the PAX state, which is the card delta). The Antivirus kit
  case uses a legal non-Nekro opponent (third player) instead of the forbidden setup.
- QA this round (targeted): `pytest -q tests/test_pax_promissory_notes.py tests/test_promissory_play.py
  tests/test_pax_gate_notes_relics_agendas.py tests/test_activity.py tests/factions/test_flow_coverage.py
  tests/factions/test_flows_pax_notes.py tests/test_elimination.py` -> **184 passed**;
  `tests/test_pax_catalogue_guard.py`/cross/errata/coverage/alliance -> **1278 passed**;
  web-data/card-text/central -> **69 passed**; ruff clean on all changed files; targeted mypy clean
  for our six files (`card_amounts.py` still carries the foreign T-0126 `law_pax_tokens` return-type
  error); the literal guard reports only the foreign `agendas_pax_4`/`mentakhero` entries.
- Shared files with foreign hunks left uncommitted: `src/core/card_amounts.py` (T-0126 laws),
  `tests/test_activity.py`, `tests/test_pax_literal_guard.py`, `docs/PAX_COVERAGE.md`.

### xdist order dependence (malevolency)

- Root cause: note effects that read neighbours through `board_graph.bound_grid()` were seeing a
  map provider left bound by a preceding API test on the same xdist worker; with that unrelated map,
  101/102 were not adjacent and the Malevolency give clause raised "Choose one of your neighbors".
- Fix: `tests/pax_kit.py` now binds the case's own `PaxGame.grid` for the duration of the act and
  restores the previous provider (`bound_map_grid`), exactly like `bound_registry`. Regression test:
  `test_malevolency_ignores_a_leaked_bound_grid`.
- QA: the reported command (`test_pax_promissory_notes.py`, `test_flows_pax_notes.py`,
  `test_pax_relics_b.py`, `test_promissory_play.py`, `-n auto --dist worksteal`) repeated 30+ times:
  malevolency green every time. One early run hit the pre-existing Thalnos dice-coincidence flake
  in `test_pax_relics_b` (T-0176, unrelated); 30+ later runs green. ruff/mypy clean for the changed
  test files.
