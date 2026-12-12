---
id: T-0348
title: Combat pauses - one pause per moment, per planet, and the round-1 pause survives start-of-combat hits
status: review
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

During combat the player sees exactly one protective pause per rules moment: one after a combat roll (not one
per side, and none in space combat when only ground-combat cards could answer), one at the end of the last round
(end of combat round + end of combat + "after you win" together), a fresh pause for each ground combat of a
multi-planet invasion, and the start-of-combat pause before Anti-Fighter Barrage cannot be lost when start-of-combat
hits (Mentak Ambush, Assault Cannon) are assigned first.

## Context

- Found by the Opus review 2026-12-11 of `33f892e4` (T-0312); repro scripts (read-only) were run by the reviewer.
  Rules: `docs/rules_tirules/R_space_combat.md:11-13` (round 1: start of combat + start of round share one
  window; last round: end of combat + end of round share one window), `:42`, `:48` (start-of-combat abilities
  such as Assault Cannon / Mentak Ambush resolve BEFORE the AFB step); `docs/rules/R43.md` 43.4 pt 5 (no pause when
  public data proves nobody can react); `docs/rules/R54.md` (pause points, 54.17 queued order WHEN before AFTER).
- Finding 1 - two pauses after every roll: `COMBAT_ROLL/AFTER` opens one window per side
  (`src/core/hooks/reactions_combat.py:383-385`); `_ctx` includes `"player"` (`:143-148`), so `window_key`
  (`src/core/reaction_pause.py:147-149`) yields two keys and `sync` opens them in turn (`:264-318`). Fire Team is
  publicly ground-only (`_fire_team_condition`, `reactions_combat.py:1593`) but `live_relations`
  (`src/core/timing_view.py:150-180`) ignores combat kind, so space combat also pauses. Existing test
  `tests/test_reaction_pause.py:544` (`test_pauza_po_rzucie_walki...`) encodes the space-combat pause and never
  re-syncs after release - it must be rewritten.
- Finding 2 - key collision: `COMBAT_ROUND/END` and `COMBAT_ROLL/AFTER` keys carry no planet; two ground combats in
  one invasion produce the same key, and `reaction_pause_seen` is never cleared per combat, so the second planet's
  Fire Team / Emergency Repairs pause is skipped. The grouped start key already adds the planet
  (`reaction_pause.py:143`) - do the same.
- Finding 3 - two pauses at a won combat: at `DONE`, `COMBAT_WON/AFTER` (Salvage) and `COMBAT_ROUND/END`
  (Emergency Repairs) are separate pause points (repro: `[('After a space combat is won', ['p1']), ('End of combat',
  ['p1','p2'])]`). Group the DONE points `COMBAT_ROUND/END`, `COMBAT/END`, `COMBAT_WON/AFTER` into one pause like
  `_GROUPED_ROUND_START` (ordering inside one pause is T-0316's queue: WHEN before AFTER, then rule order).
- Finding 4 (traced, not reproduced - reproduce first): combat parks at `TRIGGERS`/`resume="start"`
  (`src/core/battle.py:185`) on an optional start-of-combat offer (Mentak Ambush `optional=True`,
  `src/core/hooks/factions/mentak.py:164`) while the grouped round-1 pause is open; answering offers is not
  pause-gated (`src/core/triggers.py` has no `require_no_reaction_pause`); Ambush hits move combat to
  `ASSIGN`/`start_assign` (`battle.py:635-651`) where the `COMBAT/START` / `COMBAT_ROUND/START` windows are gone
  (`reactions_combat.py:262-301`); `sync` ends the pause when its window disappears (`reaction_pause.py:256-263`)
  and the key is already seen, so AFB can be rolled at once. Preferred fix (ruling `:48`): keep the round-1
  start windows alive through `start_assign` until AFB actually begins. Do NOT gate `accept_offer` globally.
- Nits to fold in: `reactions_combat.py:478-479` Emergency Repairs docstring still says "COMBAT_ROUND/START w kroku
  ROLL" -> "the first step of the round (T-0311)", in English; `_PAUSE_LABELS` round-1 group label "Start of
  combat" instead of "Start of the combat round"; `src/core/hooks/reactions_invasion.py:658` docstring "the
  attacker just landed on" -> "the committing player".
- Out of this ticket (record only, follow-up for the director): after AFB in round 1 `begin_round_in_place`
  (`battle.py:2864-2866`) fires `COMBAT_ROUND/START` hooks after AFB while the card window is before AFB.
- Depends on T-0316 committed (queued plays use window keys; `tests/factions/test_flows_action_cards.py` shared)
  and runs before T-0324 (same `tests/test_reaction_pause.py`).

## Steps

1. `src/core/reaction_pause.py` - `COMBAT_ROLL/AFTER` keyed once per combat round (no per-side `player` part);
   planet in the keys of every combat pause point (round end, roll after, DONE group); new grouped DONE point
   (`COMBAT_ROUND/END` + `COMBAT/END` + `COMBAT_WON/AFTER`); round-1 label "Start of combat".
2. `src/core/timing_view.py` / `src/core/hooks/reactions_combat.py` - a window whose card condition is public and
   combat-kind specific (Fire Team = ground) is not live in the other combat kind, so no pause opens for it
   (43.4 pt 5).
3. `src/core/battle.py` / `reactions_combat.py` - round-1 start windows stay live during `start_assign` until the
   AFB step begins (finding 4); reproduce with a Mentak Ambush test first.
4. `tests/test_reaction_pause.py` - rewrite `:544`; new tests: one pause after a ground roll with both sides
   holding Fire Team; no roll pause in space combat when only Fire Team is held; two ground combats in one
   invasion each get their roll and end pauses; won combat -> exactly one pause holding Salvage + Emergency Repairs;
   Mentak Ambush hits assigned -> the round-1 pause is still open (or reopens) before AFB can roll.
5. Nits as listed.

## Done when

- Every test in step 4 green; existing combat/pause/flow tests green; fuzz smoke has no new stall.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_reactions_combat.py tests/test_pax_action_cards.py tests/test_queued_plays.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/rulings_general/test_rulings_ac_combat_move.py tests/factions/test_mentak.py
uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run ruff check src/core/reaction_pause.py src/core/timing_view.py src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py
uv run mypy src/core/reaction_pause.py src/core/timing_view.py src/core/battle.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py
uv run python -m src.audit.action_card_windows --write
```

## Out of scope

- Moving `COMBAT_ROUND/START` hooks before AFB (follow-up); frontend; bluff timing (T-0338).

## Result

All four findings fixed (task list steps 1-5). `src/core/battle.py` needed no change: finding 4
is closed in the window provider (`reactions_combat.combat_windows` keeps `COMBAT/START` and
`COMBAT_ROUND/START` live through `ASSIGN` + `start_assign`, including across a `sustain_hold`),
and `accept_offer` stays ungated as instructed.

### Changed files

- `src/core/reaction_pause.py` - canonical combat key data (`_combat_key_data`: position, combat
  round, both sides, **planet**, optional kind; never the per-side `player`) shared by the three
  combat groups: grouped round start (existing `combat.round_start`), **one** `combat.roll_after`
  pause per roll - not per side, and **one** grouped `combat.done` pause for
  `COMBAT_ROUND/END` + `COMBAT/END` + `COMBAT_WON/AFTER` (`_GROUPED_DONE` in `PAUSE_POINTS`, so
  queued plays target one key and resolve WHEN-before-AFTER per T-0316). Eligibility is computed
  over the pause's whole window family (`_family_relation_subjects`: same-key windows, or
  same-event/same-context for the agenda/Sustain WHEN-AFTER pairs) with the subject kept per
  relation, so Salvage's "you" is the winner while Emergency Repairs prompts any card holder.
  Round-1 grouped start label is "Start of combat" (`_pause_label`); later rounds keep
  "Start of the combat round"; the DONE group reads "End of combat".
- `src/core/timing_view.py` - `live_relation_subjects(state, registry, window)`: public live
  relations for one concrete window, excluding cards whose condition is combat-kind specific
  (new `COMBAT_KIND_ONLY` map declared next to the conditions in `reactions_combat`; Fire Team =
  ground). Situational conditions are not evaluated (public-possibility filter, as before).
  `describe_open_windows` uses it too, so a space-combat roll window is not shown live for
  Fire Team alone. Existing point-level `live_relations`/`live_points` are unchanged.
- `src/core/hooks/reactions_combat.py` - round-1 start windows live through `start_assign`
  (finding 4); `COMBAT_KIND_ONLY = {"fire_team": "ground"}`; Emergency Repairs docstring nit
  ("the end of earlier rounds is the same moment as the start of the next one (the
  `COMBAT_ROUND/START` window at the first step of the round (T-0311))", English).
- `src/core/hooks/reactions_invasion.py` - docstring nit only ("the committing player").
- `tests/test_reaction_pause.py` - rewritten `test_pauza_po_rzucie_walki...` (now a ground roll:
  one pause, both Fire Team holders eligible, no second pause); new
  `test_brak_pauzy_po_rzucie_kosmicznym_gdy_tylko_fire_team`,
  `test_dwie_walki_naziemne_jednej_inwazji_kazda_ma_swoje_pauzy` (roll + end pause per planet,
  planet asserted in each key), `test_wygrana_walka_jedna_pauza_salvage_i_emergency`,
  `test_pauza_startu_rundy_1_przetrwa_trafienia_ambush` (real Mentak start via `offers.accept`:
  pause opens at TRIGGERS, Ambush accepted during it, hits in `start_assign`, pause still open,
  assignment gated, AFB rolls only after release); round-1 label expectation updated.
- `tests/factions/test_flows_action_cards.py` - **neighbour deviation, flagged**: the two
  round-1 label assertions now expect "Start of combat" (the ticket's label change made the old
  expectation fail; this file is named in the ticket's QA list). No other change there.
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` - regenerated by
  `uv run python -m src.audit.action_card_windows --write` only (line-number shifts from the
  provider edits).
- This ticket (`status: review`, this Result). No commit made.

### QA (real output, this session)

- `uv run pytest -q tests/test_reaction_pause.py` → **33 passed**.
- Ticket list (`test_reaction_pause`, `test_reactions_combat`, `test_pax_action_cards`,
  `test_queued_plays`, `test_action_card_windows`, `test_flows_action_cards`,
  `test_rulings_ac_combat_move`, `test_mentak`) → **344 passed, 2 xfailed**. First run before
  the flows label update: 2 failed (both the old round-1 label expectation) - fixed above.
- `uv run pytest -q tests/test_timing_view.py tests/test_reaction_pause.py` → **40 passed**
  (describe path changed too).
- `uv run ruff check` on all touched files → **No issues found**;
  `uv run mypy` on the five ticket source files → **Success: no issues found in 5 source files**
  (also clean on the two touched test files).
- `uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py`
  in the shared dirty tree → 68 passed, **4 failed** (`test_random_bots_game_survives[1]`,
  `[11]`, `[125]`, `test_pax_bots_game_survives[1]`; bot move rejected while a reaction pause
  was open; games themselves completed both rounds, no stall). **Isolated check:** in a clean
  `HEAD` worktree those exact seeds pass, and they still pass with only this ticket's files
  copied in (`test_pax_bots_game_survives[1]`, `test_random_bots_game_survives[11]`, `[125]`
  green) - so the main-tree failures come from other builders' uncommitted changes in the
  shared tree, not from this ticket. The orchestrator should re-run this row on a clean tree
  before committing. Worktree removed afterwards; nothing committed.
- Skipped: none of the ticket QA was dropped; the engine row above is the only non-green one,
  with the isolation evidence stated.

### Anti-vacuity

Temporarily disabled the production changes by editing only my own files (canonical roll/DONE
key branches off in `reaction_pause.window_key`, kind filter forced `True` in
`timing_view._kind_allows`, `at_start_of_combat_assign = False` in `reactions_combat`), then ran
the six affected tests: **4 failed** (`..._blokuje_przypisanie_trafien`, the space-combat
no-pause test, `test_wygrana_walka_jedna_pauza_salvage_i_emergency`,
`test_pauza_startu_rundy_1_przetrwa_trafienia_ambush` - e.g. `assert (None is not None)` at the
"still open" line and `'"pl"' in '1|combat.roll|after|{... "player": "p1" ...}'` in the
two-planet test after its planet-in-key assertion was added). The restored code re-runs green:
33 passed in `test_reaction_pause.py`, and the two updated flow tests pass. The round-1 label
change was additionally proven by the first full-QA run failing both flow tests on the old
label expectation. No `git stash`/`checkout`/`restore` was used.

### Open questions

- None blocking. Recorded per ticket Context (unchanged, follow-up for the director): after AFB
  in round 1, `begin_round_in_place` still fires `COMBAT_ROUND/START` hooks after AFB while the
  card window is before AFB (out of scope here).
- Note for the reviewer: the round-1 label is chosen dynamically in `_pause_label`
  (`round == 1` → "Start of combat") rather than as a static `_PAUSE_LABELS` entry, because
  `COMBAT_ROUND/START` also pauses in rounds 2+ where the old label stays correct.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (scope: `reaction_pause.py`, `timing_view.py`,
`tests/test_reaction_pause.py` only; status stays `review`, no commit).

- **SHOULD_FIX (grouped-DONE fallback):** `_family_relation_subjects` no longer falls back to
  the point-level live set for grouped points with no open window. Relations now come only
  from actually open family windows (plus the triggering window itself when absent from the
  family list), so a ground combat at DONE - or a drawn space combat - has no
  `COMBAT_WON/AFTER` window and a Salvage in the deck can no longer prompt the attacker
  (43.4 pt 5). The now-unused `live` parameter/computation was removed from
  `_family_relation_subjects`/`eligible_players`. New regression test
  `test_brak_pauzy_done_gdy_jedynie_salvage_nie_open_window` covers both the ground-DONE and
  drawn-space-DONE cases (only Salvage in deck/hand → `reaction_pause is None`).
- **NIT (one scan):** `timing_view` now has a single `_public_reactors` scan returning
  `(point, relation, card_id | None)`; `live_relations` folds it by point and
  `live_relation_subjects` filters the same list per window (kind filter applies to action
  cards only, notes keep `ANY`). Public signatures/results unchanged.
- **NIT (cache):** the `_KIND_ONLY` module-global copy is gone; `_kind_only()` returns the
  live `reactions_combat.COMBAT_KIND_ONLY` dict (import is `sys.modules`-cached, callers only
  read), so no stale-cache story remains - noted in the docstring.

**Anti-vacuity (attempt 2):** temporarily restored the old fallback loop in
`_family_relation_subjects` (edit-tool on my own file) and ran the new regression test:
FAILED as the reviewer described - a spurious grouped DONE pause opened
(`eligible=['p1']`, key `1|combat.done|{"kind": "ground", "planet": "pl", ...}`) and
`assert ground.reaction_pause is None` failed at `tests/test_reaction_pause.py:708`. Fix
restored; the test passes (34 passed in `test_reaction_pause.py`).

**QA (attempt 2, real output):**

- `uv run pytest -q tests/test_reaction_pause.py tests/factions/test_flows_action_cards.py
  tests/test_timing_view.py tests/test_timing_emissions.py tests/test_reactions_combat.py
  tests/factions/test_mentak.py` → **142 passed**.
- Remaining `tests/test_timing*.py` (`test_timing`, `test_timing_reach`, `test_timing_spec`,
  `test_timing_spec_mapping`, `test_timing_spec_props`) → **60 passed**.
- `uv run ruff check src/core/reaction_pause.py src/core/timing_view.py
  tests/test_reaction_pause.py` → **No issues found**;
  `uv run mypy` on the same three files → **Success: no issues found in 3 source files**.
- Engine fuzz row intentionally not re-run here (orchestrator re-runs it clean, per reviewer
  note); no engine files touched in this attempt.
