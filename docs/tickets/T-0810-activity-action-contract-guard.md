---
id: T-0810
title: Contract guard - every Activity action the backend emits has its own headline in the feed
status: done
owner: builder
scope: mixed
created: 2026-12-20
---

## Goal

No Activity feed entry ever shows a prettified raw key ("Tactical produce", "Transaction agreed") instead of a real
sentence. One guard test fails the moment someone adds a new `action` in the backend without teaching the feed to
describe it - instead of finding this class of bug by audit again.

## Context

- Plan: `docs/plans/hotspot-audit.md` "Follow-up (retro)" - wave 0 found two backend-label vs frontend-reader
  mismatches in the feed; after wave 1 the plan asks for this contract test.
- Backend: `src/core/activity.py`. Entry model `Activity` `:249-268`, `action: str` `:255` - free string, no list of
  all values. `Activity` is built only in this module: `_combat_named` `:524-579`, `_unlabelled_entry` `:2310-2337`,
  `derive_activity` `:2359-2497`. Values come from literals in `_parse_flow` `:350-395`, `_parse_strategy` `:398-409`,
  `_parse_tactical` `:412-441`, `_parse_combat` `:444-469`, `_parse_economy_scoring` `:585-617`, `_parse_agenda`
  `:620-662`, plus `_combat_named` `:540,552,561-565,575`, `_unlabelled_entry` `:2325,2333`, `derive_activity`
  `:2371,2408,2425`. Dynamic families: `f"tactical.{arg}"` with `arg in ("activate","move","produce")` `:417-418`;
  `f"transaction.{parts[1]}"` `:594` with `_TABLE_STEPS = {"opened","agreed","closed"}` `:582`; literals
  `"transaction"` `:590`, `"update"` `:2333`. Roughly 67 distinct values. Comment `:191` already asks authors to
  update `describeActivity.tsx` by hand.
- Frontend: `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` - `headlineFor` does
  `switch (a.action)` `:875-1334`; `default:` `:1332-1333` returns `prettifyId(a.action...)` = the raw-key leak this
  guard prevents. `ACTION_GLYPH` table `:101-126` (icons, not part of this contract).
- Existing pattern for a Python test reading a frontend file: `tests/test_card_text_sync.py:32,70-75`,
  `tests/test_hero_board_fx_guard.py:17,50` (`read_text` + regex). Follow it; no codegen.
- Line numbers are from 2026-12-20; T-0768 (`activity.py`) and T-0769 (`describeActivity.tsx`) land first and shift
  them - re-locate by name.
- Guard `tests/test_activity.py` stays as is (T-0768 owns it; do not edit).

## Steps

1. `src/core/activity.py` - add a module-level `ACTIVITY_ACTIONS: frozenset[str]` listing every `action` value the
   module can emit, the dynamic families expanded (`tactical.activate|move|produce`, `transaction.opened|agreed|closed`).
   Build the two dynamic families from their existing source tuples/sets, do not retype them. Update the `:191`
   comment to point at this set and the guard.
2. `+tests/test_activity_contract.py`:
   - **Completeness:** AST-walk `src/core/activity.py`; collect every string constant used as an action (the `action=`
     keyword of `Activity(...)` and the action slot of what the `_parse_*` helpers return - read the real return
     shapes first). Assert the collected set (with the two f-string families expanded) equals `ACTIVITY_ACTIONS`.
     Any literal the walk cannot classify goes into an explicit `_NOT_ACTIONS` set with a one-line reason; keep it
     short.
   - **Contract:** read `describeActivity.tsx`, take the body of `headlineFor` (from `switch (a.action)` to the end of
     that switch), collect `case "<value>":` labels. Assert `ACTIVITY_ACTIONS - cases == set()`; the failure message
     lists the missing actions and says "add a headline case in describeActivity.tsx".
   - The regex must not match `case` labels of other switches in the file (`describeFact` etc.).
3. `describeActivity.tsx` - only if step 2 finds missing actions: add a real headline case per missing action, wording
   in the style of its neighbours, plus one vitest assertion per added case in the matching
   `describeActivity.*.test.tsx` (pick the file by feature). If more than 5 are missing, stop and report the list
   in `## Result` instead of writing them (director decides the wording batch).

## Done when

- `ACTIVITY_ACTIONS` exists and the completeness test proves it equals the emitted set.
- The contract test is green: every action has its own headline case; no action reaches the `prettifyId` default.
- `### Anti-vacuity`: (a) add a fake `"debug.fake"` action literal to `_unlabelled_entry` -> completeness test fails;
  (b) delete one existing `case` label in `headlineFor` -> contract test fails naming that action. Revert both.

## QA

```bash
uv run pytest -q tests/test_activity_contract.py tests/test_activity.py
uv run ruff check src/core/activity.py tests/test_activity_contract.py
uv run mypy src/core/activity.py tests/test_activity_contract.py
uv run pytest -q tests/test_tickets.py
```

Only if step 3 touched the frontend:

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Fact types (`describeFact`) and icons (`ACTION_GLYPH`) - a later guard if the action one pays off.
- Changing any existing headline wording; changing the `default:` fallback.
- `tests/test_activity.py` (T-0768) and the T-0769 fixes.

## Result

- Changed `src/core/activity.py`: added `ACTIVITY_ACTIONS` (67 actions), hoisted
  `_TACTICAL_STEPS` / `_TABLE_STEPS` as the source tuple/set the dynamic families expand from,
  and updated the `ActivityFact` comment to point at the set and guard.
- Added `tests/test_activity_contract.py`: AST completeness walk over `Activity(...)`
  `action=` keywords and `_Parsed` return slot 1 (expanding the two f-string families), plus
  `headlineFor` switch-slice contract test; `_NOT_ACTIONS` is empty.
- Step 3 not needed: step 2 found no missing actions, so `describeActivity.tsx` is unchanged.
- QA:
  - `uv run pytest -q tests/test_activity_contract.py tests/test_activity.py tests/test_tickets.py` - 187 passed.
  - `uv run ruff check src/core/activity.py tests/test_activity_contract.py` - clean.
  - `uv run mypy src/core/activity.py tests/test_activity_contract.py` - clean.
  - Frontend QA skipped (no frontend change).
- Open questions: none.

### Anti-vacuity

- (a) Completeness: temporarily changed `_unlabelled_entry`'s `action="update"` to
  `action="debug.fake"`; `test_activity_actions_match_what_the_module_emits` failed at
  `tests/test_activity_contract.py:144` with
  `AssertionError: ACTIVITY_ACTIONS drifted from src/core/activity.py: emitted but not listed: ['debug.fake']; listed but not emitted: []`.
  Restored to `"update"`; test green.
- (b) Contract: temporarily deleted `case "turn.undo":` from `headlineFor` in
  `describeActivity.tsx`; `test_every_activity_action_has_its_own_headline_case` failed at
  `tests/test_activity_contract.py:154` with
  `AssertionError: missing headline cases for actions ['turn.undo']: add a headline case in describeActivity.tsx`.
  Restored the case; test green, `describeActivity.tsx` has no diff.

### Attempt 2

- `tests/test_activity_contract.py`: the scan now returns `(emitted, unresolved)` and the test
  fails on any unclassified recognised action position with its line and source expression;
  `_NOT_ACTIONS` is replaced by `_UNRESOLVED_ALLOWLIST` (empty). `AnnAssign` locals are
  resolved; blocked/unresolvable locals cannot pass through as parsed actions. The walk
  covers every function scope (methods and nested functions), skips only their own nested
  scopes, and flags any `Activity(...)` outside a walked scope. The `_parse` dispatcher's
  `_Parsed` pass-through is resolved to the collected helper actions.
- Frontend slicing: brace-matches the `headlineFor` `switch (a.action)` body (strings and
  comments skipped) and anchors case labels with `^\s*case\s+"([^"]+)":` + `re.MULTILINE`.
  The contract test also asserts no stale frontend cases (`cases - ACTIVITY_ACTIONS == set()`);
  the old slice-guard test is folded into it.
- QA: `uv run pytest -q tests/test_activity_contract.py tests/test_activity.py tests/test_tickets.py`
  - 186 passed; `uv run ruff check src/core/activity.py tests/test_activity_contract.py` and
  `uv run mypy src/core/activity.py tests/test_activity_contract.py` - clean. Frontend QA
  skipped (no frontend change).
- Anti-vacuity: temporarily replaced `_unlabelled_entry`'s `action="update"` with
  `action=f"debug.{label}"`; the completeness test failed listing
  `line 2424: f'debug.{label}'` as unclassified. Restored -> green. Temporarily commented out
  `case "turn.undo":` in `headlineFor`; the contract test failed naming `['turn.undo']`.
  Restored -> green, `describeActivity.tsx` has no diff. Synthetic scan checks also confirmed
  `AnnAssign` resolves, unknown f-strings/module constants/BinOps/local tuple returns fail as
  unresolved, and nested functions/methods are walked.
