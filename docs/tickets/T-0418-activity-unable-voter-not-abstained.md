---
id: T-0418
title: Activity says "could not vote" (not "abstained") for a PAX player unable to vote
status: done
owner: builder
scope: mixed
created: 2026-12-12
---

## Goal

When a player who cannot vote passes on an agenda in a PAX game, the Activity feed says they could not vote,
not that they abstained - matching the rule that they are not abstainers (T-0413). A real abstention still reads
"abstained".

## Context

- Rule: `docs/rules_pax/R_absol_rules.md:34` (8.14b) - an unable voter is not an abstainer.
- Backend since T-0413 (`47c2cc7c`): `src/core/agenda_phase.py:1138-1149` records such a player in
  `agenda.blocked`, not `agenda.abstained`.
- Activity derivation: `src/core/activity.py:576-577` maps the `abstain` commit verb to `agenda.abstain`
  regardless of where the player ended up. Fix there: when the player landed in `agenda.blocked` (compare
  before/after state as the other derivations do), emit a distinct kind, e.g. `agenda.cannot_vote`.
- Frontend: `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:1078-1079` - add the
  new kind ("{actor} could not vote"); keep the type union / kind list in sync wherever kinds are enumerated.
- Tests: `tests/test_activity.py` (append), and the existing `describeActivity` test files (pick the one that
  covers `agenda.*` kinds).

## Steps

1. `src/core/activity.py` - distinct kind for a pass that lands in `agenda.blocked`.
2. `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` - text for the new kind.
3. `tests/test_activity.py` - PAX unable voter -> new kind; official zero-vote abstain -> still `agenda.abstain`.
4. Frontend test for the new line (query by role/text).

## Done when

- PAX unable voter: "could not vote"; a voluntary abstention: "abstained"; official game unchanged.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_agenda_phase.py
uv run ruff check src/core/activity.py
uv run mypy src/core/activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- `src/core/agenda_phase.py`, `src/core/hooks/reactions_agenda.py` (T-0419).

## Result

- Changed files:
  - `src/core/activity.py` - `_parse_agenda`: an `abstain` commit whose player newly lands in
    `agenda.blocked` (before/after comparison) now emits `agenda.cannot_vote`; a pass landing in
    `agenda.abstained` still emits `agenda.abstain` (official game unchanged).
  - `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` - new case:
    `agenda.cannot_vote` renders "{actor} could not vote". No type-union change needed: `Activity.action`
    is a plain `string` and `ActivityKind` enumerates categories, not actions (checked
    `frontend/src/api/boardQueries.ts`).
  - `tests/test_activity.py` (append) - `test_pax_unable_voter_is_could_not_vote_not_abstained`
    (blocked, not abstained -> `agenda.cannot_vote`) and
    `test_official_zero_vote_pass_stays_abstained` (abstained -> `agenda.abstain`).
  - `frontend/.../ActivityPanel/describeActivity.agendaRiders.test.tsx` - the `agenda.*` describeActivity
    test file: new "could not vote" (and not "abstained") test plus an abstention regression test.
- QA (ticket commands, all run in this session):
  - `uv run pytest -q tests/test_activity.py tests/test_agenda_phase.py` - 153 passed.
  - `uv run ruff check src/core/activity.py` - no issues.
  - `uv run mypy src/core/activity.py` - no issues.
  - `npx tsc --noEmit -p tsconfig.app.json` (in `frontend/`) - no errors.
  - `npx eslint src/domains/game-shell/components/ActivityPanel` - no issues.
  - `npx vitest --run src/domains/game-shell/components/ActivityPanel` - 30 files, 121 tests passed.
- Skipped: none of the ticket QA. No full suite (per instructions).

### Anti-vacuity

Reverted only my own production hunks (backend `agenda.cannot_vote` branch removed; frontend case
removed), ran the new tests, then restored both hunks:

- Backend failure: `test_pax_unable_voter_is_could_not_vote_not_abstained` -
  `AssertionError: assert ('scoring', '...bstain', 'p1') == ('scoring', '...t_vote', 'p1')`
  at `tests/test_activity.py:3168` (1 failed, 1 passed - the official-abstain test stayed green, as it should).
- Frontend failure: "says a PAX player unable to vote could not vote, not abstained" -
  `expected 'Agenda Cannot Vote' to match /could not vote/` at
  `describeActivity.agendaRiders.test.tsx:59` (1 failed, 3 passed).
- After restoring: `uv run pytest -q tests/test_activity.py -k "cannot_vote or stays_abstained or
  unable_voter"` - 2 passed; the full frontend ActivityPanel vitest run above - 121 passed.
