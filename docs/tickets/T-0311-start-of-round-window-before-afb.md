---
id: T-0311
title: Start-of-combat-round cards are offered before Anti-Fighter Barrage and before Announce Retreats
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

A player can play Morale Boost, Fighter Prototype, Skilled Retreat and Emergency Repairs at the real start of a combat
round. In round 1 that is the same moment as "start of combat" (Reveal Prototype) and "before you roll for
Anti-Fighter Barrage" (Waylay): one window before AFB. In rounds 2+ it is before Announce Retreats. Today these
cards appear only in the ROLL step, after AFB and after retreats were announced, so for example Fighter Prototype is
lost when AFB kills the fighters. User decision 2026-12-10: follow the ruling.

## Context

- Ruling: `docs/rules_tirules/R_space_combat.md:11-12`, `:15-21`, `:48-49`; summary after T-0310:
  `docs/rules/R53.md:264-267`. Card texts: `assets/data/action_cards/action_cards.json:620-656` (Morale Boost),
  `:288` (Fighter Prototype, first round of a space combat), `:878-880` (Skilled Retreat, space only), `:256`
  (Emergency Repairs, start or end of a combat round), `:1576` (Reveal Prototype, start of a combat), `:1666`
  (Waylay, before you roll for AFB).
- Today's code:
  - window providers `src/core/hooks/reactions_combat.py:255-269`: `COMBAT/START` opens while round 1 is at
    AFB/ANNOUNCE/ROLL (or TRIGGERS with resume start); `COMBAT_ROUND/START` only at step `ROLL` or
    `TRIGGERS`/`resume == "round_start"` (`:267-269`); Waylay `COMBAT_ROLL/BEFORE kind=afb` at `CombatStep.AFB`
    (`:331-339`); Emergency Repairs start/end `:428-511`.
  - the AFB log entry closes `COMBAT/START` before ROLL (`src/core/battle.py:1275-1281`).
  - round flow: `battle.begin_round_in_place` / `_open_round` `src/core/battle.py:2799-2854` (fires
    `COMBAT_ROUND/START` `:2799-2819`, opens the `ANNOUNCE` queue defender-first), combat start `:176-179`, AFB step
    `:240-259`, `resolve_afb` `:860-983`, `roll_round` `:1328`.
  - Fighter Prototype requires a fighter of the player still in the fight (`reactions_combat.py:394-403`) - with the
    window before AFB it is checked before AFB, as at the table.
- Tests that encode the old placement and must be rewritten to the ruling: `tests/test_reactions_combat.py:168-183`
  (`test_okno_startu_rundy_tylko_w_kroku_rzutu`), `:208-213` ("krok AFB to jeszcze nie start rundy rzutów");
  related: `:331` (Reveal Prototype), `:881`, `:906`, `:930` (Waylay), and
  `tests/rulings_general/test_rulings_ac_combat_move.py:213-243` (Morale Boost/AFB), `:353-381`, `:758` (Emergency
  Repairs), `:460-519` (Skilled Retreat), `:548` (round-start window ends in a draw).
- Rulings that must stay true: Morale Boost has no effect on AFB rolls (`C_action_cards.md:346`, hook only on the
  combat-roll modifier `reactions_combat.py:378-383`); the +1 applies to rerolls of that round (`:344`); Skilled
  Retreat ends the combat as a draw and is not a retreat (`C_action_cards.md:512-521`); Emergency Repairs at the start
  of the first round may repair earlier damage (`C_action_cards.md:157-161`).
- Ground combat has no AFB and no Announce Retreats: its start-of-round window stays before the roll.
- Space Cannon Offense happens before the space combat; the Emergency Repairs SCO window (`reactions_combat.py:428-511`)
  is unchanged.
- Bots: `src/engine/legal.py` / `legal_soc` offer these cards from the windows; the bot must still be able to finish
  combat (`tests/engine/test_legal_windows.py`).
- Do not add pause points here (T-0312). T-0301 owns `src/core/battle.py` and `src/core/hooks/reactions_combat.py`
  and `tests/test_reactions_combat.py` - start only after T-0301 and T-0310 are committed.

## Steps

1. `src/core/hooks/reactions_combat.py:255-269` - `COMBAT_ROUND/START` opens at the first step of each round: in
   round 1 of a space combat together with `COMBAT/START` and the Waylay `COMBAT_ROLL/BEFORE afb` window, before AFB
   resolves (also when no unit has AFB: then before Announce Retreats); in rounds 2+ before Announce Retreats; in
   ground combat before the roll. The window stays open until the first step of the round is taken (AFB rolled,
   first retreat announced or declined, or the dice rolled).
2. `src/core/battle.py` - only what step 1 needs (e.g. the AFB log entry at `:1275-1281` must not close the
   start-of-round window before AFB is actually rolled; the round-start trigger at `:2799-2819` stays where it is).
3. Tests: rewrite `tests/test_reactions_combat.py:168-183` and `:208-213` to the ruling (`@ruling` tags for
   `R_space_combat` lines the contract lists); add: Fighter Prototype played before AFB still applies to the fighters
   that survive AFB; Skilled Retreat in round 2 is playable before Announce Retreats; Morale Boost played before AFB
   does not change AFB rolls but does change the round's combat rolls.
4. Keep every test listed in `## Context` green; adjust only those that assert the old ROLL-step placement, and name
   each adjusted test in `## Result`.

## Done when

- In round 1 of a space combat with AFB, Morale Boost / Fighter Prototype / Skilled Retreat / Emergency Repairs /
  Reveal Prototype / Waylay are all playable before AFB is rolled.
- In round 2, Skilled Retreat and Morale Boost are playable before any retreat is announced.
- All rulings tests of these cards green; bot combat tests green.

## QA

```bash
uv run python -m tests.rulings R_space_combat
uv run pytest -q tests/test_reactions_combat.py tests/rulings_general/test_rulings_ac_combat_move.py tests/test_battle.py tests/test_ruling_coverage.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/battle.py src/core/hooks/reactions_combat.py tests/test_reactions_combat.py
uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py tests/test_reactions_combat.py
uv run python -m src.audit
```

## Out of scope

- Protective pause points (T-0312); invasion windows; frontend (the combat window already lists playable hand cards).
- "End of the previous round = start of the next" for Emergency Repairs (assumption kept).
- Trailer files.

## Result

Window logic (`src/core/hooks/reactions_combat.py`, `combat_windows`): `COMBAT_ROUND/START` now
opens at the first step of each round and closes when that step is taken -
(a) round 1 with AFB: at `CombatStep.AFB`, together with `COMBAT/START` and the Waylay
`COMBAT_ROLL/BEFORE kind=afb` window (also while parked in `TRIGGERS` at combat start,
`resume in ("start", "start_assault")`);
(b) at `ANNOUNCE` while the retreat queue still has nobody answered (`cursor == 0`) - round 1
without AFB and rounds 2+ (`R_space_combat` 8);
(c) at `ROLL` only when no earlier step was taken (empty retreat queue / ground combat);
(d) while parked at `TRIGGERS/resume == "round_start"` (start-of-round hook offers pending).
"Step taken" traces are round-scoped: an `AFB` log entry of this round, and the new
`announce_opened` trace `battle._open_round` leaves in `combat.effects` when the Announce queue
opens (so two declines do not reopen the window at `ROLL`). The `COMBAT_STEP/START` Announce
window reuses the same `at_announce_start` computation.

`src/core/battle.py` (only what the window needs):
- `ANNOUNCE_OPENED` trace appended in `_open_round` when the Announce queue opens.
- `_after_losses`: the end of the AFB step no longer fires `COMBAT_ROUND/END`. It previously
  expired the `Duration.COMBAT_ROUND` effects (Waylay by design, but now also Morale Boost /
  Fighter Prototype played before AFB) before the round's dice - AFB is step 1 of round 1, not
  its end (`R_space_combat` 3/2.1). Waylay's effect, scoped to the AFB step, is removed
  explicitly (`active_effects.remove_by_key(..., "action_cards:waylay")`) at AFB step end.
  End-of-round hooks guarded `where={"phase": "combat"}` never fired there; the unguarded ones
  (Heaven's Eye, Sleeper Cell, Viscount Unlenn) now fire at the true round end. The
  round-start trigger in `begin_round_in_place` stays where it was (ticket step 2).

Tests (`tests/test_reactions_combat.py`; `tests/rulings_general/test_rulings_ac_combat_move.py`
needed no changes - all its Morale/Emergency/Skilled/Waylay rulings stay green unmodified):
- Rewritten `test_okno_startu_rundy_tylko_w_kroku_rzutu` ->
  `test_okno_startu_rundy_na_pierwszym_kroku_rundy`
  (`@ruling R_space_combat/rules-reference/2.1`, `.../8`): window open at AFB (with COMBAT/START),
  closed after AFB resolves; open at ANNOUNCE cursor 0 and closed after a decline at ROLL; open
  at ROLL with an empty queue; ground combat before the roll; DONE/outside-combat unchanged.
- Rewritten `test_morale_boost_nie_dziala_na_afb_i_poza_walka`: Morale Boost is now playable at
  the AFB step (first step of round 1); outside combat still unplayable. The "no effect on AFB
  rolls" half is covered by the new test below and `morale-boost/3`.
- Added `test_morale_boost_zagrany_przed_afb_dziala_na_rzuty_rundy`
  (`@ruling .../2.1`, `C_action_cards/morale-boost/3`): played before AFB, AFB log hits/rolls
  identical to the unplayed probe, +1 present after AFB assignment and in the round's rolls.
- Added `test_fighter_prototype_zagrany_przed_afb_dziala_po_afb` (`@ruling .../2.1`): played
  before AFB, +2 applies to the fighters surviving AFB in the round's rolls.
- Added `test_skilled_retreat_i_morale_w_rundzie_2_przed_announce_retreats`
  (`@ruling .../8`, `.../4`): in round 2 at ANNOUNCE (cursor 0) both Skilled Retreat and Morale
  Boost are playable before any retreat is announced.

Adjusted tests (old ROLL-step placement only): the two rewrites listed above. No other test in
the named files was changed.

### Anti-vacuity

Stage 1 (provider reverted by edit to the old `ROLL`-only condition):
`uv run pytest -q <4 new/rewritten tests>` -> 4 failed, e.g.
`test_skilled_retreat_i_morale_w_rundzie_2_przed_announce_retreats`:
`assert _can(state, registry, "p1", "s_retreat1")` -> `AssertionError: assert False`
(tests/test_reactions_combat.py:470).
Stage 2 (provider restored, battle hunk disabled by edit - AFB step end fires `COMBAT_ROUND/END`
again): `test_fighter_prototype_zagrany_przed_afb_dziala_po_afb` fails at
`assert by_type["fighter"].count > 0 and by_type["fighter"].modifier == 2` ->
`AssertionError: (3 > 0 and 0 == 2)` (tests/test_reactions_combat.py:347), and the Morale Boost
test fails the same way (effect expired at AFB end). Waylay test stays green in both worlds.
Green run after restoring both hunks: the 4 tests + the rewritten Morale test + Waylay test =
6 passed.

QA (exact ticket commands, this session):
- `uv run python -m tests.rulings R_space_combat` - contract listed (exit OK).
- `uv run pytest -q tests/test_reactions_combat.py tests/rulings_general/test_rulings_ac_combat_move.py tests/test_battle.py tests/test_ruling_coverage.py` - 153 passed.
- `uv run pytest -q tests/engine/test_legal_windows.py` - 45 passed.
- `uv run ruff check src/core/battle.py src/core/hooks/reactions_combat.py tests/test_reactions_combat.py` - clean (after removing one unused alias).
- `uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py tests/test_reactions_combat.py` - Success, no issues.
- `uv run python -m src.audit` - OK (same warnings as before).

Extra (beyond ticket QA, same session): `uv run pytest -q tests/factions/test_mentak.py
tests/factions/test_rulings_mentak.py tests/factions/test_firmament.py
tests/rulings_general/test_rulings_combat.py` - 183 passed (Sleeper Cell / Heaven's Eye
combat-round-end timing unaffected in their tests).
Skipped: none of the ticket QA. Full-suite run not in ticket QA (targeted files only).

Changed files: `src/core/hooks/reactions_combat.py`, `src/core/battle.py`,
`tests/test_reactions_combat.py`, this ticket. Known edge (unchanged semantics, out of ticket
steps): a round whose start-of-round hits open the `round_start_assign` ASSIGN step gets its
Announce window after those hits are assigned (`_open_round` re-entry); cards are not offered
during that ASSIGN step. No commit (orchestrator owns it).

### Attempt 2

Finding (reviewer, reproduced read-only): the attempt-1 early return in `battle._after_losses`
skipped `COMBAT_ROUND/END` also when the AFB step ended the combat, so `Duration.COMBAT_ROUND`
effects played pre-AFB (Morale Boost, Fighter Prototype) never expired on that path and leaked
into the next combat - next combat wrongly got +1, and a second Morale Boost was blocked by
`_has_effect`. `COMBAT/END` only expires `Duration.COMBAT`, so nothing else caught them.

Fix (`src/core/battle.py` only; no copied expiry logic, no card/faction branching):
- AFB-ends-combat sub-path: when at most one side still has units at AFB step end, fire
  `COMBAT_ROUND/END` with `phase="afb"` (the pre-T-0311 behaviour for exactly this sub-path) -
  expiry runs through the central `triggers.EXPIRY` -> `active_effects.expire`. When both sides
  live, the attempt-1 skip stands, so pre-AFB cards still apply to that round's rolls; Waylay's
  effect is still removed explicitly at every AFB step end.
- Draw path: covered too, by the same central call - `end_combat_as_draw` (Skilled Retreat)
  now calls `active_effects.expire(state, Duration.COMBAT_ROUND)` before the `COMBAT/END` fire
  (no round-end hooks run there, as before; this gap was pre-existing). Say-so per reviewer:
  yes, the fix naturally covers the draw path via the same central `expire`.

Regression tests (`tests/test_reactions_combat.py`):
- Added `test_morale_boost_i_fighter_prototype_wygasaja_gdy_afb_konczy_walke`
  (`@ruling R_space_combat/rules-reference/3.1`, `C_action_cards/morale-boost/3`): mb1 +
  f_prototype played pre-AFB, AFB kills p2's last fighters -> DONE/winner; both
  `action_cards:` effects are gone, and in a following combat mb2 is playable again with
  modifier 0 (no leak).
- Added `test_morale_boost_wygasa_przy_remisie_skilled_retreat`
  (`@ruling C_action_cards/skilled-retreat/1`, `/2`): opponent's Morale Boost expires when
  Skilled Retreat ends the combat in a draw.
- Reworked `test_fighter_prototype_zagrany_przed_afb_dziala_po_afb` (nit a): p2 now brings
  destroyers whose AFB actually kills 1-3 of p1's 4 fighters (probe on
  `pending_hits["p1"]`, not `hits["p1"]` - p2 AFB is no longer 0); asserts the fighter count
  dropped and the +2 applies to the survivors in the round's rolls.

Anti-vacuity (attempt 2, by editing only my own files):
- Stage A (AFB-ends fire disabled via edit): regression test fails at
  `assert not active_effects.has_effect(done, "p1", "action_cards:mb1")` ->
  `AssertionError: assert not True` (tests/test_reactions_combat.py:392) - the leaked effect.
- Stage B (provider reverted to the old ROLL-only condition): the 5 window tests
  (window rewrite, Morale-before-AFB, Fighter-before-AFB, Skilled round 2, AFB-ends regression)
  -> **5 failed** (`ValueError: There is no open window for this card right now` etc.).
  This corrects the attempt-1 stage-1 count in the section above: it should read 5 failed
  (the attempt-1 run itself executed 4 named tests; with the regression test included the
  same revert fails 5) - nit (b).
- Restored: `tests/test_reactions_combat.py` 50 passed.

Nits: (c) the attempt-1 note on hooks whose timing changed should also list Devotion
(`src/core/hooks/factions/yin.py:426`; its registration carries no `where={"phase": ...}` -
its own condition checks the phase, but it belongs on the list of round-END consumers whose
AFB-step timing moved). (d) `battle.py` naming `"action_cards:waylay"` directly: left as-is -
precedent exists (the dh1-dh4 card keys named in battle.py), the comment at the removal site
says whose effect it is, and Waylay's own docstring already points here.

QA (attempt-2 exact chain, this session):
- `uv run python -m tests.rulings R_space_combat` - contract listed (exit OK).
- `uv run pytest -q tests/test_reactions_combat.py tests/rulings_general/test_rulings_ac_combat_move.py tests/test_battle.py tests/test_ruling_coverage.py` - 155 passed.
- `uv run pytest -q tests/engine/test_legal_windows.py` - 45 passed.
- `uv run pytest -q tests/factions/test_yin.py tests/factions/test_mentak.py` - 44 passed.
- `uv run ruff check src/core/battle.py src/core/hooks/reactions_combat.py tests/test_reactions_combat.py` - clean.
- `uv run mypy src/core/battle.py src/core/hooks/reactions_combat.py tests/test_reactions_combat.py` - Success, no issues.
- `uv run python -m src.audit` - OK (same warnings as before).
Skipped: none. No commit (orchestrator owns it). Status stays `review`.
