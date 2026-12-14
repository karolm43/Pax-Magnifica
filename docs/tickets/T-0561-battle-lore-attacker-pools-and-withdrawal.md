---
id: T-0561
title: Battle lore - attacker-only ground texts move to the attacker pool; a retreat-ended draw is a withdrawal, not an annihilation
status: done
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

The battle story never says "the planet fell" when the defender held it, and never says both fleets were wiped out
when the battle ended because one side withdrew (Skilled Retreat ends the combat as a draw with ships left). The
battle summary, the system's battle history and the Chronicle all tell the same story; the end-of-game
"mutual destruction" feat only counts battles where both sides were really destroyed.

## Context

- Source: `docs/audit/2026-12-14/LORE_REVIEW.md`, `## T-0555 verdict`, recurring problems 2 and 3. User decision
  2026-12-14: move the texts to the attacker pools; fix the classification in logic.
- `frontend/src/entities/lore/battleLore.ts`: `Pool = { any, attacker?, defender? }` (line 51); `attacker` /
  `defender` sub-pools are used only when that side won (`describeBattle`, lines 433-465). `classifyBattle`
  (404-419) returns `annihilation` for every `winner === null` with losses.
- When `winner` is null in the engine: `src/core/battle.py:2976-2986` (no side has units -> real mutual destruction)
  and `src/core/battle.py:3101-3114` `end_combat_as_draw`, called by Skilled Retreat
  (`src/core/hooks/reactions_combat.py:614-628`), which records `combat.retreated[player] = destination`.
  A normal retreat leaves one side alive, so it has a winner.
- Data per caller:
  - `frontend/src/domains/battle/BattleSummary.tsx:55-85` - `view.retreated` (`frontend/src/api/boardQueries.ts:202`).
  - `frontend/src/domains/map/components/SystemDossier/SystemBattleHistory.tsx:44-61` - `BattleHistoryEntry`; the
    backend record has `"retreated"` (`src/core/chronicle.py:127`); check the frontend type exposes it.
  - `frontend/src/domains/chronicle/buildChronicle.ts:185-214` - Activity `combat.end` facts; `src/core/activity.py:454-475`
    `_battle_summary` emits `battle_result` without retreat info.
- `src/core/chronicle.py:551-560` "mutual_destruction" feat uses the same wrong test (`winner is None` and losses).
- Guards: `tests/test_activity.py` (new fact field must be described or ignored by `describeActivity.tsx`),
  `tests/test_chronicle.py`, `tests/test_chronicle_feats.py`.

## Steps

1. `src/core/activity.py` `_battle_summary` - when `combat.retreated` is non-empty, add one
   `ActivityFact(type="battle_retreat", player_id=<pid>, value=<destination>)` per retreated player. Check
   `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` ignores or describes it, and append
   a case to `tests/test_activity.py`.
2. `src/core/chronicle.py:551` - "mutual_destruction" only for battles with `winner is None`, losses > 0 and an empty
   `retreated`. Test in `tests/test_chronicle_feats.py` (a Skilled Retreat draw is not mutual destruction).
3. `frontend/src/entities/lore/battleLore.ts`:
   - add `BattleClass` `"withdrawal"` and an optional `BattleLoreInput.retreated: boolean`;
   - `classifyBattle`: `winner === null && retreated` -> `"withdrawal"`; `winner === null` with losses and no retreat
     -> `"annihilation"` (unchanged); no losses -> `"standoff"`;
   - write the `withdrawal` pools: space `any` 6 templates, ground `any` 1 neutral fallback (ground combat has no
     retreat), plus 3 `HEADLINES.withdrawal`. Plain English, no numbers, no invented canon, no -ing closers; use only
     `{A}`, `{D}`, `{where}`, `{lostW}`, `{lostL}`, `{rounds}` (in a draw `{lostW}` = attacker losses,
     `{lostL}` = defender losses, see line 445);
   - ground `crushing`, `decisive`, `pyrrhic` (and any other ground class) `any` templates that only fit an attacker
     win ("the planet fell", "the landing", "{L} dug in", "{where} is taken", incl. `ground.pyrrhic.any.2` and `.4`)
     move unchanged into that class's `attacker` array; each class keeps at least 3 `any` templates (write neutral
     ones in the same style if fewer remain).
4. Pass `retreated` from all three callers: `BattleSummary.tsx` (`Object.keys(view.retreated).length > 0`),
   `SystemBattleHistory.tsx` (record field), `buildChronicle.ts` (any `battle_retreat` fact).
5. `frontend/src/entities/lore/battleLore.test.ts` - classify cases (draw + retreat -> withdrawal; draw with losses, no
   retreat -> annihilation), and: every ground `any` template rendered for a defender win does not contain "fell",
   "landing", "is taken", "dug in".

## Done when

- A Skilled Retreat draw reads as a withdrawal in all three places; a real mutual destruction still reads as
  annihilation; the end-of-game feat does not count withdrawals.
- No ground `any` template assumes the attacker won.
- New tests red on HEAD, green after (Anti-vacuity).

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_chronicle.py tests/test_chronicle_feats.py
uv run ruff check src/core/activity.py src/core/chronicle.py
uv run mypy src/core/activity.py src/core/chronicle.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore src/domains/battle src/domains/map/components/SystemDossier src/domains/chronicle
npx vitest --run src/entities/lore src/domains/battle src/domains/chronicle src/domains/map/components/SystemDossier src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Combat rules, Skilled Retreat behaviour, `combat.outcome` values, other battle classes' thresholds.
- `buildChronicle.ts` `fill()` (T-0560 owns it; touch only the `combat.end` block, lines ~185-214).

## Result

Changed files (11):

- `src/core/activity.py` (`_battle_summary` only): one `battle_retreat` fact per retreated player
  (`player_id`, `value` = destination system).
- `src/core/chronicle.py`: `mutual_destruction` now requires an empty `retreated`; `battle_history()`
  now also exposes `retreated` (list of player ids) — the internal record already had it
  (`record_battle`), the UI view did not, so the dossier could not read it otherwise.
- `frontend/src/entities/lore/battleLore.ts`: `BattleClass` `"withdrawal"`, optional
  `BattleLoreInput.retreated`, `classifyBattle` returns `"withdrawal"` for a retreated draw;
  space `withdrawal.any` (6 new templates), ground `withdrawal.any` (1 neutral fallback),
  `HEADLINES.withdrawal` (3); ground attacker-only templates moved unchanged into `attacker` pools.
- `frontend/src/domains/battle/BattleSummary.tsx`: passes `retreated` from `view.retreated`.
- `frontend/src/domains/map/components/SystemDossier/SystemBattleHistory.tsx`: passes `retreated`
  from the record; `frontend/src/entities/data/types.ts`: `BattleHistoryEntry.retreated?: string[]`
  was missing, added (optional, existing fixtures unaffected).
- `frontend/src/domains/chronicle/buildChronicle.ts`: only the `combat.end` block — `retreated`
  from any `battle_retreat` fact (`fill()` untouched, T-0560's).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`: one
  `battle_retreat` case in `describeFact` ("<player>: withdrew to <system>").
- Tests: `tests/test_activity.py`, `tests/test_chronicle_feats.py`,
  `frontend/src/entities/lore/battleLore.test.ts`.

Moved template ids (ground `any` -> that class's `attacker`, text unchanged; indices are pre-move):

- `crushing.any.0` ("fell" — banned phrase for a defender win), `.1` ("{L} dug in"), `.2`
  ("the defenses"/"the defenders"), `.5` (drop-pods landed / "taking the ground"), `.7`
  (spaceports opened to {W}), `.8` ("No garrison held the ground afterward"), `.9`
  ("{L} prepared defenses"). `crushing.any` keeps 3.
- `decisive.any.8` (columns reached the capital), `.9` (governors swore allegiance). Keeps 8.
- `hard_fought.any.5` ("landing zones"). Keeps 9.
- `pyrrhic.any.0` (garrison left for the next attack), `.2` ("{where} is taken"), `.3` (capture by
  {W}), `.4` ("The planet fell"), `.5` ("the landing"), `.6` (occupation / "the defenders"), `.9`
  (banner raised). New `pyrrhic.attacker` pool; `any` keeps 3.
- `skirmish.any.3` (patrol onto {where}). New `skirmish.attacker` pool; `any` keeps 9.

Small deviation, same file: two ground decisive `defender` templates contained "landing"
("{A}'s landing", "landing zones"); the Step 5 test renders defender-win texts (any + defender
pools), so they were reworded to "assault" / "drop zones" with meaning preserved. No other
defender/space templates touched.

### Anti-vacuity

New tests were written first and run red on HEAD, then the production hunks were temporarily
disabled by edit (activity loop, chronicle condition, `classifyBattle` withdrawal branch), the
tests failed again, changes restored, tests green:

- `test_zamkniecie_walki_z_odwrotem_daje_fakt_battle_retreat` — red: `assert [] == [('p1', '102')]`
  at `tests/test_activity.py:962`.
- `test_skilled_retreat_draw_is_not_mutual_destruction` — red: `'mutual_destruction' not in {...}`
  assertion at `tests/test_chronicle_feats.py:147` (feat present for a Skilled Retreat draw).
- `battleLore.test.ts` withdrawal classify/describe cases — red: `expected 'annihilation' to be
  'withdrawal'`; defender-win banned-phrase case — red: `is taken in "Mecatol Rex is taken, …"`.
- After restore: all green (188 pytest passed; `battleLore.test.ts` 6 passed).

### QA

- `uv run pytest -q tests/test_activity.py tests/test_chronicle.py tests/test_chronicle_feats.py`
  — 188 passed.
- `uv run ruff check src/core/activity.py src/core/chronicle.py` — clean.
  `uv run mypy src/core/activity.py src/core/chronicle.py` — no issues.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` — clean on the final run (an earlier run
  showed one error in `domains/setup/room/LobbyRoom.test.tsx`, the parallel session's file,
  untouched here; it no longer appears).
- `npx eslint src/entities/lore src/domains/battle src/domains/map/components/SystemDossier
  src/domains/chronicle src/domains/game-shell/components/ActivityPanel` — exit 0.
- `npx vitest --run src/entities/lore src/domains/battle src/domains/chronicle
  src/domains/map/components/SystemDossier src/domains/game-shell/components/ActivityPanel`
  — 85 files, 628 tests passed.

Skipped: nothing in the ticket QA list. No commit made (orchestrator owns it). Parallel-session
files (`setup/**`, `src/engine/actions.py`, `tests/engine`, `test_card_hold.py`, T-0536/T-0557
tickets) were not touched.

### Attempt 2

Reviewer fixes:

- SHOULD_FIX (`battleLore.ts:185`): the sixth space withdrawal template no longer ends with an
  -ing closer — now "...and ships remained in flight on both sides." (past tense, same
  placeholders). Checked all new withdrawal templates and headlines: no other -ing closer; two
  templates also dropped the -ing adjective "surviving" ("ships from both fleets left the field",
  "the ships of both sides withdrew").
- NIT: `src/core/activity.py` fact catalogue comment now lists `battle_retreat` (player_id =
  who withdrew, value = destination system, emitted by `_battle_summary`).
- NIT: `tests/test_activity.py` battle_retreat test extended — two retreated players inserted
  out of order (`{"p2": "000", "p1": "102"}`) yield two facts sorted by player:
  `[("p1", "102"), ("p2", "000")]`.
- NIT: new vitest `describeActivity.battleRetreat.test.tsx` renders a `combat.end` entry with a
  `battle_retreat` fact and asserts "Jace" + "withdrew to System 102" appears.

Anti-vacuity (Attempt 2): with the `_battle_summary` loop temporarily disabled by edit, the
extended test failed at `tests/test_activity.py:963`; with the `battle_retreat` case temporarily
disabled in `describeActivity.tsx`, the new vitest failed (1 failed). Both restored by edit,
then green. The template reword is wording only — covered by the existing withdrawal
placeholder/class tests, unchanged in behaviour.

QA (Attempt 2):

- `uv run pytest -q tests/test_activity.py tests/test_chronicle.py tests/test_chronicle_feats.py`
  — 188 passed. `uv run ruff check src/core/activity.py src/core/chronicle.py` — clean.
  `uv run mypy src/core/activity.py src/core/chronicle.py` — no issues.
- `npx tsc --noEmit -p tsconfig.app.json` — clean.
  `npx eslint src/entities/lore src/domains/game-shell/components/ActivityPanel` — exit 0.
- `npx vitest --run src/entities/lore src/domains/battle src/domains/chronicle
  src/domains/map/components/SystemDossier src/domains/game-shell/components/ActivityPanel`
  — 86 files, 629 tests passed (one more than Attempt 1: the new battleRetreat test).

Status stays `review`. No commit.

Follow-up (comment language): the three Polish T-0561 comments (in `describeActivity.tsx`,
`entities/data/types.ts`, `battleLore.ts`) translated to English; nothing else changed.
`npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint` on the 3 files exit 0.

### Orchestrator verification

- Reviewer (Muse Ember) attempt 1: CHANGES_REQUESTED (one -ing closer in a withdrawal template + NITs); fixed in Attempt 2. Orchestrator found three Polish comments; translated.
- QA rerun: pytest activity + chronicle + feats 188 passed; ruff and mypy clean; tsc, eslint clean; vitest 629 passed.
