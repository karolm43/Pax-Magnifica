---
id: T-0655
title: PAX 1.1 leaders and notes - Emissary Taivra, Imperial Seal, Support for the Throne, Malevolency
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game Emissary Taivra lets you pick wormhole types that replace the active system's own wormholes for the
tactical action, Mathis Mathinus' Imperial Seal only fires off another player's strategic action, Support for the
Throne follows its reformatted text (1 VP per token, tokens discarded on return), and Malevolency can only be
passed at the end of your own tactical action.

## Context

- Rules: `docs/rules_pax/C_leaders.md:226-240,349-356`, `C_promissory_notes.md:55-78,159-168`,
  `F_firmament.md:135-140`, `docs/rules/R67.md:126,192-194,539-542,577-585` after T-0648 (P13, P15, P18, P19).
- New texts:
  - `bsp_ghostagent` (leaders) window "After a player activates a system that contains a non-delta, non-epsilon wormhole:", text "You may exhaust this card; if you do, choose any number of wormhole types on the game board. During this tactical action, players ignore all wormholes in the active system and treat that system as containing 1 wormhole of each chosen type."
  - `bsp_winnuhero` window "After you perform the secondary ability of another player's strategy card during their strategic action:", text "You may purge this card to perform the primary ability of that strategy card."
  - `<color>_bsp_sftt` (promissory_notes): "When you receive this card from the [color] player, place it faceup in your play area.\n\nAfter the \"Score Objectives\" step, if this card has no tokens and your own \"Support for the Throne\" is not in the [color] player's play area, place 1 of your control tokens on it, or 2 if no other \"Support for the Throne\" has a token.\n\nThis card gives you 1 victory point for each token.\n\nIf the [color] player is eliminated, or if you activate a system that contains any of their units, discard the tokens and return this card to that player."
  - `bsp_malevolency`: "At the end of your tactical action:\n\nSpend 1 influence to give this card to your neighbor; you can use this ability even if you are the Obsidian player.\n\nAt the end of the status phase, if this card is in your hand and you are not the Obsidian player, you must reveal it and remove 1 command token from your fleet pool. Then, take it back to your hand." (the `_x0003_` glyph disappears).
- Code:
  - Taivra `src/core/hooks/factions/ghost.py:751-945` (types 754-760, choices 777-788, cut pairs 860-935);
    wormhole layer `src/core/board_graph.py` (`unit_wormholes`, `wormholes_at`).
  - Imperial Seal `src/core/hooks/factions/winnu.py:811-849`; strategic action context `src/core/strategic_action.py:701,845`.
  - SFTT `src/core/hooks/promissory_pax.py:1436-1570` (token count rule "no other SFTT has a token", P18),
    `src/core/elimination.py:195-196`, `src/core/promissory_play.py:676-707`.
  - Malevolency `src/core/hooks/promissory_pax.py:519-563` (condition 526-530: active player only), firmament helpers.
- Tests: `tests/test_pax_leaders_b.py:130-170,289,578-620,1533-1700,2017-2064`, `tests/test_pax_gate_leaders.py:526-600`,
  `tests/test_pax_promissory_notes.py:246-328,860-952,1446-1469,1704-1968`, `tests/factions/test_flows_ghost.py:298`,
  `tests/factions/test_flows_winnu.py:123-168`, `tests/factions/test_flows_firmament.py:475`.
- Guards: flow coverage, activity, ruling coverage, actor guard.
- Depends on T-0648, T-0654 (`winnu.py` shared), T-0647 (`leaders/black_spectrum.json` shared).
- T-0648 dropped `C_promissory_notes/malevolency/4` in PAX 1.1; remove or rewrite its citation at `tests/factions/test_flows_pax_notes.py:909`.

## Steps

1. Data texts above.
2. Taivra (P13 as changed by the user 2026-12-16): trigger needs a wormhole that is neither delta nor epsilon;
   input = at least 1 of the alpha / beta / gamma types present on the board (delta and epsilon are never
   offered, an empty choice is refused with `ValueError`); for the tactical action the active system's own
   wormholes are ignored for every player and it holds exactly the chosen types.
3. Imperial Seal (P15): offered only after you resolve the secondary of another player's card during that player's
   strategic action.
4. SFTT (P18): 2 tokens only if no Support for the Throne anywhere (incl. other copies you hold) has a token; text
   and Activity wording "tokens discarded" on return.
5. Malevolency (P19): give offer only at the end of the holder's own tactical action.
6. Tests per card + wording-vs-code table in `## Result`.
7. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each card behaves per its new text in PAX; official versions unchanged.
- Taivra: choosing only beta in an alpha system makes it adjacent to beta systems and no longer to alpha systems for
  that action; an empty choice or a delta/epsilon choice is refused (tests).
- Malevolency is not offered at the end of another player's tactical action (test).
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/test_pax_promissory_notes.py tests/factions/test_flows_ghost.py tests/factions/test_flows_winnu.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- T'ro (T-0647, wording only). Other leaders.

## Result

status: done. No commit made.

### Changed files

- `assets/data/leaders/black_spectrum.json` - `bsp_ghostagent` and `bsp_winnuhero` windows/texts from the ticket.
- `assets/data/promissory_notes/black_spectrum.json` - `<color>_bsp_sftt` and `bsp_malevolency` texts from the ticket.
- `src/core/hooks/factions/ghost.py` - PAX Taivra: non-delta/non-epsilon trigger via `_taivra_ready`; inputs offer one
  `types` multi-choice of alpha/beta/gamma present on the board (`pax_taivra_inputs`); empty or delta/epsilon choices
  raise `ValueError` (`pax_taivra_choices`); the effect ignores the hub's raw wormholes for every player and adds
  exactly the chosen types (`pax_taivra_action_wormholes`), links chosen types (`pax_taivra_adjacent`) and cuts
  wormhole-only edges of ignored types (`_pax_taivra_cut_pairs` / `pax_taivra_cut`). Official `_taivra_ready` path
  unchanged.
- `src/core/hooks/factions/winnu.py` - PAX Imperial Seal `_mathis_pax_ready` requires the secondary of another
  player's strategy card (active player, card ownership) with a matching `STRATEGY_SECONDARY` window during that
  player's strategic action, rejecting the hero secondary window (`HERO_KEY`).
- `src/core/hooks/promissory_pax.py` - SFTT: 2 tokens only when no other SFTT copy has a token
  (`_other_copy_has_token`, every copy counts); return wording `discarded N control token(s), lost N VP`;
  `promissory_play.receive_from_owner(SUPPORT, variant=PAX)`; Malevolency PAX condition rejects a window whose
  subject is not the holder.
- `src/core/promissory_play.py` and `src/core/promissory_notes.py` - immediate neighbours of the SFTT text: variant
  `receive_from_owner` gate and passing the giver into `on_received` so the note is placed faceup only when received
  from its `[color]` owner (official behaviour unchanged without the gate).
- `docs/PAX_COVERAGE.md` - regenerated with `uv run python -m src.audit.pax_coverage --write`.
- `tests/pax_rulings_status.json` - removed the six T-0655 `todo` entries now cited by tests.
- `tests/test_pax_leaders_b.py` - Taivra PAX inputs/trigger/adjacency/cut/replacement tests and `_ghost_agent_case`;
  `_winnu_hero_case` setup/act updated to the P15 secondary window.
- `tests/test_pax_gate_leaders.py` - Mathis P15 positive/negative tests (own secondary, wrong card, no window, hero
  secondary window).
- `tests/test_pax_promissory_notes.py` - P18 token-copy rule, discard wording, received-from-owner test, direct
  Malevolency condition test.
- `tests/factions/test_flows_ghost.py` - PAX Taivra flow selects a type; the stale PAX Sai Seravus flow seeds the
  T-0653 exhausted Light/Wave Deflector passage permit (and the rival declines the LWD exhaust offer) so the flagship
  allow scenario reaches its window under the current PAX LWD rules.
- `tests/factions/test_flows_pax_notes.py` - Malevolency flow asserts the give clause is not offered at another
  player's tactical action end (P19); dropped `/4` citation.
- `tests/test_pax_windows_guard.py` - expected windows for `bsp_ghostagent` and `bsp_winnuhero` follow the new texts.
- `tests/test_pax_literal_guard.py` - `<color>_sftt` module registration count updated for the new
  `receive_from_owner` registration.

### Wording vs code

| card | clause | code | matches? | test |
|---|---|---|---|---|
| `bsp_ghostagent` | trigger: non-delta, non-epsilon wormhole in active system | `ghost.py` `_taivra_ready` PAX branch | yes | `tests/test_pax_leaders_b.py::test_taivra_pax_needs_a_non_delta_wormhole_delta_does_not_stop_it` |
| `bsp_ghostagent` | choose any number of types on board; delta/epsilon never offered; empty refused | `pax_taivra_inputs` (alpha/beta/gamma present board, multi min 1), `pax_taivra_choices` (`ValueError`) | yes | `tests/test_pax_leaders_b.py::test_taivra_pax_inputs_offer_only_board_alpha_beta_gamma`, `::test_taivra_pax_refuses_empty_and_delta_epsilon_choices` |
| `bsp_ghostagent` | during the action every player ignores the active system's own wormholes and treats it as containing 1 of each chosen type | `pax_taivra_action_wormholes` (`-raw` + chosen), `pax_taivra_adjacent`, `_pax_taivra_cut_pairs`/`pax_taivra_cut` | yes | `tests/test_pax_leaders_b.py::test_taivra_pax_chosen_types_replace_the_hubs_own_wormholes`, `::test_taivra_pax_including_links_every_player_this_action`, `::test_taivra_pax_reaches_the_inactive_nexus_and_moving_there_flips_it`, `tests/factions/test_flows_ghost.py::test_pax_taivra_reshapes_wormholes` |
| `bsp_winnuhero` | after the secondary of another player's strategy card during their strategic action; purge to perform that primary alone | `winnu.py` `_mathis_pax_ready` + `imperial_seal_pax` | yes | `tests/test_pax_gate_leaders.py::test_pax_mathis_offered_after_secondary_performs_primary_alone`, `::test_pax_mathis_requires_the_other_players_strategy_secondary_in_that_action`, `tests/factions/test_flows_winnu.py::test_pax_mathis_after_a_real_secondary` |
| `<color>_bsp_sftt` | placed faceup only when received from its `[color]` owner | `promissory_pax.py` `receive_from_owner(SUPPORT, variant=PAX)`, `promissory_play.on_received` giver gate, `promissory_notes.transfer` passes giver | yes | `tests/test_pax_promissory_notes.py::test_pax_support_placed_faceup_only_when_received_from_its_owner` |
| `<color>_bsp_sftt` | after Score Objectives: 1 token, or 2 if no other SFTT has a token; every copy counts; 1 VP/token continuously; tokens discarded on return | `promissory_pax.py` `support_tokens` / `_other_copy_has_token` / `_sftt_lose` / `settle_eliminated` | yes | `tests/test_pax_promissory_notes.py::test_support_extra_token_counts_every_copy_including_the_same_holders`, `::test_support_for_the_throne_tokens_and_loss`, `::test_pax_support_activation_loses_the_tokens_and_returns_the_card`, `::test_pax_support_elimination_loses_the_tokens_and_returns_the_card` |
| `bsp_malevolency` | give clause only at the end of the holder's own tactical action; status reveal unchanged; glyph gone from text | `promissory_pax.py` `_malevolency_condition_pax`, `assets/data/promissory_notes/black_spectrum.json` | yes | `tests/factions/test_flows_pax_notes.py::test_pax_malevolency_gives_the_note_to_a_neighbor`, `::test_pax_malevolency_at_the_end_of_any_players_tactical_action`, `tests/test_pax_promissory_notes.py::test_pax_malevolency_condition_rejects_another_players_tactical_action`, `::test_pax_malevolency` |

### Anti-vacuity

All temporary reverts were done with the edit tool only (no `git stash`/`checkout`/`restore`/`reset`); each was
restored before the final green run.

1. **Taivra trigger excludes epsilon** - reverted `ghost.py` `_taivra_ready` PAX branch to `{_DELTA}` only:
   `test_taivra_pax_needs_a_non_delta_wormhole_delta_does_not_stop_it` failed at
   `tests/test_pax_leaders_b.py:1565` (`assert not True`). Restored -> passed.
2. **Taivra empty/delta/epsilon refusal** - removed the two `ValueError` checks in `pax_taivra_choices`:
   `test_taivra_pax_refuses_empty_and_delta_epsilon_choices` failed at `tests/test_pax_leaders_b.py:314`
   (`DID NOT RAISE ValueError`). Restored -> passed.
3. **Taivra delta/epsilon never offered** - reverted `_pax_taivra_types` to `_WORMHOLE_TYPES`:
   `test_taivra_pax_inputs_offer_only_board_alpha_beta_gamma` failed at `tests/test_pax_leaders_b.py:1646`
   (`['ALPHA','BETA','GAMMA','DELTA','EPSILON'] == ['ALPHA','BETA','GAMMA']`). Restored -> passed.
4. **Taivra ignores the hub's own wormholes in `wormhole_list`** - removed the `-raw` entries in
   `pax_taivra_action_wormholes`: same test failed at `tests/test_pax_leaders_b.py:1657`
   (`['ALPHA','BETA'] == ['BETA']`). Restored -> passed.
5. **Taivra cuts ignored-type wormhole edges** - disabled `_pax_taivra_cut_pairs`:
   `test_taivra_pax_chosen_types_replace_the_hubs_own_wormholes` failed at `tests/test_pax_leaders_b.py:1678`
   (`assert '501' not in {'101','103','501','502'}`). Restored -> passed.
6. **Taivra chosen-type extra adjacency** - made `pax_taivra_adjacent` return an empty set:
   `test_taivra_pax_including_links_every_player_this_action` failed at `tests/test_pax_leaders_b.py:1705`
   (`assert '502' in {'101','103','501'}`). Restored -> passed.
7. **Imperial Seal P15 narrower trigger** - reverted `winnu.py` `_mathis_pax_ready` to the old
   player/ability/initiative/ready check:
   `test_pax_mathis_requires_the_other_players_strategy_secondary_in_that_action` failed at
   `tests/test_pax_gate_leaders.py:593` (`assert not True`). Restored -> passed.
8. **SFTT every-copy token rule** - restored the old same-holder-token exemption (`token != holder`):
   `test_support_extra_token_counts_every_copy_including_the_same_holders` failed at
   `tests/test_pax_promissory_notes.py:1205` (`['p2','p2'] == ['p2']`). Restored -> passed.
9. **SFTT discard wording** - reverted `_sftt_lose` detail to `lost N VP and their tokens`:
   `test_pax_support_activation_loses_the_tokens_and_returns_the_card` failed at
   `tests/test_pax_promissory_notes.py:1907` (`'discarded 2 control token(s)' in 'lost 2 VP and their tokens'`).
   Restored -> passed.
10. **SFTT placed only from its owner** - disabled the `receive_from_owner` giver gate in `promissory_play.py`:
    `test_pax_support_placed_faceup_only_when_received_from_its_owner` failed at
    `tests/test_pax_promissory_notes.py:1946` (`assert 'red_sftt' in []`). Restored -> passed.
11. **Malevolency own-action condition** - removed the subject check in `_malevolency_condition_pax`:
    `test_pax_malevolency_condition_rejects_another_players_tactical_action` failed at
    `tests/test_pax_promissory_notes.py:345` (`'You have no neighbors to give Malevolency to.' == 'Malevolency is played at the end of your own tactical action.'`).
    Restored -> passed.
12. **Malevolency P19 flow (text + condition)** - temporarily restored the old text `At the end of a tactical
    action:` and removed the condition subject check: `test_pax_malevolency_at_the_end_of_any_players_tactical_action`
    failed at `tests/factions/test_flows_pax_notes.py:928` (`assert not True`). Restored both -> passed.
13. Data-only wording/window changes (Taivra/Mathis windows, SFTT text) are pinned by `test_pax_windows_guard.py`
    and the behaviour tests above; no separate test revert applied to pure text clauses.

### QA

Executed in this session; all green:

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/test_pax_promissory_notes.py tests/factions/test_flows_ghost.py tests/factions/test_flows_winnu.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py tests/test_pax_coverage.py tests/test_pax_literal_guard.py tests/test_pax_catalogue_guard.py tests/test_tickets.py tests/test_pax_ruling_coverage.py tests/factions/test_flows_pax_notes.py tests/test_pax_windows_guard.py --tb=short
# 2171 passed in 133.86s

uv run ruff check src tests
# No issues found

uv run mypy src/core
# No issues found

cd frontend
npx tsc --noEmit -p tsconfig.app.json
# TypeScript: No errors found

npx vitest --run src/domains/game-shell/components/ActivityPanel
# PASS (201) FAIL (0)
```

Skipped checks: e2e/Playwright not run (ticket says no e2e; no frontend files touched).

### Notes

- `src/core/promissory_notes.py` (pass `giver_id` to `on_received`) and `src/core/promissory_play.py` (variant
  `receive_from_owner` gate) were touched as the immediate central neighbour named in `## Context`; required to
  implement the SFTT "received from the [color] player" clause without changing official behaviour. No frontend,
  e2e, or other-ticket files were touched.
- `tests/factions/test_flows_ghost.py::test_pax_sai_seravus_may_allow_passage` was stale against the T-0653 PAX
  Light/Wave Deflector text (ready LWD no longer permits passage without its exhausted movement); the test now seeds
  that permit and declines the rival's LWD exhaust offer so the Sai allow scenario is exercised under current PAX
  rules. No Sai production code changed.

### Attempt 2

status: done. No commit made.

Reviewer changes addressed:

- **Real pending-window assertions restored** (`tests/test_pax_gate_leaders.py`): removed both manual
  `state.pending_window = None` clears. `test_pax_mathis_offered_after_secondary_performs_primary_alone` now asserts
  `state.pending_window is None` right after the purge; `test_pax_mathis_primary_is_not_a_strategic_action_for_acquiescence`
  likewise asserts the closed window before `acquiescence_window(state) == []` and `_acq_condition(...)`.
- **Production change for that assertion** (`src/core/strategic_action.py`, `begin_hero_primary`): the hero's primary
  now calls `timing.clear_windows(state)` before starting, so it actually replaces/closes the secondary window it was
  accepted from. Official hero (ACTION) has no open window and is unchanged.
- **NIT (a)** (`tests/factions/test_flows_pax_notes.py`): after confirming Malevolency is not playable at another
  player's tactical-action end, the flow now POSTs `/promissory/play` and asserts HTTP 422 plus the note remaining in
  the holder's hand.
- **NIT (b)** (`src/core/hooks/promissory_pax.py`): the comment above the PAX Malevolency condition now quotes
  `At the end of your tactical action:` and the status wording without the `_x0003_` glyph.
- **NIT (c)** (`src/core/hooks/promissory_pax.py`): `_other_copy_has_token` now resolves each `promissory_tokens`
  key and counts only Support for the Throne copies; added
  `test_support_extra_token_ignores_tokens_of_other_promissory_notes` and added the new scope to
  `tests/test_pax_literal_guard.py` (`<color>_sftt` registration count 1).
- **NIT (d)** backend restart + save compatibility: the backend must be restarted to load the changed hunks before
  resuming saves. No state fields changed; all saves are schema-compatible. An old save taken mid-tactical-action with
  a PAX Taivra `pax_link` effect using the old `{"include": [...], "exclude": [...]}` payload is accepted but its
  remaining reshaping is a no-op under the new `{"types": [...]}` hook (documented, not silently reinterpreted,
  because old exclude-all cannot map to the new "at least one chosen type" rule). All other saves resume normally.

Changed in Attempt 2: `src/core/strategic_action.py`, `src/core/hooks/factions/winnu.py` (only temporary anti-vacuity
revert, restored), `src/core/hooks/promissory_pax.py`, `tests/test_pax_gate_leaders.py`,
`tests/test_pax_promissory_notes.py`, `tests/test_pax_literal_guard.py`, `tests/factions/test_flows_pax_notes.py`.

Anti-vacuity (Attempt 2; edit-tool only, restored before final run):

1. **Restored window assertions** - temporarily skipped `strategic_action.begin_hero_primary(...)` in
   `winnu.py::imperial_seal_pax`:
   `test_pax_mathis_offered_after_secondary_performs_primary_alone` failed at
   `tests/test_pax_gate_leaders.py:570` (`assert TimingWindow(window_type=STRATEGY_SECONDARY, ...) is None`) and
   `test_pax_mathis_primary_is_not_a_strategic_action_for_acquiescence` failed at
   `tests/test_pax_gate_leaders.py:640` (same assertion). Restored the call -> both passed.
2. **SFTT copy filter** - temporarily reverted `_other_copy_has_token` to count every token key:
   `test_support_extra_token_ignores_tokens_of_other_promissory_notes` failed at
   `tests/test_pax_promissory_notes.py:887` (`assert ['p2'] == ['p2', 'p2']`). Restored the resolved-template filter
   -> passed.
3. **Flow HTTP 422** - the P19 refusal path was already anti-vacuity checked in Attempt 1 (old text + condition made
   Malevolency playable); the new 422 assertion exercises the same refusal through `/promissory/play`.

QA (Attempt 2, all run this session):

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/test_pax_promissory_notes.py \
  tests/factions/test_flows_ghost.py tests/factions/test_flows_winnu.py tests/factions/test_flows_firmament.py \
  tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py \
  tests/test_pax_coverage.py tests/test_pax_literal_guard.py tests/test_pax_catalogue_guard.py tests/test_tickets.py \
  tests/test_pax_ruling_coverage.py tests/factions/test_flows_pax_notes.py tests/test_pax_windows_guard.py --tb=short
# 2172 passed in 133.09s

uv run ruff check src tests
# No issues found

uv run mypy src/core
# No issues found

cd frontend
npx tsc --noEmit -p tsconfig.app.json
# TypeScript: No errors found

npx vitest --run src/domains/game-shell/components/ActivityPanel
# PASS (201) FAIL (0)
```

### Attempt 3

status: done. No commit made.

Full-QA blockers fixed (outside-ticket files touched only for these three fixes):

1. **mypy typing**
   - `tests/test_pax_leaders_b.py` (T-0655): annotated the Taivra bad-params list as
     `list[dict[str, Any]]` (fixes `Need type annotation for "params"`).
   - `tests/test_pax_lucky_shot_burial_sites.py` (caused by T-0652): narrowed the two
     `rules_hooks.inputs_for(...)` results with `assert ... is not None` instead of `type: ignore`.
2. **Shielding relic test vs PAX Lucky Shot timing (caused by T-0652)**
   - `tests/test_relics.py::test_shielding_pax_action_card_keeps_the_owners_ship`: updated the setup to
     the PAX 1.1 Lucky Shot decided by T-0652 - p1 has a Space Cannon Defense roll logged on a planet in
     active system 102, and the effect is played with that defense window context targeting
     `102|space|p2|destroyer`. The Shielding assertion is unchanged and still checks that the destroyer
     survives and `metalivoidshielding` is purged. No production code was changed.
3. **PAX lore audit regeneration**
   - Ran `uv run python scripts/gen_lore_template.py --pax --write` (no hand edits); regenerated
     `docs/PAX_LORE_AUDIT.md` to `248 of 275` (also synced the T-0655 text rows). `paxLore.ts` was
     rewritten identically (no diff, no frontend change).

QA (Attempt 3, all run this session):

```bash
uv run pytest -q -n auto --ignore=tests/engine --tb=short
# 11521 passed, 0 failed, 112 skipped in 461.72s

uv run mypy src tests
# Success: no issues found in 865 source files

uv run ruff check src tests
# No issues found
```

Targeted pre-check also passed: `tests/test_relics.py::test_shielding_pax_action_card_keeps_the_owners_ship`,
`tests/test_pax_lucky_shot_burial_sites.py`, `tests/test_gen_lore_template.py` (17 passed).
