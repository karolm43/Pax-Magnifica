---
id: T-0418
title: Activity says "could not vote" (not "abstained") for a PAX player unable to vote
status: open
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
