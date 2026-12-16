---
id: T-0646
title: PAX content set becomes pax-1.1; a pax-1.0 save fails to load with a clear error
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

The PAX content set is renamed from `pax-1.0` to `pax-1.1`, because the Black Spectrum "Beta 0.1"
update (10.12.2026) changes PAX cards (block PAX 1.1, tickets T-0646..T-0656). A new PAX game is created
as `pax-1.1`; the lobby, rules browser and badges keep working. Loading a save whose content set is
`pax-1.0` fails with a readable error, the same way legacy `absol_*` / `bsp_*` variant saves already fail
(user decision 2026-12-16: one PAX version per build, old 1.0 saves are not supported). No card text or
behaviour changes in this ticket.

## Context

- Decision: `docs/plans/pax-dodatek-plan.md` D9 ("later changes go to PAX 1.1 ... so old saves work") is
  overridden by the user on 2026-12-16: the build supports exactly one PAX version; `pax-1.0` saves error.
- Rules: `docs/rules/R67.md` §67.1, §67.5 (D9) - the version name. The R67 text update itself is T-0656.
- The id is derived: `assets/config/pax.json` `"version": "1.0"` -> `variants.content_set_id`
  (`src/core/variants.py:63-67`). Hardcoded copies that must follow:
  - `src/core/variants.py:56` constant `PAX: Final[Literal["pax-1.0"]]` (+ docstrings 3, 64, 129).
  - `src/core/game_state.py:489` `content_set: Literal["official", "pax-1.0"]`, `:510`
    `if self.content_set == "pax-1.0"` (validator `_validate_content_set` 498-518).
  - `src/core/new_game.py:96,104,261` (261 casts to the Literal).
  - `src/api/routers/network.py:708` comparison `== "pax-1.0"`.
  - docstrings: `src/api/routers/rules.py:32,65,85`, `src/arena/config.py:68`, `src/arena/match.py:16,70,111`.
  - frontend: `frontend/src/entities/data/officialSources.ts:22` (`PAX_CONTENT_SET`), comments in
    `officialSources.ts:49`, `api/useContentSetVariantData.ts:5`, `domains/rules/hooks/useRulesIndex.ts:56`,
    `useTopicContent.ts:45`, `entities/data/types.ts:298`, `entities/lore/lookupLore.ts:13`,
    `shared/ui/PaxBadge.tsx:7`.
  - tests with the literal `"pax-1.0"` (backend): `tests/pax_kit.py`, `tests/test_activity.py`,
    `tests/test_agenda_deck_variants.py`, `tests/test_agenda_tally.py`, `tests/test_coexistence.py`,
    `tests/test_lab.py`, `tests/test_milty_slices.py`, `tests/test_movement_route.py`,
    `tests/test_network_game.py`, `tests/test_pax_action_cards.py`, `tests/test_pax_agendas_0.py`,
    `tests/test_pax_agendas_4.py`, `tests/test_pax_capture.py`, `tests/test_pax_content_set.py`,
    `tests/test_pax_gate_exploration_tech.py`, `tests/test_pax_kit.py`, `tests/test_pax_tech_generic_a.py`,
    `tests/test_pax_tech_generic_b.py`, `tests/test_pax_unit_upgrades.py`, `tests/test_relics.py`,
    `tests/test_rules_api.py`, `tests/test_save_migrations.py`, `tests/test_strategy_phase.py`,
    `tests/engine/fuzz.py`, `tests/engine/test_arena.py`, `tests/engine/test_bot_runner.py`,
    `tests/engine/test_fuzz_games.py`, `tests/engine/test_legal_windows.py`, `tests/factions/test_cabal.py`.
    Prefer `variants.PAX` over a new literal where the test already imports `variants`.
  - frontend tests with `variants: ["pax-1.0"]` (list from `rg -l "pax-1.0" frontend/src`): switch them to
    the imported `PAX_CONTENT_SET` constant.
- `rules_hooks` registrations key on the fan source `"black_spectrum"` / `"absol"`, not on the content-set
  id, so no hook registration changes (`src/core/variants.py:59`).
- Save load path: `src/core/save_migrations.py:35-45` -> `GameState.model_validate`; registry pick
  `src/api/context.py:135-160`. Legacy-variant rejection is the model to copy for the error text.
- Guards: `tests/test_pax_content_set.py`, `tests/test_variants.py`, `tests/test_save_migrations.py`,
  `tests/test_pax_literal_guard.py`.

## Steps

1. `assets/config/pax.json` - `"version": "1.1"`; first `_doc` line says "PAX 1.1 content set".
2. `src/core/variants.py` - `PAX: Final[Literal["pax-1.1"]] = "pax-1.1"`; docstrings name `pax-1.1`.
3. `src/core/game_state.py` - Literal and the comparison use `variants.PAX` semantics (`"pax-1.1"`).
   A stored `content_set == "pax-1.0"` raises the same kind of readable `ValueError` as legacy variants:
   "This save uses PAX 1.0, which this build no longer supports (PAX 1.1). Start a new game."
4. `src/core/new_game.py`, `src/api/routers/network.py` and the docstrings listed in Context - `pax-1.1`.
5. `frontend/src/entities/data/officialSources.ts` - `PAX_CONTENT_SET = "pax-1.1"`; comments updated.
6. Backend and frontend tests - every `"pax-1.0"` literal follows (use the constant where possible).
7. `tests/test_save_migrations.py` - new case `test_pax_1_0_save_is_rejected_with_clear_error`: a snapshot
   with `decks.content_set = "pax-1.0"` fails validation and the message names PAX 1.0 and PAX 1.1.

## Done when

- `rg -n "pax-1\.0" src tests frontend/src assets` returns only the new rejection message/test.
- A new PAX game reports `content_set == "pax-1.1"` (existing `tests/test_pax_content_set.py` green).
- Loading a `pax-1.0` snapshot raises the readable error (new test fails with step 3 reverted).
- Official games are unaffected (`tests/test_variants.py` green).

## QA

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run pytest -q tests/engine/test_arena.py tests/engine/test_legal_windows.py tests/engine/test_bot_runner.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src
```

## Out of scope

- Any card text, data entry or behaviour change (T-0647..T-0655).
- Supporting two PAX versions at once.
- Docs prose in `docs/plans/` and `docs/rules/R67.md` (T-0656).

## Result

### Changed files

- `assets/config/pax.json` — version `1.1`; `_doc` names PAX 1.1.
- `src/core/variants.py` — `PAX` and docstrings use `pax-1.1` / PAX 1.1.
- `src/core/game_state.py` — `content_set` Literal is `"pax-1.1"`; a pre-validator rejects a stored
  `"pax-1.0"` with the readable error; `_validate_content_set` compares to `variants.PAX`.
- `src/core/new_game.py`, `src/api/routers/network.py` — docstrings/cast/`variants.PAX` comparison;
  `network.py` now imports `variants` and compares to `variants.PAX`.
- Docstrings: `src/api/routers/rules.py`, `src/arena/config.py`, `src/arena/match.py`.
- Frontend source: `entities/data/officialSources.ts` (`PAX_CONTENT_SET = "pax-1.1"`), comments in
  `api/useContentSetVariantData.ts`, `domains/rules/hooks/useRulesIndex.ts`,
  `useTopicContent.ts`, `entities/data/types.ts`, `entities/lore/lookupLore.ts`,
  `shared/ui/PaxBadge.tsx`.
- Backend tests with the literal: `tests/pax_kit.py`, `tests/test_activity.py`,
  `test_agenda_deck_variants.py`, `test_agenda_tally.py`, `test_coexistence.py`, `test_lab.py`,
  `test_milty_slices.py`, `test_movement_route.py`, `test_network_game.py`,
  `test_pax_action_cards.py`, `test_pax_agendas_0.py`, `test_pax_agendas_4.py`,
  `test_pax_capture.py`, `test_pax_content_set.py`, `test_pax_gate_exploration_tech.py`,
  `test_pax_kit.py`, `test_pax_tech_generic_a.py`, `test_pax_tech_generic_b.py`,
  `test_pax_unit_upgrades.py`, `test_relics.py`, `test_rules_api.py`, `test_save_migrations.py`,
  `test_strategy_phase.py`, `engine/fuzz.py`, `engine/test_arena.py`,
  `engine/test_bot_runner.py`, `engine/test_fuzz_games.py`, `engine/test_legal_windows.py`,
  `factions/test_cabal.py` (existing `variants` imports use `variants.PAX`; others `"pax-1.1"`).
- Frontend tests switched to imported `PAX_CONTENT_SET`: `AgendaHistory.emergency.test.tsx`,
  `AgendaOverlay.test.tsx`, `leaderTimingWindows.test.tsx`, `cardPoolBrowser.test.ts`,
  `describeActivity.legendaries.test.tsx`, `describeActivity.relics.test.tsx`,
  `WormholeBlockedLayer.test.tsx`, `LeaderWindow.test.tsx`, `ObjectivesRack.test.tsx`,
  `PaxHoldings.look.test.tsx`, `TablePanels.paxTokens.test.tsx`, `Relic.test.tsx`,
  `RelicRevealScene.test.tsx`, `leaderWindow.test.tsx`, `leaders.test.ts`, `planets.test.ts`,
  `relics.test.ts`, `PlanetCardCore.test.tsx`.
- `tests/test_variants.py` — manifest version expectation `"1.0"` -> `"1.1"`.
- `tests/test_save_migrations.py` — new `test_pax_1_0_save_is_rejected_with_clear_error`.

### QA

- `rg -n "pax-1\.0" src tests frontend/src assets` — only `src/core/game_state.py:502` (rejection
  check) and `tests/test_save_migrations.py:210` (new test), as required.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — 11348 passed, 112 skipped.
- `uv run pytest -q tests/engine/test_arena.py tests/engine/test_legal_windows.py tests/engine/test_bot_runner.py` — 87 passed.
- `uv run ruff check src tests` — No issues found.
- `uv run mypy src tests` — No issues found.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` — No errors found.
- `cd frontend; npx eslint <changed frontend files>` — No issues found.
- `cd frontend; npx vitest --run src` — 3535 passed, 1 failed:
  `src/domains/game-shell/components/TurnControls/cardZoneLayering.test.ts:85`
  `AssertionError: expected 180 to be less than NaN`. Fails standalone too; the file and
  `TurnControls`/styles are unmodified by this ticket (not mine; unrelated pre-existing failure
  in the shared tree).

### Anti-vacuity

- Temporarily disabled the `_reject_pax_1_0` body in `src/core/game_state.py` (left `return value`):
  `uv run pytest -q tests/test_save_migrations.py::test_pax_1_0_save_is_rejected_with_clear_error`
  -> `0 passed, 1 failed` at `tests/test_save_migrations.py:214`:
  `assert "This save uses PAX 1.0" in message` (message was the raw pydantic literal error).
- Restored the validator; same test -> `1 passed in 0.25s`.

### Skipped checks

- None.

### Open questions

- Visible badge strings `"PAX 1.0"` in `frontend/src/shared/ui/PaxBadge.tsx` (lines 17-21) were left
  unchanged because the ticket lists only its line 7 comment and says no behaviour/UI text changes.
  Flag if the badge label should also become PAX 1.1.

### Attempt 2

- Added shared `PAX_VERSION_LABEL` next to `PAX_CONTENT_SET` in
  `frontend/src/entities/data/officialSources.ts`, derived from the content-set id (`"PAX 1.1"`).
- Visible labels now use it: `PaxBadge.tsx` (title, aria-label, text), `PaxDlcTile.tsx`
  (aria-label, name), `ComponentsLibraryBody.tsx` (chip), `creatorModel.ts` (summary),
  `LobbyCreator.tsx` (description), `useLobbyChat.ts` (on/off lines), `TopicIndexPanel.tsx`
  (`rulings`), `PaxHeadingMark.tsx` (`ruling`), `AttributionNotice.tsx` (attribution line).
- Updated tests asserting those texts to use `PAX_VERSION_LABEL`: `PaxBadge.test.tsx`,
  `PaxDlcTile.test.tsx`, `routes.test.tsx`, `ComponentsLibrary.test.tsx`,
  `RulesBrowserPage.test.tsx`, `TopicIndexPanel.test.tsx`, `PaxHeadingMark.test.tsx`,
  `LobbyRoom.test.tsx`, `LobbyCreator.test.tsx`, `PaxIcon.test.tsx`.
- `rg -n "PAX 1\.0" frontend/src` now returns only comments/docstrings; no visible JSX/aria/title
  string or rendered chat text remains.
- NIT: `src/core/rules_content.py` `_PAX_TITLE_PREFIX_RE` now accepts any PAX version
  (`PAX[ \t]+\d+\.\d+[ \t]+`); added parameterized `test_pax_only_topic_drops_any_pax_version_prefix`
  in `tests/test_rules_content.py` covering `PAX 1.0 ` and `PAX 1.1 ` (removes a backlog line).
- NIT: `tests/engine/test_arena.py:341,399` now use `f"{variants.PAX}:..."`.
- Extra: `cardZoneLayering.test.ts` z-index helper now resolves CSS variables from
  `frontend/src/styles/zIndexVariables.css` and `calc(var(--z-phase-banner) - 1)`; the
  `180 < 2449` assertion is real again (test file only).
- QA:
  - `uv run pytest -q tests/test_rules_content.py tests/test_rules_api.py tests/test_save_migrations.py tests/test_pax_content_set.py tests/engine/test_arena.py` — 99 passed.
  - `uv run ruff check` / `uv run mypy` on changed Python (`rules_content.py`,
    `test_rules_content.py`, `test_arena.py`) — clean.
  - `cd frontend; npx tsc --noEmit -p tsconfig.app.json` — clean.
  - `cd frontend; npx eslint <changed frontend files>` — clean.
  - `cd frontend; npx vitest --run src` — 3536 passed, 0 failed (an intermediate run hit the
    untracked T-0569 `BattleOverlay.grant.test.tsx` once; standalone and the final full run pass;
    no T-0569/home files touched).
