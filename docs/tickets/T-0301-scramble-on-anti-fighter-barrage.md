---
id: T-0301
title: Scramble Frequency can be played after an Anti-Fighter Barrage roll
status: open
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When another player's Anti-Fighter Barrage hits, a player holding Scramble Frequency can drag it from the hand
before the hits are assigned; the roller rerolls all of their AFB dice on the table and the new hits replace the
old ones. Today the card cannot be played on AFB at all (known gap; user decision 2026-12-09: no gaps).

## Context

- Rules: `docs/rules/R53.md:245` (after T-0300), card text `assets/data/action_cards/action_cards.json:1264-1266`,
  ruling `docs/rules_tirules/C_action_cards.md:488-490` (all dice rolled for that ability).
- AFB today, `src/core/battle.py`:
  - roll loop `:860-983`; hits per group `count_hits(...)` `:900-901`, champion `:917-918`, remote `:936-937`,
    granted relic `:959-960`; entries stored in `combat.afb` `:966-971`; `UNIT_ABILITY_USED/AFTER` fired `:974-977`;
    pause only when an optional hook offered (`:978-982`, resumed at `:729-731`); else `_apply_afb` `:983`.
  - `_apply_afb` `:1219-1311`: hits only on fighters `:1267-1274` (Waylay: all ships `:1259-1266`,
    `hit_targets` `:1289-1291`); hits > 0 -> `afb_assign = True`, `pending_hits`, `CombatStep.ASSIGN` +
    `WindowType.COMBAT_ASSIGN_HITS` `:1282-1307`; no hits -> `_after_losses` `:1308-1311`.
- Windows: `src/core/hooks/reactions_combat.py:296-311` (ASSIGN step offers only `HITS_ASSIGNED/BEFORE`),
  `:325-339` (before the AFB roll), `:342` excludes the AFB assign step from the "after the rolls" window.
- Scramble today, `src/core/hooks/reactions_invasion.py`: `_scramble_ready` `:396-399` (window ctx key
  `scramble` is the only switch), `_ROLLED` `:465`, `declare_reaction("scramble", ...)` `:475`, effect
  `:791-810` dispatching to `space_cannon.reroll_pending` / `invasion.reroll_pending_defense` /
  `invasion.reroll_pending_bombardment`; window provider pattern to mirror: `offense_windows` `:279-301`.
  Reroll pattern to mirror: `src/core/space_cannon.py:1333-1396` (`reroll_entries`, `reroll_pending`) - dice via
  `dice.next_rng` + `record_table_roll` so the reroll is a physical d10 on the 3D stage.
- Working "reroll after AFB" template (commander, optional hook): `src/core/hooks/factions/jolnar.py:710-754`.
- Already machine-reported gap: `src/audit/action_card_windows.py:837-840`; its test
  `tests/test_action_card_windows.py:191,226` must change when the AFB branch opens.
- Bot: reaction cards are enumerated generically (`src/engine/legal_tactical.py:348-364`, `src/engine/legal.py:139`,
  REACTION windows `:228-230`); the battle branch next to the new window is `src/engine/legal.py:236-242`. No new
  `WINDOW_HANDLERS` entry should be needed - verify with `tests/engine/test_legal_windows.py`.
- Frontend: none expected - reaction cards are played from the hand when `playability` says so; the AFB log replay
  is `frontend/src/domains/battle/BattleCenter.tsx:166-167`. If the reroll does not show on the stage, list it in
  `## Result` for a designer ticket; do not edit the frontend.
- Guards: `tests/test_activity.py` (the reroll must reach the Activity feed like the Space Cannon Scramble),
  `tests/factions/test_flow_coverage.py` (Scramble already has a flow; add an AFB scenario if the guard asks).
- No pause on a roll with no hits (decision in T-0300: same as Space Cannon / Bombardment).

## Steps

1. `src/core/hooks/reactions_combat.py` - while `combat.step is CombatStep.ASSIGN` and `combat.afb_assign` and the
   hits are not yet assigned, also emit `UNIT_ABILITY_USED/AFTER` with ctx `{"ability": "afb", "scramble": "afb",
   "player": <roller>}` for each side whose AFB produced hits (mirror `offense_windows`).
2. `src/core/battle.py` - `reroll_afb(state, registry, roller_id)`: reroll every AFB die of that player (all of
   their entries in `combat.afb`, all groups), recompute hits with the same modifiers and Waylay routing, replace
   that side's `pending_hits`; 0 hits after the reroll -> leave ASSIGN and continue as `_apply_afb` does with no
   hits. Activity fact as the Space Cannon reroll.
3. `src/core/hooks/reactions_invasion.py` - Scramble effect: add the `"afb"` branch calling `battle.reroll_afb`;
   update the docstring `:795-800` (no more gap).
4. `src/audit/action_card_windows.py` + `tests/test_action_card_windows.py` - the AFB branch is reachable now.
5. `tests/test_reactions_combat.py` - AFB with hits: Scramble is playable by the opponent, not by the roller; after
   play the hits are recomputed (a case where the reroll gives 0 hits goes on without assignment); AFB with 0 hits:
   no window; Waylay still routes the rerolled hits to all ships. One API scenario in
   `tests/factions/test_flows_action_cards.py` (`@covers`) if `test_flow_coverage.py` needs it.

## Done when

- An opponent holding Scramble can play it after an AFB that hit, before assignment; the AFB dice are rerolled
  on the table and the hits follow the new dice.
- `tests/test_reactions_combat.py` covers the cases in step 5; `tests/engine/test_legal_windows.py` stays green
  (bots can answer the window).
- `tests/test_activity.py`, `tests/factions/test_flow_coverage.py`, `tests/test_action_card_windows.py` green.

## QA

```bash
uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_jolnar.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py src/audit/action_card_windows.py
uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py src/audit/action_card_windows.py
uv run python -m src.audit
```

## Out of scope

- Opening windows on rolls with no hits; Space Cannon / Bombardment behaviour.
- Frontend files; `docs/rules/**` (T-0300).
