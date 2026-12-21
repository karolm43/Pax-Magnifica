---
id: T-0826
title: Hardcoded component-id tables are pinned to the catalog and cannot grow unlisted
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

When a card exists in several copies (four Sabotages, four Direct Hits, ...), every copy behaves the same. If the
card data ever gains a copy the code does not know about, a test fails instead of that copy silently doing nothing in
the game.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09" (decision: tables stay literal because they feed
  import-time registration; a guard pins them to the catalog plus an AST ratchet).
- Tables found (explore 2026-12-20): `src/core/card_hold.py:35` `SABOTAGE_IDS`; `src/core/reaction_cards.py:177`
  `_NOT_REWINDABLE`; `src/core/hooks/reactions_invasion.py:85` `_MJETS`; `src/core/hooks/reactions_combat.py:96`
  `_MORALE_BOOST`, `:98` `_SKILLED_RETREAT`, `:99` `_SHIELDS_HOLDING`, `:101` `DIRECT_HIT`;
  `src/core/hooks/reactions_tactical.py:76` `_FLANK_SPEED`, `:140` `_WAR_MACHINE`;
  `src/core/hooks/reactions_agenda.py:764` `_DIPLOMATIC_PRESSURE`, `:889-893` veto ids;
  `src/core/hooks/action_card_inputs_board.py:38-39` `_PIRATE_CONTRACTS`, `_STRATEGIZE_CARDS` (copies at
  `src/core/hooks/action_cards_board.py:62-63`); `src/core/hooks/agendas_pax_4.py:101` `_EMERGENCIES`;
  `src/core/hooks/frontier_cards.py:42` `ENIGMATIC_DEVICE_IDS`.
- Catalog: `registry.catalog.all(category)` (`src/core/components.py:452-454`) returns id -> component with `name`;
  no name search API - filter by `name` in the test. Content sets: official and PAX (`StaticDataRegistry(content_set=...)`).
- Existing related audit: `src/audit/compliance_sweep.py:576-587` `_core_literals`, `INLINE` class `:1133-1134`
  (official 1, PAX 5 today) - leave it as is.
- Ratchet pattern to copy: `tests/rulings_debt.json` ("may only shrink").

## Steps

1. `+tests/test_component_id_tables.py` - a table `TABLES = {"src.core.card_hold.SABOTAGE_IDS": ("action_card",
   "Sabotage"), ...}` covering every table above (import each constant). For each content set: the catalog ids of
   that category whose `name` matches must be a subset of the table (missing copy = failure naming the id); table
   ids absent from every content set's catalog fail too (dangling id). Where a table intentionally holds a subset
   (e.g. only some veto copies), document it in the entry with an explicit expected set and a one-line reason.
2. Same file - AST ratchet: scan `src/core/**/*.py` for module-level tuple/list/set/frozenset literals with >= 2
   string elements that are all catalog ids (any category); any such constant not in `TABLES` fails with its
   `module.NAME`.
3. If a real missing copy is found, do **not** fix it here: report it in `## Result` and leave the test marked
   `xfail(strict=True, reason="fix ticket pending")` for that one entry; the director opens the fix ticket.

## Done when

- The guard lists every table above and passes (or has strict xfails for real gaps, each reported).
- Adding a fake fifth `sabo5` "Sabotage" entry to a copied catalog in the test's own anti-vacuity case fails the
  subset check; adding a new id tuple to a scratch module fails the ratchet.

## QA

```bash
uv run pytest -q tests/test_component_id_tables.py
uv run ruff check tests/test_component_id_tables.py
uv run mypy tests/test_component_id_tables.py
```

## Out of scope

- Converting tables to runtime catalog queries or lazy registration.
- Any change under `src/`.

## Result

- Changed files: `tests/test_component_id_tables.py` (new), `docs/tickets/T-0826-component-id-tables-guard.md`.
- Guard covers every table named in `## Context`: 16 copy-pinned module constants plus the inline Veto
  registration ids in `src.core.hooks.reactions_agenda` (there is no module constant for Veto, so it is
  listed in `INLINE_TABLES` with explicit expected set + reason). The AST ratchet also found 13 existing
  module-level constant tables not listed in Context (`_TECH_GROUPS`, objective id sets, `_CORE_EXPLORES`,
  `RIDERS`, `TOKEN_LAWS`, etc.); all are listed in `TABLES` as `ExactSet` with explicit expected set + reason.
  No stale/dangling id or missing catalog copy found; no xfail needed.
- Ratchet scans module-level single-name constant assignments of tuple/list/set/frozenset strings (all
  catalog ids across official + PAX). PAX copy names with a ` (N)` suffix (`Direct Hit (1)`) are normalized
  for the name-pin check.
- Note: parallel builders editing `src/core/reactions_*.py`, `action_cards_board.py`, `reaction_cards.py`,
  etc. may change the number of AST-listed tables; current count is 29 keys in `TABLES` + 1 inline table.
- QA:
  - `uv run pytest -q tests/test_component_id_tables.py` -> 6 passed
  - `uv run ruff check tests/test_component_id_tables.py` -> no issues
  - `uv run mypy tests/test_component_id_tables.py` -> no issues
  - `uv run pytest -q tests/test_tickets.py` -> 6 passed
- Skipped checks: full suite (not requested; tests-only ticket).
- Open questions: none.

### Anti-vacuity

Tests-only ticket (no `src/` change; production behaviour unchanged). The guard's negative cases are
themselves tests: `test_fake_fifth_sabotage_copy_fails_subset_check` injects a `sabo5` "Sabotage" copy into a
copied catalog and fails unless `_missing_copy_ids` reports `["sabo5"]`;
`test_new_id_tuple_in_scratch_module_fails_ratchet` writes a scratch module with a new catalog-id tuple and
fails unless the ratchet reports `scratch_module.NEW_TABLE`.

### Attempt 2 — combined review findings

- Changed files: `tests/test_component_id_tables.py`, `docs/tickets/T-0826-component-id-tables-guard.md`
  (no `src/` edits).
- Veto pin now reads production source: AST-extracts both the `for _veto in (...)` tuple and the
  `declare_reaction(...)` positional args in `src/core/hooks/reactions_agenda.py` (ignores kwargs, so
  T-0825's `reason`/`ruling` kwargs do not matter) and compares each to the expected set with missing/extra
  ids in the message. `_inline_table_ids` removed.
- Dropped `ExactSet` and its verbatim id copies; the 13 ratchet-discovered component-spanning tables are
  now listed by key with a one-line reason, still checked for dangling ids via `_load_table`.
- `CopyPin` checks now assert the name matches at least one component in the union of official+PAX
  registries and that table ids are a subset of the named copies (stray id of another component fails).
  Expected-set drift messages list missing/extra ids.
- Ratchet accepts `set`/`tuple`/`list`/`frozenset` calls, yields every `Name` target of a multi-target
  `Assign`, and recurses into `ExceptHandler` bodies (`ast.Try`/`ast.TryStar`). Documented remaining blind
  spots (dict literals, starred elements, concatenated/computed expressions, `for` loop iterables) in the
  module docstring. Sources are read through `src.audit.locality.collect_sources`; `_load_table` simplified.
- Anti-vacuity: added `test_mutated_veto_spelling_fails_check` (mutates the extracted `"veto4"` spelling to
  `"veto5"` and requires both spelling errors) and `test_set_call_table_in_scratch_module_fails_ratchet`
  (`SET_TABLE = set(("sabo1", "sabo2"))` must be reported as `scratch_module.SET_TABLE`); existing fake
  `sabo5` and scratch tuple cases retained.
- QA:
  - `uv run pytest -q tests/test_component_id_tables.py` -> 8 passed
  - `uv run ruff check tests/test_component_id_tables.py` -> no issues
  - `uv run mypy tests/test_component_id_tables.py` -> no issues
  - `uv run pytest -q tests/test_tickets.py` -> 6 passed
- Skipped checks: full suite (not requested; tests-only ticket). Open questions: none.
