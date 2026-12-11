---
id: T-0319
title: Replace the four non-official action-card aliases and add a source-leak guard
status: done
owner: builder
scope: mixed
created: 2026-12-11
---

## Goal

Tests, engine code, scripts and the frontend use only action cards that exist in the game the player can start:
official content (`assets/enabled_sources.json`) or PAX. A test that puts a card from a disabled homebrew deck
(Action Deck 2 and the others in `assets/data/action_cards/`) into a hand fails at once with the file, line and
alias, instead of passing for weeks without testing anything. The known red test
`tests/test_web_data.py::test_set_player_hand_endpoint_populates_hand` turns green.

## Context

- User rule (2026-12-10, `docs/handoff/ACTIVE.md:3-20`): the game and its tests use only official content
  (base, pok, codex1-4, thunders_edge) or PAX. Action Deck 2 (`assets/data/action_cards/acd2.json`, source
  `action_deck_2`) and the other homebrew decks stay in `assets/` but are disabled (user decision 2026-12-11:
  keep the files, guard them).
- How the game picks cards: `StaticDataRegistry._collect` drops every entry whose `source` is not enabled
  (`src/core/registry.py:236-256`); PAX overlays `black_spectrum` cards through `variants.pax_plan()`
  (`src/core/variants.py:542-596`, `assets/config/pax.json:26-40,317-331`). Legal deck ids:
  `variants.official_deck_ids(registry, "action_card")` (`src/core/variants.py:784-803`) and
  `variants.game_deck_ids(registry, "action_card")` with `StaticDataRegistry(content_set=variants.PAX)`
  (`:806-832`). Catalog: `registry.catalog.all(category)` / `.get(category, id)` (`src/core/components.py:447-453`).
- Why nothing caught it: God-Mode `POST /player/hand/set` (`src/api/routers/players.py:81-97`) calls
  `core/board_edit.set_player_hand` (`src/core/board_edit.py:562-588`), which validates nothing by design
  (God-Mode bypass, AGENTS.md). Do NOT add validation there and do NOT add an engine tolerance for unknown hand
  cards (user stopped that in T-0307).
- The four leaks (lines checked 2026-12-11):
  - `tests/test_web_data.py:1135,1142` - `"bounty"` in `["blitz", "bounty", "coup"]`. Replace with `"sabo1"`
    (`assets/data/action_cards/action_cards.json:760`, Sabotage, `source: base`).
  - `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.publicActions.test.tsx:213,215` -
    `"sabotage1_acd2"`. Replace with `"sabo1"`; the expected line "Red played Sabotage" stays.
  - `frontend/src/pages/DevUiPage.tsx:1296,1303` - `id="ancient_trade_routes"`, `id="unexpected_strategy"`.
    Replace `unexpected_strategy` with `unexpected` (`action_cards.json:980`, Unexpected Action, base) and
    `ancient_trade_routes` with an official base/pok card of the same phase (read the tile around the line;
    name the chosen alias in `## Result`).
  - `tests/test_components.py:19-23,30,34,76,230` - synthetic loader fixture `"alias": "amendment"` with a fake
    `"source": "base"`. Rename the alias to `synthetic_card` everywhere in this file (the loader test needs the
    `base` source, the name must not collide with a real deck card).
- Known NOT leaks (from the orchestrator scan, `docs/handoff/ACTIVE.md:14-15`): `revolution`, `prophecy`,
  `terraforming_initiative` (official agenda ids, absorbed automatically by the legal-id set below), chronicle
  keys `betrayal`, `tactical_retreat`, `bsp_*` (PAX), `unchart_space` (a test that asserts absence).
- Reusable pattern for the guard: `tests/test_pax_literal_guard.py:67-86,171-190,3407-3419` (registry-derived id
  set, `ast.Constant` walk, every occurrence classified) and `tests/test_no_hardcoded_data_guard.py:118-174`
  (`collect_sources` + `ast.walk`).
- The frontend mirror `frontend/src/entities/data/actionCards.ts` holds about 230 ACD2 entries; T-0320 trims it.
  This ticket excludes that one file from the scan; T-0320 removes the exclusion.

## Steps

1. `+src/audit/card_sources.py` - pure audit helper (no game code changes):
   - `legal_ids() -> frozenset[str]`: every id of every `ComponentCategory` in `StaticDataRegistry()` and in
     `StaticDataRegistry(content_set=variants.PAX)` (all categories, so an alias that is also an official agenda
     or tech id is legal).
   - `disabled_only_action_card_ids() -> frozenset[str]`: every `alias` in every `assets/data/action_cards/*.json`
     minus `legal_ids()`. Read the files through the existing data loader if one exposes raw entries, otherwise
     `json.load(..., encoding="utf-8")`; no hardcoded deck or source lists (guard
     `tests/test_no_hardcoded_data_guard.py`).
   - `find_leaks(root: Path) -> list[Leak]` where `Leak = (path, line, alias)`: Python files under `src/`,
     `tests/`, `scripts/` by `ast` string constants (exact match); `.ts`/`.tsx`/`.mjs` under `frontend/src/` and
     `frontend/e2e/` by a regex on quoted string literals and JSX attribute values (exact match). Skip
     `frontend/trailer/**` (trailer stopped by the user), `node_modules`, `assets/`, the module itself and its
     test. Module constant `EXCLUDED_FILES = ("frontend/src/entities/data/actionCards.ts",)` with a comment
     "T-0320 trims this mirror and removes the exclusion".
   - `ALLOWED: dict[tuple[str, str], str]` = `(posix path, alias) -> reason` for the true non-leaks that still
     match after `legal_ids()` (expect the chronicle keys and `unchart_space`; list each with its reason).
2. `tests/test_web_data.py`, `tests/test_components.py`,
   `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.publicActions.test.tsx`,
   `frontend/src/pages/DevUiPage.tsx` - the four replacements from `## Context`. Any further leak the new guard
   finds is fixed the same way (official alias of the same role) and listed in `## Result`; if a replacement
   would change what a test proves, stop and set `blocked` with a `## Question`.
3. `+tests/test_card_source_guard.py`:
   - `test_no_disabled_action_card_alias_outside_assets`: `find_leaks(ROOT)` minus `ALLOWED` is empty; the
     failure message lists `path:line alias`.
   - `test_allowlist_is_not_stale`: every `ALLOWED` key still occurs (an unused entry fails).
   - `test_disabled_set_is_not_empty_and_excludes_official`: `bounty` and `sabotage1_acd2` are in
     `disabled_only_action_card_ids()`, `sabo1` and `bsp_bribery` are not (proves the set is real).
   - `test_detects_a_planted_leak`: run `find_leaks` on a `tmp_path` tree with one `.py` and one `.tsx` file
     holding `"bounty"` and get two leaks.

## Done when

- `uv run pytest -q tests/test_web_data.py` is green, including `test_set_player_hand_endpoint_populates_hand`.
- `tests/test_card_source_guard.py` is green on the cleaned tree and the Anti-vacuity run shows
  `test_no_disabled_action_card_alias_outside_assets` failing with `tests/test_web_data.py:1135 bounty` when the
  `bounty` line is restored.
- The Activity line test still renders "Red played Sabotage"; DevUiPage tiles render official card names.
- `tests/test_no_hardcoded_data_guard.py` and `tests/test_pax_literal_guard.py` stay green.

## QA

```bash
uv run pytest -q tests/test_card_source_guard.py tests/test_web_data.py tests/test_components.py tests/test_no_hardcoded_data_guard.py tests/test_pax_literal_guard.py
uv run ruff check src/audit/card_sources.py tests/test_card_source_guard.py tests/test_web_data.py tests/test_components.py
uv run mypy src/audit/card_sources.py tests/test_card_source_guard.py tests/test_web_data.py tests/test_components.py
```

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- `frontend/src/entities/data/actionCards.ts` and every other `frontend/src/entities/data/*.ts` mirror (T-0320).
- `assets/**` (the homebrew files stay), `src/core/board_edit.py` (no God-Mode validation), engine tolerance for
  unknown hand cards, `frontend/trailer/**`, `docs/trailer/**`.
- Other component categories (agendas, relics, tech...) from disabled sources: not in this guard.

## Result

Changed files (only the in-scope set):

- `+src/audit/card_sources.py` — `legal_ids()` (official + PAX registries, all
  categories, legacy registry tables, plus the PAX plan's selected/deck asset ids
  and `variant_replaced`/`variant_entries` id parts, so `bsp_*` asset ids such as
  `bsp_bribery` are legal), `disabled_only_action_card_ids()` (618 aliases;
  `CATEGORY_SPECS` directory via `iter_entries_with_origin`, no hardcoded lists),
  `find_leaks()`, `EXCLUDED_FILES` (the `actionCards.ts` mirror, removed by T-0320),
  `ALLOWED`.
- `+tests/test_card_source_guard.py` — the four guard tests from `## Steps`.
- `tests/test_web_data.py` — `"bounty"` → `"sabo1"` (lines 1135, 1142). The known
  red `test_set_player_hand_endpoint_populates_hand` is green now.
- `tests/test_components.py` — synthetic fixture alias `"amendment"` →
  `"synthetic_card"` everywhere (alias, `automationID`, name, both assertions,
  catalog set, `ComponentRef`); source stays `"base"`.
- `frontend/.../describeActivity.publicActions.test.tsx` — `"sabotage1_acd2"` →
  `"sabo1"` (subject + fact); "Red played Sabotage" still renders (vitest green).
- `frontend/src/pages/DevUiPage.tsx` — `unexpected_strategy` → `unexpected`
  (Unexpected Action, base); `ancient_trade_routes` → `economic_initiative`
  (official base card, same `Action` phase, already present in the frontend
  mirror, so the tile renders "Economic Initiative").

Deviation from the ticket's expectation, implemented literally anyway: the
`ALLOWED` list has 152 `(path, alias)` entries, not only the chronicle keys and
`unchart_space`. After `legal_ids()`, generic domain vocabulary still collides
with disabled-only aliases and is not an action-card reference in any context
checked: `breakthrough` (60 pairs, component-kind vocabulary), `invasion` (41,
step/event vocabulary), `reinforcements` (27, token-origin vocabulary), `audit`
(7, directory / sweep vocabulary), `syndicate` (5, faction id in frontend
mirrors), `silence` (2, planet/system id in mirrors), `contagion` (1, ability id
in a mirror), `pivot` (1, word in a JSDoc comment), plus the expected
`betrayal` / `tactical_retreat` chronicle keys and the absence assertions
(`unchart_space`, `war_machinell`, `bsp_special_session`). Each entry carries
its reason; `test_allowlist_is_not_stale` keeps the list honest. If the director
prefers a context-aware scan over this allowlist, that is a follow-up design
decision — the literal definitions leave no room to guess it here.

QA (exact commands from `## QA`, run in this session):

- `uv run pytest -q tests/test_card_source_guard.py tests/test_web_data.py
  tests/test_components.py tests/test_no_hardcoded_data_guard.py
  tests/test_pax_literal_guard.py` → **94 passed** (26.72s). Includes the
  previously red `test_set_player_hand_endpoint_populates_hand`.
- `uv run ruff check src/audit/card_sources.py tests/test_card_source_guard.py
  tests/test_web_data.py tests/test_components.py` → **No issues found**.
- `uv run mypy src/audit/card_sources.py tests/test_card_source_guard.py
  tests/test_web_data.py tests/test_components.py` → **No issues found**.
- `npx eslint src/pages src/domains/game-shell/components/ActivityPanel` →
  **No issues found**.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` →
  **PASS (90) FAIL (0)**.
- `npx tsc --noEmit -p tsconfig.app.json` → 1 error, **not in any changed
  file**: `src/domains/strategy/cards/Construction.test.tsx(58,6)` TS2741
  (missing `players`). That test file is untracked and `Construction.tsx` is
  modified in this tree — another session's in-progress work (T-0325), outside
  this ticket's scope; left untouched. Re-run `tsc` once that work lands.

### Anti-vacuity

- Restored the leak by editing only `tests/test_web_data.py` back to
  `"action_cards": ["blitz", "bounty", "coup"]`, then ran
  `uv run pytest -q tests/test_card_source_guard.py::test_no_disabled_action_card_alias_outside_assets`:
  **1 failed** with `AssertionError: ... tests/test_web_data.py:1135 bounty`
  (`assert not ['tests/test_web_data.py:1135 bounty']`) — exactly the failure
  shape required by `## Done when`.
- Restored `"sabo1"`; the same test passes (**1 passed**), and the full QA
  command above is green (94 passed).
