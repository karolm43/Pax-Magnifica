---
id: T-0016
title: Fix three rule bugs that random bots ran into
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

Three situations work as the cards say, for people and bots: the token a player spends for Nekro
Malleon goes back to reinforcements, the owner of a planet can allow the Titans' sleeper token, and a
player in a Jupiter Brain bonus turn who has nothing left to do can end it.

## Context

- Reported in the `## Result` of T-0009, with replays:
  - `uv run python -m tests.engine.fuzz --replay 3 --scenario combat` - Nekro Malleon
    (`src/core/hooks/factions/nekro.py::malleon_choice`): the command token disappears (15 != 16 in
    the conservation invariant). Compare `command_tokens.spend_from_pool` with
    `spend_to_reinforcements` and how other "spend a token" effects do it.
  - `uv run python -m tests.engine.fuzz --replay 6 --scenario siege` - Titans
    (`src/core/hooks/factions/titans.py::slumberstate_consent`): the sleeper token is placed for the
    player who answers, not for the Titans, so "Allow" is always rejected.
  - Jupiter Brain (`planets_legendary._jupiter`, `GameState.bonus_turn`, `turn_flow.end_turn`): a
    player who already passed and has no legal action left in the bonus turn cannot end it, so
    `legal_actions` is empty and the game stops.
- Rules and rulings: `docs/rules_tirules/F_nekro*.md` (Malleon), `F_ul.md` (Slumberstate Computing),
  `C_*` for Jupiter Brain, and the matching `docs/rules/R<NN>.md` sections. Read them first. If the
  text does not decide what happens with Jupiter Brain, set `blocked` and write the question.

## Steps

1. Fix the three places in `src/core/` in the smallest correct way, through the central functions.
2. Check whether the same mistake exists elsewhere: other users of `spend_from_pool` that should
   return the token, other `decide=True` hooks with a `decider` that use `player_id` as the owner.
   Fix only clear cases and list the rest.
3. `src/engine/legal.py::_action_phase` - only if the Jupiter Brain fix needs the generator to offer
   `turn_end` (another builder edits other functions of that file now; keep the edit local).
4. Tests: `tests/factions/test_nekro.py`, `tests/factions/test_titans.py` (with the ruling tags used
   in those files), the API flow file of each faction when the decision has a scenario, the file that
   covers Jupiter Brain, and `tests/engine/test_legal_windows.py` for the empty move list.

## Done when

- No rule error in either replay (the repeated-request limit for replay 6 is in T-0011) and the bonus
  turn can always be ended.

## QA

```bash
uv run pytest -q -n 4 tests/factions -k "nekro or titans"
uv run pytest -q -n 4 tests -k "jupiter or bonus_turn or puppets or turn_flow or legendary" --ignore=tests/engine
uv run pytest -q -n 4 tests/engine/test_legal_windows.py tests/test_ruling_coverage.py
uv run python -m tests.engine.fuzz --replay 3 --scenario combat
uv run python -m tests.engine.fuzz --replay 6 --scenario siege
uv run ruff check src/core src/engine tests/factions
uv run mypy src/core
```

## Out of scope

- Everything else in those factions, the arena, frontend.

## Result

Status: **review**. All three rule bugs are fixed, replay 3 and both frozen arena states are green, and
replay 6 no longer breaks a rule (its remaining repeated-request limit belongs to T-0011).

### Changed files

- `src/core/hooks/factions/nekro.py` - Nekro Malleon "spend 1 command token from your command sheet"
  now calls `command_tokens.spend_to_reinforcements` instead of `spend_from_pool`. A spent token returns
  to reinforcements (R30 secondary: "spends 1 token from the strategy pool (returns to reinforcements)";
  R05: 16 tokens per player); the old call deleted it from the game (15 != 16).
- `src/core/hooks/factions/titans.py::slumberstate_consent` - the Ul player (`player_id`, the offer's
  owner) places the token, as before; the actual failure was a **stale token source**, not the owner:
  several requests for the same token can wait at once, and by the time the controller answered, the
  named token had already moved. The answer now lapses (like the existing "a sleeper arrived meanwhile")
  instead of raising "There is no sleeper token of yours there" from a mandatory offer that can never be
  satisfied. The ticket's original diagnosis ("placed for the player who answers") is not what the code
  did - verified by a direct repro (source `newalbion` -> `faction_tokens.on_planet(thibah)` == `p1`).
- `src/core/turn_flow.py::end_turn` - the "one action or pass" judge is skipped for a Jupiter Brain
  bonus turn (`bonus_turn.player == active` and `not_a_turn=False`); Puppets on a String keeps it (there
  the pass IS the bonus action). The bonus action comes after the player's real turn, which is over.
- `src/engine/legal.py::_action_phase` (only that function, one branch) - the Jupiter Brain branch now
  offers `act.TurnEnd` FIRST of all candidates (R65.4: "first = the safe default"; the runner falls back
  to it and the passive `first` bot always plays it), then the bonus actions. It closes `bonus_turn` and
  resumes the turn order, so it is a real exit, not a no-op pass.
- `docs/rules/R60.md` (60.4 Jupiter Brain) and `docs/rules/R62.md` (62 / Slumberstate paragraph) - the
  two decisions above, with their sources (`assets/planets/thundersedge.json`, `F_ul.md`).
- Tests: `tests/factions/test_nekro.py` (token returns to reinforcements), `tests/factions/test_titans.py`
  (`test_slumberstate_zgoda_po_zmianie_zetonu_bez_efektu`), `tests/factions/test_flows_nekro.py`
  (`cc_reinf` +1 through the API), `tests/factions/test_flows_titans.py`
  (`test_slumberstate_prosba_wygasa_po_przeniesieniu_zetonu`), `tests/test_legendary_planets.py`
  (`test_jupiter_brain_bonus_turn_can_be_ended_without_an_action`, both entry paths + nothing done),
  `tests/engine/test_legal_windows.py` (`candidates[0].kind == "turn_end"` for a passed Jupiter Brain
  player, and the existing after-an-action test keeps `TurnEnd` first).

Step 2 audit: the other `spend_from_pool` users move the token somewhere real (naalu/mahact return it or
hand it to a pool, retreat/tactical place it on the board) - no second lost token. Handlers of
`decide=True` hooks that need the responder read `ctx["decider"]` (arborec, empyrean, jolnar, naalu,
yssaril, sardakk, nomad, technologies_combat); the Ul handler correctly uses the hook owner. No clear
sibling bug found; a full audit of all ~40 `decider=` hooks was not done (out of this ticket).

### QA (run in this session)

- `uv run pytest -q -n 4 tests/factions -k "nekro or titans"` -> **168 passed in 9.59s**.
- `uv run pytest -q -n 4 tests -k "jupiter or bonus_turn or puppets or turn_flow or legendary" --ignore=tests/engine`
  -> **115 passed, 1 skipped in 11.29s**.
- `uv run pytest -q -n 4 tests/engine/test_legal_windows.py tests/test_ruling_coverage.py`
  -> **23 passed in 6.96s**.
- `uv run pytest -q -n 4 tests/engine/test_legal_windows.py tests/engine/test_passive_games.py`
  (after `TurnEnd` moved first) -> **18 passed in 37.02s**.
- `uv run python -m tests.engine.fuzz --replay 3 --scenario combat` -> **OK, seed=3, 4 players, 883
  steps, 0 failed** (222.7s).
- `uv run python -m tests.engine.fuzz --replay 6 --scenario siege` -> **no rule error**; it still reaches
  `max_steps 6000` (5946 steps, round 3) only because of the repeated no-cost `titansbt` requests - the
  request limit moved to **T-0011**. The old sleeper `ValueError` is gone (`rejected candidates: 10`, none
  about sleepers); 2807 requests + 2798 consents in 3 rounds.
- `uv run ruff check src/core src/engine tests/factions` -> **All checks passed!**
- `uv run mypy src/core` -> **Success: no issues found in 263 source files**.
- `uv run ruff check src/engine/legal.py` / `uv run mypy src/engine/legal.py` (after the `TurnEnd` move)
  -> **Ruff: No issues found** / **Success: no issues found in 1 source file**.
- Extra targeted: `pytest tests/test_legendary_planets.py -k jupiter` -> 5 passed;
  `tests/factions/test_titans.py -k slumberstate` -> 5 passed; `tests/factions/test_nekro.py -k malleon`
  -> 3 passed; `test_flows_nekro.py test_flows_titans.py -k "malleon or slumberstate"` -> 3 passed.

### Frozen arena states (both end to end, re-run after `TurnEnd` moved first)

Loaded `state` via `GameState.model_validate` + `map` via `HexGrid.from_placements`, then repeatedly took
the first candidate `act.apply_action` accepts (rejected candidates skipped, like the arena):

- `arena_reports/frozen_failures/match_seed2-s1-r1.json` (`ended_passed=True`: passed, ended the turn,
  then accepted Jupiter Brain) -> first candidate `turn_end`, then `phase_next` -> **STATUS, 2 steps**.
- `arena_reports/frozen_failures/match_seed1-s1-r2.json` (`ended_passed=False`, passed during the bonus
  action) -> first candidate `turn_end`, then `phase_next` -> **STATUS, 2 steps**.
- Before the fix both refused: "You must take an action (strategic, tactical, or component) or pass
  before ending your turn."

