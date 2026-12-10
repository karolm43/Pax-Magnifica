---
id: T-0301
title: Scramble Frequency can be played after an Anti-Fighter Barrage roll
status: done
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

## Result

### Changed files

- `src/core/battle.py` — `afb_hits_pending(state, roller)`, `reroll_afb(state, registry, roller)`
  (reroll all of the roller's AFB dice via `space_cannon.reroll_entries` → table roll, hits
  recomputed, `pending_hits` / `card_hits` / `hit_targets` replaced for that roll, log entry
  `rolls`/`hits`/`rerolled` updated; 0 hits left → the assigner leaves the queue, the ASSIGN
  window closes and the AFB step continues as `_apply_afb` does). `_apply_afb` now routes hits
  through the shared `_afb_hit_split` (same Waylay/fighter rules) so the reroll and the first
  roll cannot drift apart; `_drop_assigner` mirrors `triggers._drop_from_queue`.
- `src/core/hooks/reactions_combat.py` — `combat_windows` emits `UNIT_ABILITY_USED/AFTER` with
  `{"ability": "afb", "scramble": "afb", "player": <roller>}` for each side whose AFB hits still
  wait for assignment in the ASSIGN step (`step is ASSIGN`, `afb_assign`, hits pending).
- `src/core/hooks/reactions_invasion.py` — `KIND_AFB`; Scramble effect dispatches to
  `battle.reroll_afb` (adopts the advanced state when the reroll leaves nothing to assign);
  docstring no longer lists AFB as a gap.
- `src/audit/action_card_windows.py` — note: the AFB branch is reachable now (class stays
  `rewind`, the condition still does not pin the holder as the target).
- `tests/test_reactions_combat.py` — four AFB/Scramble cases (below).
- `tests/test_action_card_windows.py` — provider attribution line 158 → 160
  (`invasion_windows` decorator moved by the two added lines in `reactions_invasion.py`).
- `tests/factions/test_flows_action_cards.py` — `@covers("action_cards:scramble")` API scenario:
  destroyers vs carrier/fighters, God-Mode-seeded RNG so the AFB roll hits and the reroll gives
  different dice; asserts the post-reroll dice, the recomputed `pending_hits` and the
  `scramble_frequency` table roll.

### QA (run in this session)

```text
uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_jolnar.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
Pytest: 279 passed in 86.98s

uv run pytest -q tests/engine/test_legal_windows.py
Pytest: 45 passed in 6.10s

uv run ruff check src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py src/audit/action_card_windows.py
Ruff: No issues found

uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py src/audit/action_card_windows.py
mypy: No issues found

uv run python -m src.audit
Wynik: OK (same ostrzeżenia lub czysto)
```

Extra (not in the block, AFB neighbours of the `_apply_afb` refactor):
`uv run pytest -q tests/factions/test_argent.py tests/factions/test_nomad.py tests/factions/test_flows_argent.py`
→ 85 passed in 27.45s.

### Anti-vacuity

1. Reverted the new `combat_windows` AFB branch (`if False and battle.afb_hits_pending(...)`),
   ran `pytest -q tests/test_reactions_combat.py -k scramble tests/factions/test_flows_action_cards.py -k scramble`:
   `Pytest: 1 passed, 4 failed` —
   - `test_scramble_przerzuca_afb_przed_przypisaniem`, `tests/test_reactions_combat.py:1014`:
     `AssertionError: assert False ... _can(state, registry, "p2", "scramble")`;
   - `test_scramble_afb_bez_trafien_po_przerzucie_konczy_przypisanie`, `:990`:
     `AssertionError: no seed produced the expected AFB outcome`;
   - `test_scramble_afb_waylay_kieruje_przerzut_na_wszystkie_statki`, `src/core/action_cards.py:192`:
     `ValueError: There is no open window for this card right now.`;
   - `test_scramble_frequency_rerolls_an_anti_fighter_barrage`, `tests/factions/test_flows_action_cards.py:46`:
     `playable: False, reason: 'There is no open window...'`.
   `test_scramble_bez_trafien_afb_nie_ma_okna` stays green by design (it asserts no window).
   Restored → `Pytest: 5 passed in 7.60s`.
2. Reverted only the header of `reroll_afb` (`if False:  # the rolled dice never reach the combat`
   around `combat.afb = {**combat.afb, roller_id: fresh}`), ran the four Scramble tests:
   `Pytest: 2 passed, 2 failed` —
   `test_scramble_przerzuca_afb_przed_przypisaniem`, `tests/test_reactions_combat.py:1026`:
   `assert [8, 5, 1, 9, ...] == [7, 5, 6, 10, ...]` (the table roll is the fresh dice, the combat
   still holds the old ones), and `_seek_afb` at `:990`. Restored → `Pytest: 4 passed in 1.72s`.
   The remaining two tests still pass without that hunk because they assert nothing about the new
   dice, only about the window/pending count.

### Open questions / notes

- AFB side effects that happen at the end of the roll step are **not** undone by a reroll that
  lowers the hits: Strike Wing Alpha II (Argent) infantry destroyed at the end of the AFB roll
  step and Raid Formation damage already applied stay. Recomputed `hits`/`pending_hits` are
  correct; undoing destruction/damage is a separate mechanic with no rule entry yet. Out of this
  ticket's scope; flagging for a follow-up if the interaction matters.
  **=> Strike Wing Alpha II part fixed in Attempt 2 (deferred to the final dice); Raid Formation
  stays unchanged (see the Attempt 2 question for the director).**
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` is generated from
  `src/audit/action_card_windows.py`; its `scramble` note is now stale (`--write` was not run:
  the report is outside this ticket's Owns).
- No `frontend/` change: the reroll rides the existing `table_roll` (physical d10) and the AFB log
  replay (`BattleCenter.tsx:166-167`), like the Space Cannon reroll.

### Attempt 2

Reviewer: CHANGES_REQUESTED (Strike Wing Alpha II infantry were settled from the first roll).
Reworked, same file scope.

**Fix (Strike Wing Alpha II, `docs/rules_tirules/F_argent.md:35`).** `_afb_infantry` destroys the
infantry when the AFB step ends, computed from the FINAL `combat.afb` dice, so a Scramble
Frequency reroll decides how many die; cancelling hits (`Shields Holding`) never brings them back.
`battle.py`:

- `_apply_afb` no longer kills infantry: it appends the `afb_infantry` effect entry with
  `pending: True` (the marker that already guarded a resumed `_apply_afb`).
- `_afb_infantry(state, registry)` (new) runs from `_after_losses` while the AFB step is ending
  (`step is AFB or afb_assign`): `_afb_infantry_kills` over the final entries →
  `_destroy_space_infantry` per side → `effect["killed"]`, `pending=False`, and the AFB log
  entry's `losses` are filled, so the Activity note (`technologies:swa2`, "destroyed N infantry")
  names the final count.
- `_destroy_space_infantry` docstring updated to the new order.
- NIT: `_drop_assigner` removed; `reroll_afb` calls `triggers._drop_from_queue` (`triggers.py:706`)
  instead of a copy.
- Raid Formation (`_raid_formation`) is **unchanged**: it still runs at roll time, so a Scramble
  reroll does not recompute it. No ruling covers that case (`F_argent.md:16` is about cancelling
  hits only) - question for the director, see the notes below.

**Tests** (`tests/test_reactions_combat.py`):

- `test_scramble_afb_przelicza_piechote_strike_wing` - Argentine Strike Wing Alpha II vs a fighter
  and 3 space infantry, seed chosen so the Scramble reroll changes the 9-10 results: the infantry
  stay alive during the step, then exactly the FINAL dice count is destroyed, the AFB log carries
  that count and the Activity note reads `destroyed <final> infantry`.
- `test_scramble_afb_anulowanie_trafien_nie_cofa_piechoty` - Shields Holding cancels the AFB hit,
  the fighter survives and the infantry destroyed by the roll stay destroyed (ruling line 35).
- `_seek_seed` helper added; `_seek_afb` now reuses it.

**QA (run in this session)**

```text
uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_jolnar.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
Pytest: 281 passed in 90.54s

uv run pytest -q tests/engine/test_legal_windows.py
Pytest: 45 passed in 5.84s

uv run pytest -q tests/factions/test_argent.py tests/factions/test_flows_argent.py
Pytest: 46 passed in 12.40s
(also tests/factions/test_nekro.py + tests/factions/test_rulings_nekro.py: 80 passed)

uv run ruff check <4 src files + the 3 test files>
Ruff: No issues found

uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py src/audit/action_card_windows.py
mypy: No issues found

uv run python -m src.audit
Wynik: OK (same ostrzeżenia lub czysto)
```

**Anti-vacuity**

Restored the old roll-time settlement (`_afb_infantry(new_state, registry)` right after the marker
in `_apply_afb`, i.e. the reviewer's bug) and ran the new test:
`uv run pytest -q tests/test_reactions_combat.py -k "strike_wing or piechote or scramble_afb_przelicza"`
→ `Pytest: 0 passed, 1 failed`:
`test_scramble_afb_przelicza_piechote_strike_wing`, `tests/test_reactions_combat.py:1185`:
`assert 2 == 3` - the infantry were already killed by the first roll, before the reroll.
The old Argent tests (`-k swa2`) stay green in that build, because they encode the old order;
only the new test catches it. Restored → `Pytest: 6 passed in 2.05s`.

**Notes / assumptions**

- The deferral moves the infantricide (and a possible elimination caused by it) to the END of the
  AFB step: the engine cannot know the final dice before the Scramble window closes (the window
  lasts while the hits are unassigned). Consequence: `tests/rulings_status.json:237`
  (`F_nekro/technological-singularity/6.2`, "destroyed in the AFB roll, before any Singularity gain
  of the following Assign Hits step") now describes the old order; a rulings_status edit is
  outside this ticket's Owns.
- **Question for the director (Raid Formation):** no ruling says whether a reroll of the AFB dice
  recomputes Raid Formation. `F_argent.md:16` covers cancelling hits only ("canceling any hits will
  not prevent an opponent's ships from becoming damaged"), not a reroll. Left unchanged here (roll
  time, before the Scramble window), so a reroll can neither reduce nor increase the ships damaged.
  The heading `## Question` cannot be added on a `review` ticket (`tests/test_tickets.py:307`),
  hence recorded here.
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` was not regenerated (T-0307 owns it).

### Attempt 3

Reviewer: APPROVED, one ruling conflict to close (settlement after Assign Hits violates
`F_nekro.md` 6.2). Reworked, same scope + the approved `tests/rulings_status.json` edit.

**Fix: settle when the AFB roll is final, before hit assignment.** `battle.py`:

- The `afb_infantry` effect entry now carries `pending: [attacker, defender]` (sides still to
  settle). `_afb_infantry(state, registry, rollers=None)` settles only the named sides (all when
  `None`) and merges the killed counts into the AFB log entry; the exactly-once guard is the
  remaining `pending` list.
- `assign_combat_hits` (and `sustain_one` for Waylay AFB, which has no `hit_targets`) settles the
  roller whose hits the acting player is about to assign **before** `assign_units` /
  `required_hits` / `HITS_ASSIGNED BEFORE` / the losses - the reaction window on that roll closes
  when its assignment starts, so the dice are final there. The state clone now happens before the
  plan is computed, on the settled clone.
- `_after_losses` still settles whatever is left when the AFB step ends (a side that never
  assigned, or `_apply_afb` with no hits) - unchanged fallback.
- `_finish_assign` merges the assigned losses into the player's existing log entry instead of
  replacing it, so the AFB entry keeps both: the SWA2 roll-step infantry and the assigned losses.
- Shields Holding still cannot undo the kills (settled from dice, not from assigned hits). Activity
  note `technologies:swa2` "destroyed N infantry" carries the final count.

**`tests/rulings_status.json` 6.2** updated to the real engine order: SWA2 infantry settled from
the FINAL AFB dice when the roll's reaction window closes (start of that side's Assign Hits
action), before any Singularity gain of that step; a Scramble reroll sets the count per
`F_argent strike-wing-alpha/2`.

**Test order assertion** (`test_scramble_afb_przelicza_piechote_strike_wing`, extended): after the
Scramble reroll the infantry still wait (window open), then a `monkeypatch` spy on
`battle.apply_sustain` records the infantry count at the moment the assigned losses are applied:
`assert seen[0] == 3 - expected` - the SWA2 losses are already on the board. The test now also
requires the fresh dice to kill at least one infantry, so the order assertion cannot pass
vacuously; `log["losses"]["p2"]` carries both `infantry` and `fighter`.

**QA (run in this session)**

```text
uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_jolnar.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
Pytest: 281 passed in 79.89s

uv run pytest -q tests/engine/test_legal_windows.py tests/factions/test_argent.py tests/factions/test_flows_argent.py tests/factions/test_nekro.py tests/factions/test_rulings_nekro.py tests/test_ruling_coverage.py
Pytest: 181 passed in 21.15s

uv run ruff check <4 src files + 3 test files>
Ruff: No issues found

uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py src/audit/action_card_windows.py
mypy: No issues found

uv run python -m src.audit
Wynik: OK (same ostrzeżenia lub czysto)
```

**Anti-vacuity**

Commented out the two settlement calls in `assign_combat_hits`/`sustain_one` (settlement back at
the step end) and ran `uv run pytest -q tests/test_reactions_combat.py -k "piechot"`:
`Pytest: 1 passed, 1 failed` -
`test_scramble_afb_przelicza_piechote_strike_wing`, `tests/test_reactions_combat.py:1202`:
`assert seen and seen[0] == 3 - expected` → `assert ([3] and 3 == (3 - 1))` (the assigned fighter
loss was applied while the SWA2 infantry were still alive). The count-only assertion would have
passed - only the order spy catches it. Restored → `Pytest: 2 passed in 1.10s`.

**Notes**

- Raid Formation is still settled at roll time (unchanged); the open question from Attempt 2 stands
  (no ruling on a reroll, `F_argent.md:16` covers cancelling hits only) - for the director.
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` was not regenerated (T-0307 owns it).



