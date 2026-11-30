# Project Progress — Custodian Engine

This file tracks work status between sessions. Updated at the end of every block.
Older, completed blocks (Phase 1 → B17 Nekro, 2026-11-28) are in `PROGRESS_ARCHIWUM.md` (read selectively).

> **Current stage:** E8 (REFEREE engine) + hooks: action cards (143/143), relics (23/23 active), general technologies (33/33),
> objectives (80/80), strategy cards (8/8), official agendas (50/50) ✅; **28/30 factions** done (Waves 1–2 ✅, Wave 3: I1 Capture + Cabal + Titans + I2 tokens 🔧 + I3 adjacency + Creuss + Empyrean + Nomad + Yssaril + Mahact + Nekro + Keleres, Wave 4: I4 Coexistence + Deepwrought + Last Bastion + Crimson Rebellion ✅);
> **bot:** B0–B1, B3 ✅, B2 core, next B4 (arena) / B5 (`docs/bot/PLAN.md`).
> Coverage status: `POKRYCIE_HOOKOW.md` (generated, **650 hooks**). Rules: `RULES.md` 29, 43, 53, 65.

## Engine Stage Status

| Stage | Scope | Status |
|---|---|---|
| Phase 1 | Digital board + God-Mode (data, map, setup, editing, Undo) | ✅ completed |
| F0–F18 | Migration to `ti4_web` frontend + player panels + God-Mode UI + Tactical Window / Player Command Banner | ✅ completed |
| E1–E2 | Phases + turn order + strategy phase | ✅ completed |
| E3 | Tactical action (activation, batched movement, flight replay, Space Cannon, combat, invasion, production) | ✅ completed |
| E4 | Component control (exhaust/refresh) + RMB menu | ✅ completed |
| S | Strategy cards 1–8: primary + secondary (`core/strategy_cards/`) | ✅ completed |
| E8 | REFEREE engine: rule validation + timing windows (T1–T9 + reaction pacing, AFK decay, component mutes) | 🔧 in progress (0 open ruling gaps, 0 unemitted discrete events) |
| C | Central points C1–C9 (architecture guard) | ✅ completed |
| H1–H3 | Hooks: registry, MODIFY/PERMIT/FORBID points, coverage report (650 hooks) | ✅ completed |
| H1b | Reactions with rewind: hold-play (Sabotage) + hold-rewind (HOLD) | ✅ (RULES.md 53.6, 53.7) |
| H4 | Action cards: ACTION + window reactions + drag-from-hand | ✅ 143/143 |
| — | Relics (23/23 active), general technologies (33/33), objectives (80/80 automatic) | ✅ |
| E6 | Agenda phase (voting, tie-breaking, laws); agenda effects | ✅ full phase + official deck effects (50/50); ⬜ Absol (13+60) |
| H5 | Factions: abilities, leaders, PNs, breakthroughs, faction techs | 🔧 **28/30 factions** (Waves 1–3 ✅, Wave 4: B22–B24 ✅; techs 92/102, leaders 91/102, abilities 66/73, PNs 36/40, breakthroughs 28/31, units 72/90); ⬜ Ral Nel, Firmament/Obsidian |
| — | Exploration cards & Galactic Events (0/20) | ✅ Exploration (77/80 + 3 manual); ⏸️ Galactic Events (0/20, deferred) |
| N | Network: N0 `actor_id` ✅, N1 tokens ✅, N2 projection ✅, N3 saves ✅, N5 part 1 ✅, N4 per-game lock ✅ | ✅ |
| QA | pytest-xdist/testmon, ruff, mypy --strict, E2E Playwright (solo + host/guest), ruling coverage guard | ✅ |

**Next steps (order):**
1. **Remaining factions:** Ral Nel, Firmament/Obsidian (Wave 4).
2. **AI Bot (`docs/bot/PLAN.md`):** B4 (`arena`) → B5 (`legal_actions` for tactical action, combat, action cards) → B6 (`fast` state) → algorithms (evaluation, combat MC, RHEA).
3. **Gaps & audit:** ruling debt (`tests/rulings_debt.json`); `rulings_status.json` has 0 `gap` entries and `OKNA_CZASOWE.md` 0 unemitted discrete events (2026-11-30).
4. **Deferred (user decision 2026-11-27 — not doing for now):** Galactic Events (0/20), Absol agendas (13+60), general binding deals, hyperlanes, global `cannot` arbitration / interleaved `REACTION` offers.

> Full history of completed blocks with details: `PROGRESS_ARCHIWUM.md`.


## Contradictions with tirules, batch 4: reaction timing (2026-11-29)

- Reflective Shielding: playable after any Sustain Damage in combat, also once the opponent already assigned — the
  hits are assigned immediately (C_action_cards reflective-shielding/2; R53).
- Assault Cannon: a player facing it may use ONE start-of-combat ability before it; their other start-of-combat
  offers are parked and offered again after the Assault Cannon stage (`core/combat_start_offers.py`; R56).
- Trade Agreement: "when ... replenishes" happens at the moment — each replenishment gets a protective pause and the
  window ends with it; the replenished player cannot trade during that pause (R61, R54.10).
- REACTION window interleaving: after resolving an ability a player with more optional offers goes to the back of the
  queue (`triggers._advance_window(resolved=True)`; R54.7a, R_abilities notes/8.1).
- `docs/ASSUMPTIONS_SPRZECZNOSCI.md`: no open contradictions left.

## Move Ships: unit picker beside the source system (2026-11-29)

- Clicking a glowing source system opens a compact bar right next to the hex (`domains/movement/MoveUnitPicker.tsx`,
  mounted in `MapRenderLayer`, counter-scaled to constant screen size): one square card per ship type and per
  fighter / ground force stack in that system (planet name under planet units), `selected/available` counter,
  click +1 (wraps), right-click -1, Shift = all, inline × clears. Nothing is selected on open.
- "Add" stages the leg into the flight plan (route + count on the map); ×, Escape or a click away (not a map pan,
  glowing target or window) drops the unstaged leg — the flight plan is untouched.
- The picker and the tactical window's leg editor (`MoveRouteBox`) edit the same draft through `useLegEditor`; the
  Ion Storm wormhole choice moved into `MoveDraft.ionStormToken` (kept when a staged leg is reopened).
- Tests: `MoveUnitPicker.test.tsx`. Frontend only.

## Reaction windows: bluff auto-pass actually closes early (2026-11-29)

- Bug: with Quick windows + bluff range (default for UI games) the server set a private early close
  (`closes_after`), but clients asked for `release` only when the full public countdown hit zero, so every window
  ran its full 20 s. `useWindowCountdown` now takes `probe` and asks once per second while `bluffProbe(state)`
  (both banners: protective pause and Sabotage window); the server still decides (`expired`). Not while frozen.
- Auto-passed players now read "You've passed (the engine passes for you when no card in your hand can react
  here)" instead of a bare "not reacting" — the Pass button is shown only to players who hold a playable card (54.11).
- Tests: `useWindowCountdown.test.ts`, `ReactionPauseBanner.test.tsx`. Frontend only (R54.13 note).

## Decision forms: "A or B" branches, dependent fields; decluttered hand + DecisionCenter (2026-11-29)

- Schema (`core/offer_inputs`, R56.5b): `exclusive_group` (one decision, exactly one branch answered, no
  "Do not ..." options) and `when_in` / `when_not_in` (field hidden, unvalidated and unsent until an earlier answer
  matches). Playability gate (`has_legal_answer`, also action cards), bots (`minimal_params`, `param_variants`) and
  the UI (`activeInputs` / `exclusiveSiblings`, "or" divider in `DecisionFields`) read the same structure.
- Audit: `scripts/audit_offer_inputs.py` -> `docs/AUDIT_OFFER_INPUTS.md` (293 input functions, 288 executed on
  synthetic games). Fixed: Brilliance (exclusive), I48S, Rearmament Agreement, Awaken, N'orr Supremacy (`when`),
  JR-XS455-O (per chosen player placement + payment widget), Al'raith Ix Ianovar (two map picks instead of
  4 from/to fields; ✅ User decision (2026-11-30): identical tokens -> two separate map picks, pairing irrelevant), Reparations (field per taker),
  Rescue (`unit_at`), Military Support (planet `ref`).
- UI: hand cards = compact chips (2-line name, category edge, playable / locked / reaction state, no pulse),
  quick-play popover without lore (behind "Phase & lore"); DecisionCenter hidden when idle, "Required" on top,
  "Optional" (reactions, available now) collapsible (`DecisionColumn`); DecisionFrame clamps text over 160 chars
  to 2 lines, notes collapsed. `describeOption` no longer turns a plain value ("reinforcements") into a card.
- Tests: `test_offer_inputs_structure.py`, per-form tests next to each component, `useActionCard.test.ts`,
  `DecisionFields.test.tsx`, `DecisionFrame.test.tsx`, `DecisionColumn.test.tsx`, `HandCard.test.tsx`; `/dev/ui`
  section "Decision Center & Hand".

## Binding deals: deal terms on the transaction table (RULES.md 47.7, 2026-11-29)

- `core/deals.py`: `TransactionSide.deal_terms` = what a side commits to do RIGHT NOW (R_deals: only terms that
  can be resolved immediately are binding). Validated by a dry run on a clone when placed; performed atomically,
  before the component exchange, when both sides are Ready (failure aborts everything). Terms-only tables need no
  neighbors / turn / phase (R_deals 1). Kinds via `deals.register_term`: `promissory` (core: play a note already in
  hand with agreed params, e.g. Creuss IFF token placement) and `sleeper` (Titans hook: Slumberstate permission
  on a named planet). `NON_BINDING` kinds (action card, Pillage waiver, passage, future) are rejected with the
  ruling as reason. ⏸ Deferred to the AI bot stage (user decision 2026-11-30, `docs/bot/PLAN.md` B10): bots never commit to a term (`bot_accepts`).
- API: `deal_terms` on `TransactionSideRequest` / `dealTerms` on the side view. No UI editor yet (API only).
- Rulings: R_deals audited (removed from `rulings_debt.json`, `GENERAL_DEBT_LIMIT` 91); resolved
  `F_ul/slumberstate-computing/3.1`, `F_creuss/creuss-iff/2`, `F_jol_nar/research-agreement/3`,
  `F_mentak/pillage/6.1`, `R_movement/notes/7`; `C_action_cards/lie-in-wait/1` stays `na` (new reason). Gaps:
  R_deals notes 3.2 / 3.4 (no Space Cannon / vote terms), 3.3 (conflicts with the 47.4 user decision - open).
- Tests: `rulings_general/test_rulings_deals.py`, `test_titans.py` (deal sleeper), `test_flows_ghost.py` (IFF via API).

## Coexistence control hand-off (RULES.md 40.1 I7b, 23, 2026-11-29)

- `control.settle_planet` (called from `unit_ops.take_units` whenever units leave a planet): a controller with no
  ground forces/structures left on a planet where other players have units loses it to the first of them in
  ability-resolution order (`control.successor` = `triggers.resolution_order`), planet gained exhausted. Immediate
  outside an invasion; during an invasion of that system deferred to the end of Establish Control
  (`control.settle_system`, skipping planets pending an exploration gain) and re-checked in `clear_invasion`.
  `settle=False` on `take_units`/`remove_units`/`transfer_units` for multi-type moves (Pride of Kenara settles once).
- `coexistence.choose` on the controller's own planet (notes 2.2 / 7.3): control passes to another player with units
  (deferred to Establish Control during an invasion; alone again = retains control, stops coexisting).
  `peaceful` now includes such a pending controller; `set_planet_control` drops the new owner from the list.
- Behaviour change: Pride of Kenara on a planet with coexisting units - after the Hacan units leave, the receiver
  (no units there) loses the planet to the coexisting player (F_hacan pride-of-kenara 4 "before coexistence would
  end"; test updated). ✅ User decision (2026-11-30): "next coexisting player" = first candidate in resolution order.
- Rulings: R_coexistence notes 2.2, 7, 7.1, 7.3, 7.4 closed; R_control audited (removed from `rulings_debt.json`,
  `GENERAL_DEBT_LIMIT` 90; rules-reference/7 and notes/1 `na` - control tokens are derived from `planet_owners`).
- Tests: `rulings_general/test_rulings_r_control.py`, `test_coexistence.py`, `factions/test_rulings_hacan.py`,
  `factions/test_hacan.py`.

## Objectives: only ships count as ships (RULES.md 41.4, 2026-11-29)

- Bug: `objective_progress.View.ships_in` / `non_fighter_ships_in` summed everything in `space_units`, so
  ground forces carried in the space area and a Saar Floating Factory were counted as ships (Raise a Fleet showed
  e.g. 8/5). Now both go through `ship_roles.space_ships` (also counts Eidolon Maximum on a planet,
  F_naaz_rokha eidolon-maximum 2.2). Affects Raise a Fleet, Command an Armada, Intimidate Council, Control the
  Region, Threaten Enemies, Learn the Secrets of the Cosmos, Become the Gatekeeper, Occupy the Seat of the Empire,
  Cut Supply Lines.
- Cut Supply Lines also counts another player's Floating Factory (space dock in the space area).
- Audit of the remaining evaluators against card texts + C_objectives: no other mismatch found.
- Tests: `test_objective_progress.py` (C_objectives control-the-region 1-2, intimidate-council 2,
  become-the-gatekeeper 2).

## Enigmatic Device relic + C_objectives audit (RULES.md 41.x, 59, 2026-11-29)

- Relic `enigmaticdevice` (AsyncTI4 fake relic, same text as exploration `ed1/ed2`): ACTION from the Relics tab -
  purge, then the shared research window (6 resources, technology in `TechnologyOverlay`; `research_offer`
  decision `enigmatic_device_relic`), blocked below 6 available resources. `relic_actions._ACTION_HEADER` now also
  matches `ACTION:` after a sentence. Hook coverage: relics 24/24.
- C_objectives audited (removed from `rulings_debt.json`, `GENERAL_DEBT_LIMIT` 89); fixes:
  objective home systems via `board_graph.home_positions*` (Creuss Gate is not a home, Creuss tile is) in
  `objective_progress.View`, Darken the Skies and Become a Martyr; Become a Martyr in an eliminated player's home
  and not when the loss eliminates the player; Terraform attached to a planet = note in that planet owner's play
  area (Betray a Friend, Strengthen Bonds); Make an Example via Harrow (`ActiveCombat.round_end_bombardment`,
  new field - restart the backend); Van Hauge / Direct Hit vs Space Cannon credit their owner (`destroyed_by`)
  for Turn Their Fleets to Dust Ω.
- Statuses: 7/8-player "Ring 3" edge (gap), Prove Endurance unpass (requires Ral Nel), Ω-superseded and
  timing-by-construction points (`na`).
- Tests: `test_objective_rulings.py` (new), `test_frontier_cards.py`, marks in `test_objective_events.py`,
  `test_objective_progress.py`, `factions/test_{nekro,naaz,ghost,saar}.py`.

## Nekro engine gaps: The Alastor, Singularity mid-window, Valefar edge cases (RULES.md 62.24, 66.2, 2026-11-29)

- The Alastor: structures that are ground forces (copied Hel Titan II PDS) can fight from their planets;
  chosen ground forces (space area or planet) blockade floating docks and capturers' docks
  (`ship_roles.has_chosen_ground_ships`; F_saar floating-factory 14.1).
- Immediate elimination after a player's own hit assignment in a space combat (`battle.eliminate_in_combat`,
  shared with Strike Wing Alpha II); kill objectives of the same simultaneous Assign Hits step are deferred
  for a player still to assign (`ActiveCombat.assigning_losses` / `deferred_scores`, `assigned` in the
  UNIT_DESTROYED context); Direct Hit kills score at once and a win beats the elimination.
- REACTION windows keep their event context (`TimingWindow.event_ctx`); `triggers.offer_new_source` offers a
  technology / Valefar copy gained inside the open window (Singularity -> Dimensional Splicer).
- Infantry upgrade cards: only the card in effect rolls/returns (`technologies_passive.card_in_effect`), one
  on-card pool per player (Crimson Legionnaire II moved onto `PlayerState.infantry_ii_on_card`), settled on
  copy/loss (`technology.settle_card_infantry`); Singularity Infantry II: no roll for same-step losses, a
  retroactive roll after a Direct Hit trigger.
- Floating Factory II + Vortex: captured units return before the blockaded dock dies
  (`capture.release_to_blockaders`); losing a copied FF II lands docks (`technology.land_stranded_docks`, map
  decision `nekro_docks_land` when ambiguous).
- Stalemate (`core/battle_stalemate.py`, new MODIFY point `combat.round_repairs` for Duranium Armor): the
  attacker must retreat or destroys its units - detection confirmed as implemented, ✅ User decision (2026-11-30) (RULES.md 62.24).
- New state fields (`TimingWindow.event_ctx`, `ActiveCombat.assigning_losses` / `deferred_scores`) - restart
  the backend. Tests: `factions/test_rulings_nekro.py` (14 rulings, statuses removed from `rulings_status.json`).

## Nothing silent: public card reveals, automatic scores, deal-term editor, status step 3 (RULES.md 41, 47.7, 53, 2026-11-29)

- Public card reveals resolved by the engine: new `core/card_reveal.py` + `GameState.card_reveal`
  (`CardReveal`/`RevealedCard`: card, deck, outcome, `<kind>:<id>` source). Archaeological Expedition records the
  3 revealed cards and the fate of each (relic fragment gained / discarded). Activity: `card_revealed` facts (+
  `card_reveal_source`); a fragment gained that way is not told twice. UI: `CardRevealBanner` (in
  `NotificationArea`, for every player incl. the one who revealed) shows the cards face up (`CardFace` from
  `ExplorationOverlay`) with their fate in English; feed text "revealed X — gained as a relic fragment".
- Automatic secret objectives (`objective_events`): Activity `secret_scored` carries detail `auto`; the feed says
  "scored secret X automatically (its condition was just met)" and the toast reaches everyone incl. the scorer
  (`ActivityToasts.shouldToast`, also for `card_revealed`). Turning it into a Score / Not now decision is OPEN
  (RULES.md 41.5 - such a prompt would reveal the hand, 43.4).
- Status step 3 (R_status_phase notes/2): when the deck runs short and a player dealt its last cards is over the
  hand limit, the reshuffle waits (`StatusPhaseState.deferred_draws`, `status_phase.resume_draws` from
  `hand_limit.discard_excess`); steps 6–7 wait too. Panel notice "Action card deck ran out"; the fleet-pool notice
  names systems instead of positions. Fleet pool in step 5 and the hand limit were already enforced - R41 updated.
- Binding deal terms UI (RULES.md 47.7): `deals.term_offers` / `register_term_offers` (promissory notes that pass
  the dry run; Slumberstate sleeper with map targets) → `TransactionTableView.dealTermOffers`; `TradingTable`
  "Binding deal terms" editor (toggle / planet picked on the map), `TradeSummary` shows each term in English.
  Fix: the table API now carries `relics` / `secret_objectives` (relics picked in the UI were silently dropped).
- Rulings: `R_adjacency/rules-reference/4` closed (hyperlane tests), `R_deals/notes/3.3` = user decision (47.4
  stays, `na`), `R_status_phase/notes/2` tested.
- New state fields (`card_reveal`, `status.deferred_draws`) and view fields - restart the backend.
- Tests: `test_action_cards_economy.py`, `test_objective_events.py`, `test_status_phase.py`, `test_transaction.py`,
  `rulings_general/test_rulings_{deals,hyperlanes}.py`, `factions/test_titans.py`; vitest `CardRevealBanner`,
  `ActivityToasts.auto`, `dealTerms`.

## 2026-11-29 — R_abilities windows & "cannot", Ring 3 board edge, Watcher research (RULES.md 2, 41.4, 53, 54.16)

- "Cannot" arbiter (R_abilities rules-reference/6, 6.1): `rules_hooks.register_cannot` + `cannot_verdict` /
  `cannot_allows` — claims of every player, absolute over PERMIT, persistent > one-time, enabling > cancel. First
  point `action_cards.resolves`: Black Market Dealings "cannot be canceled" → no hold window (`card_hold`).
- REACTION window: declined offers wait in `GameState.declined_offers` and come back when another player resolves
  an ability in the same window (notes/8.4); Alice/Bob/Cheng interleaving tested (8.2); an ability still resolving
  is skipped by nested `fire` (`triggers._RESOLVING`, notes/7). "A player" audit over all card forms (notes/5) —
  fixed Confusing Legal Text (may choose yourself).
- Board edge designation (R_hyperlanes notes/1.2): `GameState.board_edge_ring` (`/game/new` `board_edge_ring`) →
  `core/board_edge` → `HexGrid.is_edge`; closes Control the Borderlands / Populate the Outer Rim 6.2.
- Technology Rider picks the technology in the research window after a correct prediction (F_empyrean watcher/6;
  the other Research cards already deferred).
- Rulings closed: R_abilities rules-reference/6, 6.1, notes/5, 7, 8.2, 8.4; R_hyperlanes notes/1.2; F_empyrean
  watcher/6; C_objectives control-the-borderlands/6.2, populate-the-outer-rim/6.2.
- New state/request fields (`declined_offers`, `board_edge_ring`) — restart the backend.
- Tests: `rulings_general/test_rulings_r_abilities_windows.py`, `rulings_general/test_rulings_board_edge.py`,
  updated `test_triggers.py`, `test_rulings_r_abilities_coex.py`, `test_rulings_ac_agenda_riders.py`,
  `test_reactions_agenda.py`, `factions/test_empyrean.py`.

## 2026-11-29 — Window frame audit: controls in custom headers, no dead side strip (frontend)

- Root cause (Leadership and every strategy-card window): an untitled `ds/Modal` with window controls
  (`AppModal minimizable` + `withCloseButton={false}`) floated "−" in the corner and reserved
  `padding + 58px` down the WHOLE right side of the body, while the card view (`PromptShell`) drew its own
  header — a dead strip beside the content and a "−" detached from the header row.
- Fix: `ds/overlays` `WindowControlsHost` + `<WindowControls />`. A custom header (`PromptShell`, embedded
  `DecisionFrame`) hosts the window's "−"/"×" in its row; without a host the window shows a slim controls row
  above the body (never a side strip). Untitled floating windows drag by the body (now also `ComponentUseModal`).
- `PromptDock` uses the same host (no extra bar above the card header) and the shared `MinimizeButton` from
  `AppModal` (was an unstyled native button).
- Same bug in: `StrategyPrimaryStepModal` (all modal-mode primaries: Leadership, Diplomacy, Politics,
  Construction, Trade, Warfare, Imperial), `SecondaryDecisionModal` with a card view (Leadership, Diplomacy,
  Imperial secondaries); `PromptDock` (Diplomacy/Construction/Warfare dock steps, Construction secondary) had
  the extra "−" bar.
- `/dev/ui` gallery: "Strategy primary — Leadership", "Strategy dock — PromptDock", "Embedded + minimizable".
  Playwright audit of every gallery window at 1280×720 and 1920×1080: no dead strip, no horizontal overflow,
  nothing off screen.
- Tests: vitest `ds/overlays.test.tsx` (controls in custom header / fallback row / titled window); e2e 8/8.

## Audit fixes: rulings CLI, English coverage report, httpx2 (2026-11-30)

- `uv run python -m tests.rulings` no longer crashes with a raw `KeyError` on unknown input: `--help`/no args
  prints usage, an unknown faction or `C_`/`R_` file prints the valid names (exit 2).
- Hook coverage report (`src/audit/hook_coverage.py` -> `docs/POKRYCIE_HOOKOW.md`, `docs/pokrycie_hookow/*`)
  now generated in English (headings, columns, area names); file paths unchanged. The `tests/rulings.py`
  docstrings and the `rulings_debt.json` description are in English too. Hook descriptions in `hooki.md`
  still come from (Polish) hook docstrings.
- Dev dependency `httpx` -> `httpx2` (Starlette `TestClient` deprecation warning); `test_game_lock.py`
  imports `httpx2 as httpx`. After pulling: `uv sync --extra dev`.
- Not done (soft guideline, user decision): splitting `battle.py`, `game_state.py`, `production.py`,
  `rules_hooks.py`, `technology.py` (1,300-2,050 lines each).

## Pre-faction cleanup: decision-moment deal terms, timing emissions, Mercer slots, Keleres `ca` (2026-11-30)

- **Binding deal terms at the decision moment (RULES.md 47.7, R_deals notes 3.2 / 3.4):** new kinds in
  `core/hooks/deal_terms.py` — `space_cannon` (`fire: false` = pass, `fire: true` + `target` = fire; only while the
  giver is the current Space Cannon Offense responder) and `vote` (abstain / all votes for an outcome; only while the
  giver is `current_voter`, bound to the agenda id + outcome kind). Dry run on a clone at placement and at Ready, then
  performed before the exchange through the same central functions as the player's buttons. Editor offers only what
  passes now (planet outcomes = map pick). `rulings_status.json`: 0 `gap` entries.
  ⚠️ ASSUMPTIONS (R47.md 47.7): a deal shot uses no Plasma Scoring / GLS / extra-dice picks; a deal vote spends ALL
  ready planets with influence (Auto = spending), no Predictive Intelligence.
- UI: `dealTermText` reads the new terms in plain English (player names, outcomes named like the agenda window —
  `outcomeLabel` moved to `domains/agenda/outcomeLabel.ts` and shared); `sameTerm` compares every term field (two
  Space Cannon offers no longer toggle together).
- **Timing emissions (RULES.md 54.6):** `triggers.fire(..., WHEN)` at the central points for `planet.exhausted`,
  `economy.resources_spent`, `unit.coexist`, `combat.hits_produced`, `agenda.elected`, `game.faction_in_play`,
  `status.step` (LRR step names 1–8) and `strategy.cards_returned`; `EVENT_INFO.emitted_by` updated.
  `any_time` / `state.condition` = non-event windows (`timing_catalog.NON_EVENT_WINDOWS`); `unit.galvanized` deferred
  to B23 (`DEFERRED_EMISSION`). `OKNA_CZASOWE.md` regenerated: 0 unemitted discrete events. The "ready planets step"
  classifier filter now matches the emitted `ready_cards` step name.
- **Offer inputs:** count condition `oi.when_count_gte(key, n)` (`{"key", "min_count"}`) in `condition_met` and
  frontend `activeInputs`; Field Marshal Mercer `planet_N` appears (and is validated) only after N forces are picked.
  `AUDIT_OFFER_INPUTS.md` regenerated (Mercer no longer flagged).
- **Keleres cruiser code:** `FactionDef.starting_fleet` normalizes `ca` → `cr` at load
  (`models.normalize_starting_fleet`); `FLEET_CODE_TO_BASE_TYPE` no longer accepts `ca` (R02.md).
- Tests: `tests/test_timing_emissions.py`, `tests/test_keleres_fleet_codes.py`, `test_rulings_deals.py` (+4),
  `test_offer_inputs_structure.py` (+2), `test_nomad.py` (+1); vitest `useActionCard`, `DecisionFields`,
  `dealTerms` (+3).

## User decisions on open assumptions: private objective claims (2026-11-30)

- **Action/agenda secret objectives are no longer auto-scored (RULES.md 41.5, ✅ User decision 2026-11-30):**
  `objective_events.offer_secret_if_held` (was `score_secret_if_held`) records a private `ClaimableObjective` in
  `PlayerPrivateState.claimable_objectives`; the holder scores it with `POST /objectives/claim`
  (`objective_events.claim`) or lets it lapse — no public prompt, no auto-score, nothing in Activity until scored.
  Combat claims are bound to that combat (`combat_key`; dropped at the next `battle.start_combat`) and must be scored
  while its window is open; other claims last for the phase (also off-turn). One objective per combat checked at
  claim time. Not counted in `hidden_card_counts`. Removed `GameState.auto_scored` and the `secret_scored`/`auto`
  Activity detail + "scored automatically" toast. Hand endpoint: `claimableObjectives`.
- UI: `ClaimableObjectivesBanner` beside the hand dock (above the combat window), reusing the status panel's
  `ObjectiveRow`; `useBoardEditor.claimObjective`.
- Confirmed as implemented (⚠️ ASSUMPTION → ✅ User decision 2026-11-30): Alastor / Nekro stalemate detection and
  spread-group hit order (R62.md 62.24), coexistence hand-off = first candidate in resolution order (R40.md),
  Al'raith Ix Ianovar two map picks (R62.md). Deferred to the bot stage: bots and `deal_terms` (R47.md 47.7,
  `docs/bot/PLAN.md` B10); bots claiming objectives (`objective_events.claimable`, PLAN B5).
- New state field (`claimable_objectives`) and route (`/objectives/claim`) — restart the backend.
- Tests: `test_objective_events.py` (+8, rewritten for claims), `test_status_api.py` (claim API), converted event
  assertions in `test_objective_rulings.py`, Nekro/Yin/Mentak rulings, agendas/riders/meta rulings,
  `test_elimination.py`, `test_web_data.py`; vitest `ClaimableObjectivesBanner` (+3), `ActivityToasts.auto`.

## B21: Council Keleres (2026-11-30)

- **All three variants** (`keleresa` / `keleresm` / `keleresx`) in `core/hooks/factions/keleres.py`; rules in
  RULES.md 62.25. Setup: a variant never shares the table with its mentor faction (explicit clash = 422, random seats
  avoid it), and the starting-technology decision of RULES.md 16a is implemented.
- **New central points:** `rules_hooks.laws_blank`; Executive Order agendas in the action phase
  (`agenda_phase.agenda_speaker` / `voting_open`, also for bots); off-board planet cards
  (`GameState.offboard_planets`, `card_helpers.controlled` vs `controlled_cards`); tolls (`triggers.unpaid_toll`);
  `neighbors.extra`, `invasion.commit_blocked`, `payment.trade_goods_spent`, `agenda.voided`,
  `ProductionGrant.single_unit` / `restore_used`, `card_draw.reveal_and_draw_matching`.
- **UI:** Council window for Executive Order (trade goods as votes), Custodia Vigilia as a clickable `PlanetCard` in
  elect-planet votes, action cards in the reveal banner, Activity facts `executive_agenda` / `laws_blanked` /
  `commodities_as_tg`, board FX `overwing` / `covenant` / `archon` with sounds (no visual check in a browser yet).
- Every F_keleres ruling has a test. Not covered: Codex-only games (without Thunder's Edge) use the `iihq`
  technology, which has no hooks.
- New state fields and an `/agenda/vote` field - restart the backend.
- Tests: `test_keleres.py`, `test_flows_keleres.py`, `test_setup_factions.py` (+1), `test_activity.py` (+2); vitest
  `describeActivity.keleres`, `keleresFx`, `KeleresFxMarks`.

## 2026-11-30 — B22: The Deepwrought Scholarate (RULES.md 62.26)

- Every component in `core/hooks/factions/deepwrought.py`; both starting technologies are researched
  at setup (the Keleres Tribunii choice waits for them).
- **New central points:** `core/oceans.py` (ocean cards: spent / voted like planet cards, never
  planets; synced after every step), `InvasionState.coexist_planets` + `invasion.HOLDS_INVASION`,
  `technology.RESEARCH_GRANT` / `cost_discounts` / `replace_technology` / `purge_from_deck`,
  `movement.route_bonus`, `promissory_play.stays_after_elimination`.
- **General rule added (R_coexistence notes 3, 10-11):** an already coexisting attacker who commits
  more forces now chooses: keep coexisting or start a ground combat (was: forced combat).
- **UI:** "Coexisting" invasion outcome, Doctor Carrina skip and Aello discount toggles in
  `TechnologyOverlay`, ocean cards in production payment, facts `ocean_card` / `coexisting` /
  `eanautic_dive`, board FX `wavefunction` / `tide` / `dive` with sounds (checked in a headless
  browser on a harness page, not in a full game).
- Tests: `test_deepwrought.py`, `test_flows_deepwrought.py`, `test_activity.py` (+1); vitest
  `deepwroughtFx`, `describeActivity.deepwrought`, `techModel` (+1). Every F_deepwrought ruling has a
  test; R_exhausted / R_readied / F_nekro entries waiting for this faction are closed.
- New state fields (`ocean_cards`, `ocean_planets`, `coexist_planets`) - restart the backend.

## User decisions on open assumptions, implemented (2026-11-30)

Source: `docs/ASSUMPTIONS_OTWARTE.md` (A–G); bot AI (R36, R65) and lobby/network (R44) deferred.
Visibility principle (R34): every fired trigger/effect shows an Activity entry, banner or notice.

- **Data, setup and decks (R30, R37, R46, R47, R52):** the `codex1` War Machine copy in `theodisi.json`
  is no longer loaded (37.3). Setup shuffles every deck including agenda and relic; deck and discard
  piles appear in the card pool and reshuffles in Activity (`deck_reshuffled`; `tests/test_deck_setup.py`).
  Diplomacy with empty reinforcements asks for the command-sheet pool, with Auto (`hooks/diplomacy_tokens.py`).
  A queued Follow only announces intent; the secondary window opens normally on that player's turn.
  The Custodians removal checks that a landing is possible; an abandoned landing returns the token,
  the VP and the payment (`POST /tactical/invasion/custodians/cancel`, fact `custodians_returned`).
  Voting deals are never binding (the `vote` deal term is gone).
- **Combat, retreat, coexistence (R38, R39, R40):** retreating players choose cargo and, with empty
  reinforcements, the pool (`RetreatCard`; engine defaults only for bots). Bombardment on a planet
  with several defenders requires a target per unit (player chips on the planet card). Coexistence
  ground combats are explicit (`invasion.declare_combat`, `POST /tactical/invasion/declare`): controller,
  coexisting player and follow-up combats after a win; committing alone no longer starts one, except
  under Slumberstate Computing. Space Cannon Auto, Dimensional Tear 6/12 fighters and Annihilator
  Bombardment were already implemented — marked ✅.
- **Official cards and STOP (R43, R51, R53):** all 140 official action cards and 50 `agendas_pok`
  agendas are engine-resolved (guard `tests/test_official_cards_engine.py`; `manual` only for fan
  variants). Agenda `COUNTED` pause always on. Courageous to the End: the ship owner chooses (Auto =
  cheapest; generic `auto` for multi-picks). Sabotage playable after passing. Public Disgrace also in a
  normal window right after a pick (`strategy_card_returned`). Crash Landing on Space Cannon and card
  kills (`crash_site`). Refit Troops always places a mech per chosen infantry.
- **Factions (R62):** Tungstantus announces its +1 TG; Omniopiares tolls only on a regular Commit Ground
  Forces; Ta Zern strips a Valefar Assimilator copy (token stays); Doctor Carrina's "non-home planet" =
  on-board planet outside every home system. Dimensional Splicer, The Cavalry and The Tribunii verified.
- **Engine tests:** `tests/engine/driver.py` reshuffles agenda/relic decks from the test seed after
  `/game/new` (`agenda_top` puts chosen cards on top); `bots_6p_agenda` uses Redistribution for `agenda_discard`.
- New routes and state fields (`custodians_payment`, `last_strategy_pick`, `crash_site`, optional
  coexistence combats) — restart the backend. Bots do not yet use the new cancel/declare routes.

## Construction & Warfare: upstream TE rulings, audit and fixes (2026-11-30)

- **Rules source:** `rules_tirules/R_construction.md` / `R_warfare.md` (+ their `tirules.json` entries)
  replaced 1:1 with the official Thunder's Edge text from upstream `tirules` (`015e4a9`), using the
  `scripts/scrape_tirules.py` parser on just these two topics; local TE adaptations and
  `local_adaptation` are gone (`SOURCE.md`, RULES.md 30.4/30.11/30.12).
- **Fixes:** Construction primary placements are optional ("may": `planet: null`, UI "Skip");
  Warfare secondary produces with EVERY unit with PRODUCTION in the home system (not only docks);
  a turn ended during the Warfare tactical action (Nullification Field, Minister of Peace, forced
  Coalescence combat) no longer crashes — the rest of Warfare resolves and the turn is marked ended
  (`GameState.turn_ended_early`, `action_budget.mark_turn_ended`: no further action, only End turn).
- **Tests:** all 20 rulings in `tests/rulings_general/test_rulings_strategy_te.py`; `R_construction`
  and `R_warfare` removed from `rulings_debt.json` (`GENERAL_DEBT_LIMIT` 89 → 87).
- New state field `turn_ended_early` — restart the backend.

## B23 Last Bastion (2026-11-30, RULES.md 62.27)

- **Galvanize (central, `core/galvanize.py`):** `SystemState.galvanized_units` (shape of `damaged_units`), supply
  7 owned through the Galvanize ability (hook `galvanize.tokens`); tokens move with their units and return when the
  unit leaves the board (`unit_ops`); +1 die for combat, AFB, SPACE CANNON and BOMBARDMENT groups; event
  `unit.galvanized` emitted (last deferred event gone). `UNIT_DESTROYED` ctx carries `galvanized`.
- **Faction module `hooks/factions/bastion.py`:** Liberate (now / after exploring choice; captured planets are
  exhausted BEFORE "after you gain control" abilities - `control.set_planet_control(exhausted=)`), Phoenix Standard,
  Proxima Targeting VI (`bombardment.cancel_hits`, `combat_bombardment.fixed_roll`, round-start hit assignment
  `battle.add_round_start_hits`), Helios V1/V2 (`planet.resource_bonus` in `planet_stats`), The Egeiro, A3 Valiance,
  Dame Briar (cooperative pull), Nip and Tuck (`action_cards.sabotage_immune`, `technology.assimilator_protected`),
  Lyra Keen (table roll; waits for the opponent's assignment - ruling 5), Raise the Standard (new end-of-combat
  reaction window), The Icon (map pick; limits wait while it is pending - `limits.defer_while_offered`).
- **UI:** map galvanize badges from web-data `unitStates`, token supply `galvanizeTokensReinf`; Activity facts
  `galvanized` / `icon_rally`; board FX `apollo` (hero), `galvanize`, `icon` (`BastionFxMarks.tsx`).
- **Tests:** `tests/factions/test_bastion.py` (every F_bastion ruling + card sentence), `test_flows_bastion.py`
  (8 interactive components), `test_activity.py`, `test_timing_emissions.py`, frontend `bastionFx.test.ts`,
  `BastionFxMarks.test.tsx`, `describeActivity.bastion.test.tsx`.
- ⚠️ Assumption left (RULES.md 62.27): Apollo needs a printed combat value. Gap: Jol-Nar commander rerolls are not
  offered for the Proxima roll. New state fields - restart the backend.

## Galvanized units: four states, the owner chooses (2026-11-30, RULES.md 62.27)

- **User decisions:** identical units are distinguished by damaged / galvanized; Proxima = a new second roll against
  your own forces; Dame Briar may galvanize structures.
- **`core/unit_states.py`:** `States` (plain / damaged / galvanized / both), new field
  `SystemState.galvanized_damaged`; `unit_ops.remove_units` / `transfer_units` take the choice and own every change
  (`damage.move_damage`, `galvanize.move_tokens` removed). Optional `galvanized` in the move, move-batch, retreat,
  landing, hit assignment (combat, Space Cannon, bombardment, defense, step-by-step Sustain), fleet pool and
  capacity requests. `battle.LossParts` / `GalvanizedLosses`; Direct Hit hits the ship that sustained.
- **UI:** `entities/units/galvanized.ts` (split / merge rows, legal range), `DraftGalvanized`, `GalvanizedIcon`;
  battle ships keep their token (`shipIdentity`). Requests of games without galvanized units behave as before.
- **Fixes:** Phoenix Standard / Raise the Standard no longer offer a PDS or space dock after a ground combat
  (`battle.side_units`); the Wormhole Nexus flip keeps galvanize tokens; `GameState.adopt()` replaces
  `__dict__.update` (Pylance error).
- **Tests:** `tests/test_unit_states.py` (incl. brute force of every hit assignment), `test_bastion.py`,
  `test_flows_bastion.py` (API), frontend `galvanized.test.ts`, `battleAssign.galvanized.test.ts`,
  `DraftGalvanized.test.tsx`. New state field - restart the backend.

## Xander Alexin Victori III: inline opt-in (2026-11-30, RULES.md 62.25)

- **No pre-activation:** the opt-in travels with the payment's answer; Xander is exhausted inside
  `economy.spend_as_trade_goods` when commodities are spent. New: `core/spend_scope.py` (scope + read-only
  `potential()`), `core/spend_forms.py` (toggle added to forms automatically, `baseMax`). `Hook.fn` stays unwrapped
  (hooks are selected by identity) - `triggers` opens the scope. `window_use(deferred_cost=True)`.
- **Other players:** boost button -> the owner agrees -> approval only; their own payment exhausts Xander.
- **Fixed on the way:** Gila / Doctor Sucaban refunds turned spent commodities into trade goods.
- **UI:** one `CommoditiesSwitch` in every payment window; forms use the declared choice.
- **Tests:** `test_keleres.py`, `test_flows_keleres.py` (API), `PaymentPicker.commodities.test.tsx`. New API fields -
  restart the backend.

## B24 Crimson Rebellion (2026-11-30, RULES.md 62.28)

- **Breaches (central, `core/breaches.py`):** `SystemState.breaches_active` / `breaches_inactive` (several per
  system), supply 7; an empty supply takes an inactive one. Active breaches are edges of the map graph for everyone
  (`HexGrid.sync_breaches`, kind `breach`) and outlive the Rebellion.
- **New points:** `breaches.tokens`, `movement.wormholes_unusable` + `units.destroyed_in` (Sundered: units are
  destroyed inside `unit_ops`, before any control change; sweep in `step_settle`), `units.abilities_lost`
  (Quietus, one reader `core/unit_abilities.py`), `invasion.deploy_commit` + `invasion.apply_deploy_commit`
  (Revenant, `window_use(reserve=True)`), `ProductionGrant.type_limits` (Subatomic Splicer),
  `PlayerState.hero_ships` (Homesick Phantom). The Rebellion starts with its breakthrough and the Fracture roll.
- **Fixes on the way:** `tests/rulings.py` had no file for `crimson`, so its contract silently skipped all 34
  rulings. R_abilities notes 12 / 12.1 (status entries removed, now tests): granted or used unit abilities are shut
  down too (Void Armaments, Lightrail Ordnance, Geoform Titans, Custodian's Favour, planet PRODUCTION, Proxima).
  Touching systems that share a wormhole were blocked by wormhole laws (`HexGrid.linked_without_wormhole`).
- **UI:** breach / sever tokens on the map, `breachTokensReinf`, ships on the hero card (`heroShips`); Activity
  facts `breach_placed` / `breach_flipped` / `breach_removed` / `sundered` / `crimson_swap`; board FX `fragment`
  (hero), `breach` (4 stages), `mirrorswap`, `sundered`, `sever` (`CrimsonFxMarks.tsx`); flight leg `breach`.
- **Tests:** `test_crimson.py` (every F_rebellion ruling + card sentence), `test_flows_crimson.py`,
  `test_activity.py`, frontend `crimsonFx`, `CrimsonFxMarks`, `describeActivity.crimson`, flight tests.
- ⚠️ Assumptions to confirm (RULES.md 62.28): several breaches = the player picks which to flip; Ahk Ravin needs two
  different systems; neutral units count for the Ahk Siever unlock; a replaced / purged tile returns its breaches.
  New state and API fields - restart the backend.

## Hand dock: "Objectives" tab with public objectives (2026-11-30)

- The hand dock tab "Secrets" is now "Objectives": secret objectives in hand, then a vertical divider, then the
  revealed public objectives (stage I / stage II card backs and tones; click = the same `ObjectiveDetailsCard`
  as on the objectives board, with progress). The tab count includes both. Frontend only (`HandCard` `TileKind`).

## Review fixes: Splicer, Ahk Ravin galvanized choice, Quietus AFB, Xander approvals (2026-11-30)

- **Subatomic Splicer:** not offered while another production is open (offer could only fail on acceptance).
- **Ahk Ravin:** a swapped ship from a group with and without galvanize tokens gets one option per variant;
  for each such cargo group a "Galvanized <unit> among those transported" number field (RULES.md 62.27).
  Choices are validated before anything moves.
- **Quietus:** a side with only a granted AFB (`combat.afb_extra`) that lost its abilities no longer opens an
  empty AFB step.
- **Xander Alexin Victori III:** spending it also drops the owner's unused approvals for other players.
- Hacan hero label fixed ("Harrugh Gefhara ends"); R62.md 62.27: Jol-Nar commander rerolls are NOT offered for
  the Proxima Targeting VI roll (user decision).

## Boosts audit: Letani Ospha, owner panel gaps, Visionaria Select (2026-11-30)

- **Letani Ospha** was not broken: it is an `ACTION:`, so other players see it in Boosts only during the
  Arborec's turn (RULES.md 31.8, 54.15 e); verified end to end (request -> deal limited to the requester's
  ships -> the ship's owner picks the replacement) in `tests/test_cooperative_specs.py`.
- **Owner's settings panel** (`cooperative.owned`) now also lists pull technologies and faction units that are
  not playable right now: Aetherstream, Dynamo, Watcher and Icarus Drive were missing, so their terms
  (ask / standing / self) could not be set.
- **Visionaria Select** (Deepwrought breakthrough, ticked in the checklist) registered as a mutual cooperative
  `ACTION:` component. Jae Mir Kan stays a core rule (no requestable effect); Firmament / Obsidian / Ral Nel
  agents wait for their factions. RULES.md 54.15 e updated.

## Boosts: a requested agent is the owner's, also for the Yssaril (2026-11-30)

- **Bug:** a Yssaril requesting another player's pull agent (e.g. Captain Mendosa) on its own activation also
  had Ssruu's copy of that agent as its own offer, with the same name. Under `ask` the copy kept the REACTION
  window on the Yssaril (the owner could not answer the deal), so the Yssaril accepted the copy and Ssruu was
  exhausted instead of the owner's agent. The deal itself always resolved as the owner (verified).
- **Fix (RULES.md 54.15 g):** requesting a boost sets aside the requester's own pending offers of the same
  component (`cooperative._set_aside_own_copies` -> `triggers.set_aside_offer`), so the owner decides at once
  and only the deal remains. A copied agent's offer is named after the leader used ("Ssruu (as Captain
  Mendosa)", `offers._proxy_name`; also on a deal sold by the Yssaril).
- Tests (`tests/test_cooperative.py`): `ask` / `standing` hook agent (Mendosa), window-use component agent
  (Carth, both modes), Ssruu used directly still exhausts Ssruu, offer naming.
