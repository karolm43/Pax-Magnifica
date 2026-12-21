---
id: T-0821
title: Activity fact types and actions become closed Literal vocabularies in core
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

Every line of the Activity feed is built from a closed, typed list of fact types and actions, so a typo or an
undeclared new effect fails `mypy`/tests instead of silently vanishing from the turn log. Nothing changes for the
player: the same entries, the same JSON on the wire.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 01". Glossary: `GLOSSARY.md` (**Activity entry**,
  **Activity action**, **Activity fact**).
- Pure refactor. Programme invariant (spec § "Invariant"): no game behaviour change.
- `src/core/activity.py`:
  - `ActivityKind = Literal[...]` at `:46` (already closed; pattern to follow).
  - `class ActivityFact` at `:59`, `type: str` at `:195`; the 130-line prose comment listing the fact types at
    `:64-194`.
  - `class Activity` at `:252`, `action: str` at `:258`.
  - `ACTIVITY_ACTIONS` frozenset at `:285-351` (61 literals + `f"tactical.{...}"` at `:349` over `_TACTICAL_STEPS`
    `:279`, `f"transaction.{...}"` at `:350` over `_TABLE_STEPS` `:280`) - 67 actions in total.
  - `_Parsed` action slot typed `str` at `:275`, forwarded at `:2581`.
  - Computed fact types: `:1612-1613` (IfExp `breach_placed`/`breach_removed`), `:2231-2232` and `:2258-2259`
    (local `kind` = `action_card` / `action_card_discarded`). All other `ActivityFact(type=...)` calls use literals.
  - Computed actions: `:496` (`tactical.*`), `:669` (`transaction.*`), `:672-673` (`debt.give`/`debt.return`),
    `:638-647` (`invasion.bombard|defense|establish`), `:2416` (`tech.research`/`tech.gained`).
- Inventory (explore, 2026-12-20): backend emits exactly **109** fact types (all constructed in `activity.py`, no
  other module builds `ActivityFact`); list = every `case` label of `describeFact` in
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:1382-2893` (1:1, no gaps).
- Stored feed readers that parse `activity_json` (fuzz corpora and visual fixture saves load through them):
  `src/api/saves.py:194`, `src/api/state_service.py:358`. Old saves need not stay compatible for the user, but a
  legacy entry must never crash a load.
- mypy strict covers `src` and `tests` (`pyproject.toml:56-59`); pydantic v2 models are checked through
  `dataclass_transform`, so a non-member literal at a construction site is a mypy error.
- Tests reaching privates today: `tests/test_activity.py:1766,1773` (`_destruction_facts`), `:1819,1843`
  (`_breach_facts`), `:1874` (`_ralnel_facts`). `tests/test_activity_feed_cache.py:33-40` monkeypatches
  `activity.Activity.model_validate_json`. Stored-entry fixtures with non-vocabulary values:
  `tests/test_http_audit.py:207` (`"action":"x"`), legacy entry `tests/test_activity.py:3709`,
  `tests/test_save_story.py:74,79` - they must keep passing through the new reader.
- Guard: `tests/test_activity_contract.py` (AST walk of actions, `:171-234`, `:280-309`) must stay green; adapt it to
  read the new Literal if it parsed the frozenset.

## Steps

1. `src/core/activity.py` - add `ActivityFactType = Literal[...]` with the 109 types; move each type's one-line
   description from the prose comment (`:64-194`) to a comment next to its Literal member (the prose block goes away;
   no information lost). Type `ActivityFact.type: ActivityFactType`.
2. `src/core/activity.py` - add `ActivityAction = Literal[...]` with all 67 actions (expand the `tactical.*` and
   `transaction.*` families explicitly); `ACTIVITY_ACTIONS = frozenset(get_args(ActivityAction))`; type
   `Activity.action: ActivityAction` and the `_Parsed` action slot. Annotate the computed sites (the two `kind`
   locals and any other `str`-inferred local) with the Literal type; no `cast` to silence a real mismatch.
3. `src/core/activity.py` - add one public reader `Activity.from_stored(raw: str) -> Activity` for persisted
   `activity_json`: unknown fact types are dropped from that entry and an unknown action becomes `"update"`, logged
   once per type via `logging`. Use it in `src/api/saves.py:194` and `src/api/state_service.py:358`; update the
   monkeypatch in `tests/test_activity_feed_cache.py` to the new reader.
4. `tests/test_activity.py` - rewrite the private-helper tests (`_destruction_facts`, `_breach_facts`,
   `_ralnel_facts`) as `derive_activity(label, before, after)` scenarios asserting the same facts. Add:
   `test_fact_type_is_closed` (constructing `ActivityFact` with an unknown type raises `ValidationError`),
   `test_from_stored_drops_unknown_fact_type`, `test_from_stored_maps_unknown_action_to_update`.
5. `tests/test_activity_contract.py` - keep the action/headline 1:1 check working against `ActivityAction`.

## Done when

- `ActivityFact.type` and `Activity.action` are Literal-typed; `mypy src tests` is clean without new `cast`/`ignore`.
- The serialized JSON of every existing `test_activity.py` scenario is unchanged (no test expectation edited except
  the rewritten private-helper tests).
- No test imports a `_`-prefixed name from `src.core.activity`.
- Loading a stored entry with an unknown fact type or action returns an entry instead of raising.
- Anti-vacuity: with step 3 reverted, `test_from_stored_drops_unknown_fact_type` fails.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_activity_feed_cache.py tests/test_save_story.py tests/test_http_audit.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/core/activity.py src/api/saves.py src/api/state_service.py tests/test_activity.py tests/test_activity_contract.py tests/test_activity_feed_cache.py
uv run mypy src tests
```

## Out of scope

- Frontend files (T-0823) and the TS generator (T-0822).
- Splitting the overloaded `detail` string or one model per fact type (deferred, spec § Phase 01).
- Any change to which facts are derived or how (`_facts`, `_parse`, label prefixes - phase 02).

## Result

Owns: `src/core/activity.py`, `src/api/saves.py`, `src/api/state_service.py`,
`tests/test_activity.py`, `tests/test_activity_contract.py`, `tests/test_activity_feed_cache.py`, plus
`tests/test_save_story.py` (scope extended by the orchestrator answer below).

### Changes

- `src/core/activity.py`: added `ActivityFactType` (109 types, prose descriptions moved next to members) and
  `ActivityAction` (67 actions, tactical/transaction families expanded); `ACTIVITY_ACTIONS =
  frozenset(get_args(ActivityAction))`; typed `ActivityFact.type`, `Activity.action` and `_Parsed`; annotated
  the computed `kind`/`action` locals; replaced `_TACTICAL_STEPS`/`_TABLE_STEPS` with the typed
  `_TACTICAL_ACTIONS`/`_TABLE_ACTIONS` maps so no `cast`/`ignore` is needed. Added
  `Activity.from_stored(raw)` (drops unknown fact types, maps unknown action to `"update"`, logs once per
  unknown value).
- `src/api/saves.py`, `src/api/state_service.py`: stored feed rows now load through `Activity.from_stored`.
- `tests/test_activity.py`: rewrote the three private-helper tests as `derive_activity` scenarios; added
  `test_fact_type_is_closed`, `test_from_stored_drops_unknown_fact_type`,
  `test_from_stored_maps_unknown_action_to_update`.
- `tests/test_activity_contract.py`: removed private imports; resolves the typed action-family maps from the
  source AST so the 67-action 1:1 guard still checks `ActivityAction`/`ACTIVITY_ACTIONS`.
- `tests/test_activity_feed_cache.py`: monkeypatches `Activity.from_stored` instead of `model_validate_json`.
- `tests/test_save_story.py`: legacy `"game.new"` fixtures now write raw stored JSON (through `from_stored`)
  and assert the unknown action normalizes to `"update"`; `_activity` is typed `ActivityAction`.

### Decision

2026-12-21 (orchestrator answer to the builder's question): editing `tests/test_save_story.py` is allowed;
keep `"game.new"` as raw stored JSON so it exercises `from_stored` (do not rename to `"game.start"`).

### QA

- `uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_activity_feed_cache.py tests/test_save_story.py tests/test_http_audit.py` -> 211 passed in 11.84s.
- `uv run pytest -q tests/test_tickets.py` -> 6 passed.
- `uv run ruff check src/core/activity.py src/api/saves.py src/api/state_service.py tests/test_activity.py tests/test_activity_contract.py tests/test_activity_feed_cache.py tests/test_save_story.py` -> All checks passed.
- `uv run mypy src tests` -> Success: no issues found in 886 source files.
- Skipped: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` (not run per orchestrator: other builders are running pytest in the same tree).

### Anti-vacuity

- `test_from_stored_drops_unknown_fact_type` (`tests/test_activity.py:3754`): with `from_stored`'s repair
  body reverted to bare `model_validate_json`, failed with `ValidationError` (`facts.1.type` input
  `'stale_fact_type'`); green after restore.
- `test_from_stored_maps_unknown_action_to_update` (`tests/test_activity.py:3761`): same revert failed with
  `ValidationError` (`action` input `'game.new'`); green after restore.
- `test_fact_type_is_closed` (`tests/test_activity.py:3739`): with `ActivityFact.type` temporarily `str`,
  failed with `DID NOT RAISE ValidationError`; green after restore.
- `test_story_returns_public_facts_and_leaves_running_game_and_file_untouched`: with the same
  `from_stored` revert, failed at `tests/test_save_story.py:139` (`['objective.score']` !=
  `['update', 'objective.score']`); green after restore.
