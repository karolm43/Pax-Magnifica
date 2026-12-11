---
id: T-0312
title: Protective pause before the combat and invasion rolls that close a card window
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

A player holding a combat or invasion card always gets the chance to play it before the dice are rolled. Today the
opponent can click "Roll" at once and the window is gone (a die roll cannot be undone with Hold). After this ticket the
same protective pause as for other key windows (banner with "Pass" / "More time", bluff auto-pass, 10 s by default)
opens before these steps: start of a combat round (round 1: together with start of combat and "before AFB"), after a
combat roll (Fire Team, Scramble Frequency), the end of the last combat round (Emergency Repairs), the start of an
invasion (Bunker) and after units are committed to land (Parley, Ghost Squad). User decision 2026-12-10.

## Context

- Cards (16 per content set): `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:66-105`. Rules after T-0310:
  `docs/rules/R54.md` 54.10 (list of paused windows), `R53.md:264-267`; window placement after T-0311.
- Pause mechanism: `src/core/reaction_pause.py:46-57` `PAUSE_POINTS`, `sync` `:174-230` (runs after every step,
  `src/core/step_settle.py:112`), `eligible_players` `:92-135` (public info only: a party to the window with >= 1
  action card - no hand contents, `R43.md:127-131`), `would_open` `:233-239`; bluff auto-pass and quick close
  `src/core/reaction_window.py:232-263`, `:268-278` (54.13).
- Window points and the step that closes each one (from `explore`, 2026-12-10):
  - `COMBAT/START`, `COMBAT_ROUND/START`, `COMBAT_ROLL/BEFORE` (afb) - providers
    `src/core/hooks/reactions_combat.py:255-269`, `:331-339`; closed by `battle.resolve_afb` (`src/core/battle.py:860`,
    gate `:862`), `announce_retreat` (`:2902`), `roll_round` (`:1328`, gate `:1341`).
  - `COMBAT_ROLL/AFTER` - `reactions_combat.py:340-345`; closed by `assign_combat_hits` (`battle.py:2024`, gate
    `:2046`) or the next `roll_round`.
  - `COMBAT_ROUND/END` at `DONE` (Emergency Repairs) - `reactions_combat.py:445-448`; closed by `close_combat`
    (`battle.py:3000`, gate `:3006`).
  - `INVASION/START` (Bunker) - `src/core/hooks/reactions_invasion.py:151-167`; closed by the bombardment roll
    (`src/core/invasion_bombard.py:460` `roll_dice`, `POST /tactical/invasion/bombard` `src/api/routers/invasion.py:348-383`)
    or the commit (`src/core/invasion.py:273-361`). **No pause gate in `invasion.py` / `invasion_bombard.py` today.**
  - `UNITS_COMMITTED/AFTER` (Parley, Ghost Squad) - `reactions_invasion.py:168-170`; closed by `invasion.advance`
    (`invasion.py:958-974`, `POST /invasion/next`) and by clearing `last_commit` on entering Space Cannon Defense
    (`invasion.py:94-95`). No gate today.
  - Every combat step is already gated by `timing.require_no_reaction_pause` (`battle.py:95, 862, 1341, 2046, 2367,
    2902, 3006`), so for combat adding the points is enough; invasion needs gates.
- Template for holding a step while a pause is open: `PHASE/END` (Gift of Prescience, `reaction_pause.py:55`,
  gate `turn_flow.py:639-641`) and the Sustain Damage hold (`ActiveCombat.sustain_hold`, `battle.py:2427-2469`,
  `R54.md:52`). Combat here does not need a hold flag: the pause opens after the step that opened the window and the
  next step is refused while it is open.
- Bots: `src/engine/legal.py:185-191` (expired -> release; autonomous bots may play their cards; passive bots are
  auto-passed); `src/api/bot_runner.py:336` waits while a pause is open. Risk: with `quick_reaction_windows=False`
  (the `GameState` default, `game_state.py:1880`) the pause lasts its full time; fuzz and arena must not stall -
  check they release expired pauses with their injected clock.
- Activity: the pause is an existing feed entry; no new event kind expected.
- Ordering: T-0307 owns `src/core/reaction_pause.py`; T-0311 owns `battle.py` / `reactions_combat.py`; T-0301 owns
  `reactions_invasion.py`. Start after T-0307 and T-0311 are committed. Do not edit `reactions_invasion.py` unless a
  window point needs it (then T-0313 waits for this ticket).

## Steps

1. `src/core/reaction_pause.py` `PAUSE_POINTS` - add the points above; in round 1 of a space combat the start of
   combat, start of round and "before AFB" windows form ONE pause (group them under one key point like
   `AGENDA_REVEALED` groups its WHEN/AFTER, `:48-50`). English pause labels ("Start of the combat round",
   "After the combat roll", "End of combat", "Start of the invasion", "After units are committed").
2. `src/core/invasion_bombard.py` (the bombard roll) and `src/core/invasion.py` (commit `:273-361`, `advance`
   `:958-974`, entering Space Cannon Defense) - `timing.require_no_reaction_pause(state)` with the
   `# protective pause (RULES.md 54.10)` comment.
3. Tests in `tests/test_reaction_pause.py`: for each new point, (a) a party with an action card -> pause opens and the
   closing step raises `ValueError`; (b) after pass/expiry the step works; (c) nobody with an action card -> no
   pause. One test that round 1 with AFB opens exactly one pause before AFB.
4. `tests/test_action_card_windows.py` + regenerate `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`
   (`uv run python -m src.audit.action_card_windows --write`): the 16 cards move to `waits`; update the declared
   samples (`:209-232`: `emergency`, `fire_team`, `bunker` are no longer `rewind`).
5. Re-run `uv run python -m src.audit.component_windows --write` (T-0309) so its report shows the non-action-card
   components at these points as `waits`, and run T-0309's own test file (`tests/test_component_windows`) with
   the QA batch.
6. API flow scenarios in `tests/factions/test_flows_action_cards.py`: Morale Boost played during the pause before the
   round-1 AFB; Parley played during the pause after a commit.

## Done when

- The opponent cannot roll AFB, announce a retreat, roll combat dice, assign hits, close combat, bombard, commit or
  move on from the commit while one of these pauses is open; after the pause everything continues as before.
- `ACTION_CARD_WINDOWS.md`: no card left in "Rewind blocked by a die roll"; slips 0.
- Bot and fuzz smoke tests finish (no stall in a pause).

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_reaction_bluff.py tests/test_action_card_windows.py
uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_battle.py tests/test_invasion.py tests/rulings_general/test_rulings_ac_combat_move.py tests/factions/test_flows_action_cards.py tests/test_activity.py
uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run python -m src.audit.action_card_windows --write
uv run python -m src.audit.component_windows --write
uv run ruff check src/core/reaction_pause.py src/core/invasion.py src/core/invasion_bombard.py tests/test_reaction_pause.py tests/test_action_card_windows.py
uv run mypy src/core/reaction_pause.py src/core/invasion.py src/core/invasion_bombard.py tests/test_reaction_pause.py tests/test_action_card_windows.py
uv run python -m src.audit
```

## Out of scope

- Moving the start-of-round window (T-0311); the 10 s UI default (T-0314); PAX Ghost Squad self-trigger (T-0313).
- Responder order when two players hold cards for the same window (open assumption, click order stays).
- Frontend: `ReactionPauseBanner` already renders every pause.
- Trailer files.

## Result

Done. All points from the ticket (plus Scramble's AFB branch, see below) now open a protective
pause; every closing step waits while it is open.

**Points added (`src/core/reaction_pause.py`, `PAUSE_POINTS`, RULES.md 54.10):**
`COMBAT/START`, `COMBAT_ROUND/START`, `COMBAT_ROLL/BEFORE` (grouped, see below),
`COMBAT_ROLL/AFTER`, `UNIT_ABILITY_USED/AFTER` (Scramble after AFB only — `_key_windows`
filters on `ctx["scramble"] == "afb"`; the Bombardment/Space Cannon branches sharing the point
do not pause), `COMBAT_ROUND/END`, `INVASION/START`, `UNITS_COMMITTED/AFTER`. English labels:
"Start of the combat round" (whole grouped start), "After the combat roll" (combat roll and
AFB Scramble), "End of combat", "Start of the invasion", "After units are committed".

**Grouping:** round 1 of a space combat is ONE pause — all three members key to one canonical
`window_key` (`<round>|combat.round_start|<position/round/attacker/defender/planet>`), each
member counts the others' cards toward eligibility (like `AGENDA_REVEALED`). Verified by
`test_pauza_startu_rundy_r1_jedna_grupa_przed_afb` (exactly one `combat.round_start` key in
`reaction_pause_seen`, no second pause after release).

**Gates** (`timing.require_no_reaction_pause`, each with `# protective pause (RULES.md 54.10)`):
- combat: already gated in `battle.py` (AFB, retreat, roll, assign, sustain, close) — no change;
- `src/core/invasion_bombard.py`: `bombard` (the bombardment roll);
- `src/core/invasion.py`: `commit_ground_forces`, `apply_commit_from_planets`,
  `apply_deploy_commit` (all three commit paths), `advance`, and `_enter` when entering
  `SPACE_CANNON_DEFENSE` (clears `last_commit`).
`reactions_invasion.py` was NOT edited — no point needed it.

**Tests (`tests/test_reaction_pause.py`, T-0312 section):** per point (a) card in hand -> pause
opens, closing step raises `ValueError` ("Players may react now"); (b) pass (grouped case,
quick-on default) / expiry release -> step works; (c) empty hands+deck -> no pause. Cases:
grouped round-1 start before AFB, round-2 start, after combat roll (Fire Team), after AFB roll
(Scramble), end of combat at DONE (Emergency Repairs), start of invasion (bombardment roll AND
first commit), after units committed (advance). Flow scenarios in
`tests/factions/test_flows_action_cards.py`: Morale Boost played during the pause before the
round-1 AFB (AFB refused 422 while open), Parley played during the pause after a commit
(`/tactical/invasion/next` refused 422 while open).

**Reports regenerated:** `ACTION_CARD_WINDOWS.md` — the 16 roll-closed cards (bunker, emergency,
fire_team, ghost_squad, mb1–4, parley, f_prototype, reveal_prototype, s_retreat1–4, waylay; both
sets) moved to `waits`; "Rewind blocked by a die roll" is now empty, slips 0 (official waits
39->57, PAX 37->55; blitz/disable also upgraded holder-gated -> waits). Declared samples updated
in `tests/test_action_card_windows.py` (emergency/fire_team/bunker and blitz/disable -> `waits`;
the assignment-queue scenario now lets the new after-the-roll pause elapse first). Scramble stays
`rewind` overall: its AFB branch pauses, but its Bombardment/Space Cannon branches share the
point without a pause — the audit classifier now says so explicitly
(`src/audit/action_card_windows.py`, `_point_class` TARGET_ASSIGN guard + report notes for
scramble/emergency). `COMPONENT_WINDOWS.md` regenerated: promissory notes at these points moved
to `waits` (component-report slips official 19->13, PAX 18->12 — terminology verified in
Attempt 2); sample updated in `tests/test_component_windows.py`
(`promissory_notes:ragh` slips -> waits).

**Changed files:** `src/core/reaction_pause.py`, `src/core/invasion.py`,
`src/core/invasion_bombard.py`, `src/audit/action_card_windows.py`,
`tests/test_reaction_pause.py`, `tests/test_action_card_windows.py`,
`tests/test_component_windows.py`, `tests/factions/test_flows_action_cards.py`,
`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`, `docs/audit/2026-12-10/COMPONENT_WINDOWS.md`.

### Anti-vacuity

Temporarily commented out the eight new `PAUSE_POINTS` entries in `reaction_pause.py` (edit
tool, no git), ran the new tests:
`uv run pytest -q tests/test_reaction_pause.py -k "pauza_startu or pauza_po or pauza_konca"`
-> **7 failed** (all new T-0312 cases), e.g.
`test_pauza_po_zasunieciu_sil_blokuje_przejscie_dalej`: `assert pause is not None and
pause.label == "After units are committed"` -> `assert (None is not None)`.
Restored the entries; the same file then runs **28 passed**.

### QA (exact ticket commands)

- `uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_reaction_bluff.py tests/test_action_card_windows.py` -> **74 passed** (after updating the two stale samples above).
- `uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_battle.py tests/test_invasion.py tests/rulings_general/test_rulings_ac_combat_move.py tests/factions/test_flows_action_cards.py tests/test_activity.py` -> **353 passed**.
- `uv run pytest -q tests/test_component_windows.py` -> **20 passed** (165 s; first run failed only on the `ragh` sample, updated).
- `uv run python -m src.audit.action_card_windows --write` and `uv run python -m src.audit.component_windows --write` -> both reports regenerated (slips 0 / no roll-blocked rewinds, above).
- `uv run ruff check src/core/reaction_pause.py src/core/invasion.py src/core/invasion_bombard.py tests/test_reaction_pause.py tests/test_action_card_windows.py` -> no issues.
- `uv run mypy src/core/reaction_pause.py src/core/invasion.py src/core/invasion_bombard.py tests/test_reaction_pause.py tests/test_action_card_windows.py` -> no issues.
- `uv run python -m src.audit` -> `Wynik: OK`.
- Fuzz smoke ALONE: `uv run pytest -q -n auto tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py` -> first run 70 passed, 1 failed by xdist worker crash ("gw6 node down: Not properly terminated" on `test_deal_rotation_resolves_each_gain`), no stall; that test alone passed (276 s), and a full re-run of the same command passed **71 passed in 453 s** — no new pauses stall bots/fuzz (expired pauses release on the injected clock; quick windows default ON).

Skipped: none of the ticket QA. Open questions: none. Not committed (orchestrator owns the commit).

### Attempt 2

Reviewer CHANGES_REQUESTED addressed; scope kept to the listed files, no other behaviour change.

- **MUST FIX — Mentak fixture:** `tests/factions/test_flows_mentak.py`
  (`test_pax_sula_mentarion_takes_note_and_card`) put the nonexistent id `direct_hit` in the
  opponent's PAX hand; the new start-of-combat pause made `reaction_pause.sync` ->
  auto-passers -> playability raise "Unknown action card" (422). Fixture now deals the real id
  `dh1` (Direct Hit), preserving the intent: the opponent holds a card that Sula Mentarian
  takes (note + card) after the won combat. The pause/playability path was NOT weakened or
  special-cased to tolerate unknown ids.
- **Redundant `_enter` gate removed:** `src/core/invasion.py` `_enter` no longer gates entry
  into `SPACE_CANNON_DEFENSE`. Verified by grep: the only entries into that phase are
  `invasion.py:982/984`, both inside `advance`, which is gated at its top — no bypass path.
  The gate comment claiming otherwise was removed with it.
- **Gate tests for the other commit paths:** added
  `test_pauza_startu_inwazji_blokuje_commit_z_planet_i_deploy` in `tests/test_reaction_pause.py`
  (same pattern as the existing invasion-start case): fresh COMMIT invasion with Bunker in the
  defender's hand -> pause opens -> `apply_commit_from_planets` (G'hom Sek'kus path) and
  `apply_deploy_commit` (Revenant path) both raise `ValueError` ("react"); after release both
  succeed (infantry landed / mech deployed). Anti-vacuity: with both gate lines temporarily
  commented out (edit tool) the test failed with `DID NOT RAISE ValueError` at the
  `apply_commit_from_planets` case; restored -> green. No accepted gap remains for the gates.
- **`KIND_AFB` constant:** `src/core/reaction_pause.py` now imports `KIND_AFB` from
  `src.core.hooks.reactions_invasion` instead of hardcoding `"afb"` in `_key_windows`.
  Import-cycle check first: `reaction_pause` is imported by `battle` only locally, and the
  module now imports cleanly in all entry orders (`import src.core.reaction_pause`,
  hooks-first, battle-first) — no cycle, so the literal was replaced, not kept.
- **Terminology:** the "slips 19->13 / 18->12" wording refers to the COMPONENT_WINDOWS.md
  counts table (`waits | holder-gated | rewind | slips | unreachable`): official slips
  19->13, PAX slips 18->12, rewind stays 0 in both sets; the ACTION_CARD_WINDOWS.md slips stay
  0. The Result line was reworded accordingly.
- `invasion_bombard.py` needed no Attempt-2 change (included in ruff/mypy QA only).

QA (exact Attempt-2 commands):

- `uv run pytest -q tests/factions/test_flows_mentak.py` -> **12 passed**.
- `uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_reaction_bluff.py tests/test_action_card_windows.py` -> **75 passed** (74 + the new commit-path gate test).
- `uv run pytest -q tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_battle.py tests/test_invasion.py tests/rulings_general/test_rulings_ac_combat_move.py tests/factions/test_flows_action_cards.py tests/test_activity.py` -> **353 passed**.
- `uv run pytest -q tests/test_component_windows.py` -> **20 passed** (140 s).
- `uv run ruff check src/core/reaction_pause.py src/core/invasion.py src/core/invasion_bombard.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_mentak.py` -> no issues.
- `uv run mypy src/core/reaction_pause.py src/core/invasion.py src/core/invasion_bombard.py tests/test_reaction_pause.py tests/test_action_card_windows.py` -> no issues.
- `uv run python -m src.audit` -> `Wynik: OK`.
- Fuzz smoke not re-run (already green twice in Attempt 1, per instructions).

Skipped: none. Status stays `review`. Not committed.
