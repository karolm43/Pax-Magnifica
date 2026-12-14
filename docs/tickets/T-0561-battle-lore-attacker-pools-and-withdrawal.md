---
id: T-0561
title: Battle lore - attacker-only ground texts move to the attacker pool; a retreat-ended draw is a withdrawal, not an annihilation
status: open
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
